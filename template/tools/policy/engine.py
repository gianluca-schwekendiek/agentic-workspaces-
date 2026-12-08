"""Harness-independent policy engine: maps a tool call to allow | ask | deny."""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import (
    TIERS,
    ConfigError,
    Registry,
    Role,
    knowledge_root,
    load_action_tiers,
    load_registry,
    load_roles,
)

# Argument names that carry a filesystem path (T1 scope, secret paths).
PATH_ARGS = ("file_path", "path", "notebook_path")
FILE_TOOLS = ("read_file", "write_file", "edit_file", "search_files")
DECISION_ORDER = {"allow": 0, "ask": 1, "deny": 2}
_MISSING = object()


@dataclass(frozen=True)
class Request:
    """One tool call. `server` is None for harness built-in tools."""

    harness: str
    tool: str
    server: str | None = None
    args: dict[str, Any] = field(default_factory=dict)
    agent: str | None = None
    # Argument names whose values were taken from tool output (web, mail, documents).
    content_derived: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Decision:
    decision: str
    reason: str
    tier: str | None = None
    rule: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision,
            "reason": self.reason,
            "tier": self.tier,
            "rule": self.rule,
        }


@dataclass(frozen=True)
class Policy:
    root: Path
    tiers: dict[str, Any]
    registry: Registry
    roles: dict[str, Role]
    allowed_roots: tuple[Path, ...]

    @classmethod
    def load(cls, root: Path) -> Policy:
        tiers = load_action_tiers(root)
        return cls(
            root=root,
            tiers=tiers,
            registry=load_registry(root),
            roles=load_roles(root),
            allowed_roots=_allowed_roots(root, tiers),
        )


def _allowed_roots(root: Path, tiers: dict[str, Any]) -> tuple[Path, ...]:
    configured = tiers["tiers"]["T1"].get("scope", {}).get("allowed_roots", ["."])
    vault = os.environ.get("KNOWLEDGE_PATH") or (
        str(knowledge_root(root)) if knowledge_root(root) else ""
    )
    result: list[Path] = []
    for entry in configured:
        value = str(entry).replace("${KNOWLEDGE_PATH}", vault)
        if not value:
            continue
        path = Path(value)
        result.append((path if path.is_absolute() else root / path).resolve())
    return tuple(result)


def _inside(path: Path, roots: tuple[Path, ...]) -> bool:
    candidate = os.path.normcase(str(path))
    for root in roots:
        base = os.path.normcase(str(root))
        if candidate == base or candidate.startswith(base.rstrip(os.sep) + os.sep):
            return True
    return False


def _stricter(first: Decision, second: Decision) -> Decision:
    return second if DECISION_ORDER[second.decision] > DECISION_ORDER[first.decision] else first


def _resolve_tier(policy: Policy, request: Request) -> tuple[str | None, Decision | None]:
    defaults = policy.tiers.get("defaults", {})
    if request.server is None:
        tier = (policy.tiers.get("builtin_tools") or {}).get(request.tool)
        if tier is None:
            return None, Decision(
                defaults.get("unknown_tool", "ask"),
                f"unknown built-in tool '{request.tool}'",
                rule="unknown-tool",
            )
        return tier, None
    server = policy.registry.servers.get(request.server)
    if server is None or not server.get("enabled", True):
        state = "unknown" if server is None else "disabled"
        return None, Decision(
            defaults.get("unknown_server", "ask"),
            f"{state} MCP server '{request.server}'",
            rule="unknown-server",
        )
    tier = (server.get("tool_tiers") or {}).get(request.tool, server.get("default_tier"))
    if tier is None:
        return None, Decision(
            defaults.get("unknown_tool", "ask"),
            f"no tier for tool '{request.tool}' on '{request.server}'",
            rule="unknown-tool",
        )
    return tier, None


def _lookup(args: dict[str, Any], name: str) -> Any:
    """Argument value by name; dotted names walk nested objects. _MISSING if absent."""
    if name in args:
        return args[name]
    value: Any = args
    for part in name.split("."):
        if not isinstance(value, dict) or part not in value:
            return _MISSING
        value = value[part]
    return value


def _is_set(value: Any) -> bool:
    return value is not _MISSING and value is not None and value is not False and value not in ("", [], {})


