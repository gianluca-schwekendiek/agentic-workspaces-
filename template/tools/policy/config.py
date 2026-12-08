"""Load and validate the neutral workspace configuration.

Shared by the policy engine, the sync tool and custom harnesses.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema
import yaml

ANSWERS_FILE = ".copier-answers.yml"
CORE_REGISTRY = Path("mcp/servers.yaml")
REGISTRY_SCHEMA = Path("mcp/servers.schema.json")
ACTION_TIERS = Path("policies/action-tiers.yaml")
DATA_CLASSES = Path("policies/data-classes.yaml")
MODELS = Path("models.yaml")
MODELS_LOCAL = Path("models.local.yaml")
PACKS_DIR = Path("packs")


class ConfigError(Exception):
    """Raised when a configuration file is missing or invalid."""


def read_yaml(path: Path) -> Any:
    try:
        with path.open(encoding="utf-8") as handle:
            return yaml.safe_load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(f"missing file: {path}") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(f"invalid YAML in {path}: {exc}") from exc


def find_root(start: Path | None = None) -> Path:
    """Return the workspace root: the nearest directory holding AGENTS.md."""
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "AGENTS.md").is_file():
            return candidate
    raise ConfigError(f"no workspace root (AGENTS.md) found above {current}")


def load_answers(root: Path) -> dict[str, Any]:
    """Copier answers; empty when the workspace was not created by Copier."""
    path = root / ANSWERS_FILE
    if not path.is_file():
        return {}
    data = read_yaml(path)
    return data if isinstance(data, dict) else {}


@dataclass(frozen=True)
class Registry:
    servers: dict[str, dict[str, Any]]
    sources: dict[str, Path] = field(default_factory=dict)


def registry_files(root: Path) -> list[Path]:
    files = [root / CORE_REGISTRY]
    packs = root / PACKS_DIR
    if packs.is_dir():
        files.extend(sorted(packs.glob("*/mcp/servers.yaml")))
    return files


def load_registry(root: Path) -> Registry:
    """Merge core and pack registries; validate each against the JSON schema."""
    schema = json.loads((root / REGISTRY_SCHEMA).read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    servers: dict[str, dict[str, Any]] = {}
    sources: dict[str, Path] = {}
    for path in registry_files(root):
        if not path.is_file():
            if path == root / CORE_REGISTRY:
                raise ConfigError(f"missing file: {path}")
            continue
        data = read_yaml(path)
        errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
        if errors:
            details = "; ".join(
                f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors
            )
            raise ConfigError(f"{path.relative_to(root)}: {details}")
        for name, server in (data.get("servers") or {}).items():
            if name in servers:
                raise ConfigError(
                    f"duplicate MCP server '{name}' in {path.relative_to(root)} "
                    f"and {sources[name].relative_to(root)}"
                )
            servers[name] = server
            sources[name] = path
    return Registry(servers=servers, sources=sources)


def load_action_tiers(root: Path) -> dict[str, Any]:
    data = read_yaml(root / ACTION_TIERS)
    if not isinstance(data, dict) or not isinstance(data.get("tiers"), dict):
        raise ConfigError(f"{ACTION_TIERS}: 'tiers' mapping required")
    for tier in ("T0", "T1", "T2", "T3"):
        decision = data["tiers"].get(tier, {}).get("decision")
        if decision not in ("allow", "ask", "deny"):
            raise ConfigError(f"{ACTION_TIERS}: tier {tier} needs decision allow|ask|deny")
    return data


def deep_merge(base: Any, override: Any) -> Any:
    if isinstance(base, dict) and isinstance(override, dict):
        merged = dict(base)
        for key, value in override.items():
            merged[key] = deep_merge(base.get(key), value) if key in base else value
        return merged
    return override


def load_models(root: Path, *, include_local: bool = True) -> dict[str, Any]:
    """models.yaml, deep-merged with models.local.yaml when present."""
    data = read_yaml(root / MODELS)
    if not isinstance(data, dict):
        raise ConfigError(f"{MODELS}: mapping required")
    local = root / MODELS_LOCAL
    if include_local and local.is_file():
        override = read_yaml(local)
        if isinstance(override, dict):
            data = deep_merge(data, override)
    profiles = data.get("profiles") or {}
    providers = data.get("providers") or {}
    for name, profile in profiles.items():
        if profile.get("provider") not in providers:
            raise ConfigError(f"{MODELS}: profile '{name}' uses unknown provider")
    if data.get("active_profile") not in profiles:
        raise ConfigError(f"{MODELS}: active_profile must name a profile")
    return data


def knowledge_root(root: Path) -> Path | None:
    """Vault location: external path from the answers, else knowledge/."""
    answers = load_answers(root)
    if answers.get("knowledge_location") == "external" and answers.get("knowledge_path"):
        return Path(str(answers["knowledge_path"]))
    candidate = root / "knowledge"
    return candidate if candidate.is_dir() else None


def split_frontmatter(text: str, path: Path) -> tuple[dict[str, Any], str]:
    """Split a Markdown file into YAML frontmatter and body."""
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        raise ConfigError(f"{path}: YAML frontmatter required")
    end = normalized.find("\n---\n", 4)
    if end == -1:
        raise ConfigError(f"{path}: unterminated frontmatter")
    try:
        meta = yaml.safe_load(normalized[4:end]) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path}: invalid frontmatter: {exc}") from exc
    if not isinstance(meta, dict):
        raise ConfigError(f"{path}: frontmatter must be a mapping")
    return meta, normalized[end + 5 :]


ROLE_FIELDS = ("name", "description", "model", "capabilities", "max_tier")
SIZE_CLASSES = ("large", "medium", "small")
CAPABILITIES = ("read", "search", "web", "write_local", "shell", "delegate", "external")
TIERS = ("T0", "T1", "T2", "T3")


@dataclass(frozen=True)
class Role:
    name: str
    description: str
    model: str
    capabilities: tuple[str, ...]
    max_tier: str
    skills: tuple[str, ...]
    body: str
    path: Path


def load_roles(root: Path) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    agents_dir = root / "agents"
    if not agents_dir.is_dir():
        return roles
    for path in sorted(agents_dir.glob("*.md")):
        meta, body = split_frontmatter(path.read_text(encoding="utf-8"), path)
        missing = [key for key in ROLE_FIELDS if key not in meta]
        if missing:
            raise ConfigError(f"{path}: missing fields {missing}")
        if meta["model"] not in SIZE_CLASSES:
            raise ConfigError(f"{path}: model must be one of {SIZE_CLASSES}")
        unknown = set(meta["capabilities"]) - set(CAPABILITIES)
        if unknown:
            raise ConfigError(f"{path}: unknown capabilities {sorted(unknown)}")
        if meta["max_tier"] not in TIERS:
            raise ConfigError(f"{path}: max_tier must be one of {TIERS}")
        name = str(meta["name"])
        if name in roles:
            raise ConfigError(f"{path}: duplicate role '{name}'")
        roles[name] = Role(
            name=name,
            description=str(meta["description"]).strip(),
            model=meta["model"],
            capabilities=tuple(meta["capabilities"]),
            max_tier=meta["max_tier"],
            skills=tuple(meta.get("skills") or ()),
            body=body,
            path=path,
        )
    return roles
