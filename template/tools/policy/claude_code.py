"""Thin Claude Code PreToolUse adapter around the policy engine.

The hook only tightens: `allow` produces no output, so Claude Code's own
permission flow (generated .claude/settings.json) still applies.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .engine import Decision, Request

HARNESS = "claude-code"

# Claude Code tool name -> neutral built-in name (policies/action-tiers.yaml).
BUILTIN_TOOLS: dict[str, str] = {
    "Read": "read_file",
    "Glob": "search_files",
    "Grep": "search_files",
    "WebSearch": "web_search",
    "WebFetch": "web_fetch",
    "Write": "write_file",
    "Edit": "edit_file",
    "NotebookEdit": "edit_file",
    "Bash": "shell",
    "PowerShell": "shell",
    # Session-internal tools without effect outside the conversation.
    "Agent": "internal",
    "Task": "internal",
    "TodoWrite": "internal",
    "TaskCreate": "internal",
    "TaskGet": "internal",
    "TaskList": "internal",
    "TaskUpdate": "internal",
    "Skill": "internal",
    "ToolSearch": "internal",
    "AskUserQuestion": "internal",
    "EnterPlanMode": "internal",
    "ExitPlanMode": "internal",
}


def to_request(payload: dict[str, Any]) -> Request:
    tool_name = str(payload.get("tool_name", ""))
    args = payload.get("tool_input") or {}
    if not isinstance(args, dict):
        args = {"value": args}
    agent = payload.get("agent_type")
    if tool_name.startswith("mcp__"):
        parts = tool_name.split("__", 2)
        if len(parts) == 3 and parts[1] and parts[2]:
            return Request(HARNESS, tool=parts[2], server=parts[1], args=args, agent=agent)
    neutral = BUILTIN_TOOLS.get(tool_name, tool_name)
    return Request(HARNESS, tool=neutral, server=None, args=args, agent=agent)


def to_output(decision: Decision) -> dict[str, Any] | None:
    if decision.decision == "allow":
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision.decision,
            "permissionDecisionReason": f"[policy:{decision.rule}] {decision.reason}",
        }
    }


def run_hook(stdin_text: str, root: Path, evaluate_fn, record_fn) -> str:
    """Return the text to print on stdout (empty for no decision)."""
    try:
        payload = json.loads(stdin_text)
        if not isinstance(payload, dict):
            raise ValueError("hook input must be a JSON object")
        request = to_request(payload)
    except ValueError as exc:
        decision = Decision("deny", f"invalid hook input: {exc}", rule="policy-error")
        return json.dumps(to_output(decision))
    decision = evaluate_fn(root, request)
    try:
        record_fn(root, request, decision)
    except OSError as exc:
        decision = Decision("deny", f"audit log not writable: {exc}", decision.tier, "policy-error")
    output = to_output(decision)
    return json.dumps(output, ensure_ascii=False) if output else ""