def _arg_tier(server: dict[str, Any], request: Request, tier: str) -> tuple[str, str | None]:
    """Raise the tier by the server's arg_tiers for this tool; returns (tier, matched key)."""
    rules = (server.get("arg_tiers") or {}).get(request.tool) or {}
    matched = None
    for key in sorted(rules):
        name, _, expected = key.partition("=")
        value = _lookup(request.args, name)
        hit = _is_set(value) if not expected else value is not _MISSING and str(value) == expected
        if hit and TIERS.index(rules[key]) > TIERS.index(tier):
            tier, matched = rules[key], key
    return tier, matched


def _secret_path(policy: Policy, request: Request) -> str | None:
    if request.server is not None or request.tool not in FILE_TOOLS:
        return None
    patterns = (policy.tiers.get("secrets") or {}).get("deny_paths", [])
    for key in PATH_ARGS:
        value = request.args.get(key)
        if not isinstance(value, str):
            continue
        name = Path(value).name
        posix = Path(value).as_posix()
        for pattern in patterns:
            tail = pattern[3:] if pattern.startswith("**/") else None
            if (tail is not None and fnmatch.fnmatchcase(name, tail)) or fnmatch.fnmatchcase(posix, pattern):
                return value
    return None


def evaluate(policy: Policy, request: Request) -> Decision:
    secret = _secret_path(policy, request)
    if secret is not None:
        return Decision("deny", f"secret file is off limits: {secret}", "T3", "secret-path")
    tier, early = _resolve_tier(policy, request)
    if early is not None:
        return early
    assert tier is not None
    matched = None
    if request.server is not None:
        tier, matched = _arg_tier(policy.registry.servers[request.server], request, tier)
    spec = policy.tiers["tiers"][tier]
    target = request.tool if request.server is None else f"{request.server}/{request.tool}"
    if matched is None:
        result = Decision(spec["decision"], f"{tier} ({spec.get('name', '')}): {target}", tier, f"tier-{tier}")
    else:
        result = Decision(spec["decision"], f"{tier} ({spec.get('name', '')}): {target} with {matched}", tier, "arg-tier")

    if tier == "T1":
        outside = [
            str(request.args[key])
            for key in PATH_ARGS
            if isinstance(request.args.get(key), str)
            and not _inside(_absolute(policy.root, request.args[key]), policy.allowed_roots)
        ]
        if outside:
            decision = spec.get("scope", {}).get("outside_scope_decision", "ask")
            result = _stricter(
                result,
                Decision(decision, f"T1 write outside workspace/vault: {outside[0]}", tier, "t1-outside-scope"),
            )

    if tier == "T2" and request.server is not None:
        names = (policy.registry.servers[request.server].get("tool_targets") or {}).get(request.tool, [])
        present = {name: value for name in names if _is_set(value := _lookup(request.args, name))}
        if present:
            derived = sorted(set(present) & request.content_derived)
            detail = ", ".join(f"{k}={v}" for k, v in sorted(present.items()))
            origin = f"; from tool content: {', '.join(derived)}" if derived else ""
            # Ties go to the more specific rule so the prompt names the targets.
            if DECISION_ORDER[result.decision] <= DECISION_ORDER["ask"]:
                result = Decision("ask", f"T2 with targets ({detail}){origin}", tier, "injection-target")

    if request.agent and request.agent in policy.roles:
        max_tier = policy.roles[request.agent].max_tier
        if TIERS.index(tier) > TIERS.index(max_tier):
            result = _stricter(
                result,
                Decision(
                    "deny",
                    f"role '{request.agent}' is limited to {max_tier}, call needs {tier}",
                    tier,
                    "role-max-tier",
                ),
            )
    return result


def _absolute(root: Path, value: str) -> Path:
    path = Path(value)
    return (path if path.is_absolute() else root / path).resolve()


def check(root: Path, request: Request) -> Decision:
    """Load the policy and evaluate; any configuration error fails closed."""
    try:
        policy = Policy.load(root)
    except (ConfigError, OSError, ValueError) as exc:
        return Decision("deny", f"policy error: {exc}", rule="policy-error")
    return evaluate(policy, request)
