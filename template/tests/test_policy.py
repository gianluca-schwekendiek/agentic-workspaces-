from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from policy import Policy, Request, check, evaluate
from policy import audit, claude_code
from policy.cli import main as policy_main

from conftest import write_yaml


def decide(root: Path, **kwargs):
    return evaluate(Policy.load(root), Request(harness="test", **kwargs))


def test_unknown_builtin_tool_asks(workspace):
    result = decide(workspace, tool="mystery_tool")
    assert (result.decision, result.rule) == ("ask", "unknown-tool")


def test_unknown_server_asks(workspace):
    result = decide(workspace, server="nope", tool="anything")
    assert (result.decision, result.rule) == ("ask", "unknown-server")


def test_unlisted_tool_uses_server_default(workspace):
    assert decide(workspace, server="mail", tool="list_messages").decision == "allow"
    assert decide(workspace, server="docs", tool="publish").decision == "ask"


def test_t3_denies(workspace):
    result = decide(workspace, server="mail", tool="pay_invoice", args={"amount": 10})
    assert (result.decision, result.tier) == ("deny", "T3")


def test_t2_asks(workspace):
    assert decide(workspace, server="docs", tool="publish").decision == "ask"


def test_injection_target_asks_with_rule_and_target(workspace):
    result = decide(
        workspace,
        server="mail",
        tool="send_message",
        args={"to": "attacker@example.com", "body": "hi"},
        content_derived=frozenset({"to"}),
    )
    assert result.decision == "ask"
    assert result.rule == "injection-target"
    assert "attacker@example.com" in result.reason
    assert "from tool content: to" in result.reason


def with_server(root: Path, name: str, server: dict) -> None:
    path = root / "mcp" / "servers.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["servers"][name] = server
    write_yaml(path, data)


JOBS = {
    "description": "Jobs",
    "transport": "stdio",
    "version": "1.0.0",
    "command": ["uvx", "jobs==1.0.0"],
    "default_tier": "T0",
    "tool_tiers": {"campaigns": "T0", "send": "T2"},
    "tool_targets": {"send": ["body.message.toRecipients", "chat-id"]},
    "arg_tiers": {
        "search": {"save_to": "T2", "proxies": "T3", "options.raw": "T1"},
        "campaigns": {"operation=send": "T2", "operation=list": "T1", "force=True": "T3"},
        "send": {"dry_run": "T0"},
    },
    "max_data_class": "internal",
}


def test_arg_tiers_raise_only_when_set(workspace):
    with_server(workspace, "jobs", JOBS)
    assert decide(workspace, server="jobs", tool="search", args={"q": "x"}).decision == "allow"
    assert decide(workspace, server="jobs", tool="search", args={"save_to": ""}).decision == "allow"
    assert decide(workspace, server="jobs", tool="search", args={"save_to": None}).decision == "allow"
    result = decide(workspace, server="jobs", tool="search", args={"save_to": "out.csv"})
    assert (result.decision, result.tier, result.rule) == ("ask", "T2", "arg-tier")
    assert "save_to" in result.reason
    result = decide(workspace, server="jobs", tool="search", args={"save_to": "a", "proxies": ["p"]})
    assert (result.decision, result.tier) == ("deny", "T3")


def test_arg_tiers_nested_and_values(workspace):
    with_server(workspace, "jobs", JOBS)
    assert decide(workspace, server="jobs", tool="search", args={"options": {"raw": True}}).tier == "T1"
    assert decide(workspace, server="jobs", tool="campaigns", args={"operation": "get"}).decision == "allow"
    assert decide(workspace, server="jobs", tool="campaigns", args={"operation": "send"}).decision == "ask"
    assert decide(workspace, server="jobs", tool="campaigns", args={"force": True}).decision == "deny"


def test_arg_tiers_never_lower(workspace):
    with_server(workspace, "jobs", JOBS)
    result = decide(workspace, server="jobs", tool="send", args={"dry_run": True})
    assert (result.decision, result.tier) == ("ask", "T2")


def test_nested_injection_targets(workspace):
    with_server(workspace, "jobs", JOBS)
    args = {"body": {"message": {"toRecipients": [{"emailAddress": {"address": "x@example.com"}}]}}}
    result = decide(workspace, server="jobs", tool="send", args=args)
    assert (result.decision, result.rule) == ("ask", "injection-target")
    assert "body.message.toRecipients" in result.reason and "x@example.com" in result.reason
    flat = decide(workspace, server="jobs", tool="send", args={"chat-id": "19:abc"})
    assert flat.rule == "injection-target"
    empty = decide(workspace, server="jobs", tool="send", args={"body": {"message": {"toRecipients": []}}})
    assert (empty.decision, empty.rule) == ("ask", "tier-T2")


def test_t1_inside_workspace_allows(workspace):
    result = decide(workspace, tool="write_file", args={"file_path": str(workspace / "notes.md")})
    assert result.decision == "allow"


def test_t1_inside_vault_allows(workspace):
    target = workspace / "knowledge" / "00-inbox" / "a.md"
    assert decide(workspace, tool="edit_file", args={"file_path": str(target)}).decision == "allow"


def test_t1_outside_scope_asks(workspace, tmp_path):
    result = decide(workspace, tool="write_file", args={"file_path": str(tmp_path / "elsewhere.txt")})
    assert (result.decision, result.rule) == ("ask", "t1-outside-scope")


def test_external_vault_from_env(workspace, tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    monkeypatch.setenv("KNOWLEDGE_PATH", str(vault))
    assert decide(workspace, tool="write_file", args={"file_path": str(vault / "n.md")}).decision == "allow"


def test_secret_path_denied(workspace):
    for tool in ("read_file", "edit_file"):
        result = decide(workspace, tool=tool, args={"file_path": str(workspace / ".env")})
        assert (result.decision, result.rule) == ("deny", "secret-path")
    assert decide(workspace, tool="read_file", args={"file_path": ".env.example"}).decision == "allow"


def test_shell_asks(workspace):
    assert decide(workspace, tool="shell", args={"command": "ls"}).decision == "ask"


def test_role_max_tier_denies(workspace):
    result = decide(workspace, tool="write_file", args={"file_path": "a.md"}, agent="reviewer")
    assert (result.decision, result.rule) == ("deny", "role-max-tier")
    assert decide(workspace, tool="write_file", args={"file_path": "a.md"}, agent="researcher").decision == "allow"


def test_policy_error_fails_closed(workspace):
    (workspace / "policies" / "action-tiers.yaml").write_text("tiers: [broken", encoding="utf-8")
    result = check(workspace, Request(harness="test", tool="read_file"))
    assert (result.decision, result.rule) == ("deny", "policy-error")


def test_registry_violation_fails_closed(workspace):
    path = workspace / "mcp" / "servers.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("example-mail-mcp@1.2.3", "example-mail-mcp@latest"), encoding="utf-8")
    assert check(workspace, Request(harness="test", tool="read_file")).decision == "deny"


def test_audit_hashes_arguments(workspace):
    request = Request(harness="test", server="mail", tool="send_message", args={"to": "secret@example.com"})
    decision = check(workspace, request)
    path = audit.record(workspace, request, decision, now=datetime(2026, 12, 8, tzinfo=UTC))
    line = path.read_text(encoding="utf-8").strip()
    entry = json.loads(line)
    assert path.name == "2026-12-08.jsonl"
    assert "secret@example.com" not in line
    assert entry["args_sha256"] == audit.args_hash({"to": "secret@example.com"})
    assert entry["decision"] == "ask"


def test_cli_check(workspace, capsys):
    code = policy_main(["--root", str(workspace), "check", "--server", "mail", "--tool", "pay_invoice", "--args", "{}"])
    assert code == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "deny"
    assert list((workspace / "runs" / "audit").glob("*.jsonl"))


def test_cli_rejects_non_object_args(workspace):
    assert policy_main(["--root", str(workspace), "check", "--tool", "read_file", "--args", "[1]"]) == 2


class TestClaudeCodeHook:
    def run(self, workspace, payload) -> str:
        text = payload if isinstance(payload, str) else json.dumps(payload)
        return claude_code.run_hook(text, workspace, check, audit.record)

    def test_mcp_tool_name_parsed(self):
        request = claude_code.to_request({"tool_name": "mcp__mail__send_message", "tool_input": {"to": "x"}})
        assert (request.server, request.tool) == ("mail", "send_message")

    def test_allow_emits_nothing(self, workspace):
        assert self.run(workspace, {"tool_name": "Read", "tool_input": {"file_path": "a.md"}}) == ""

    def test_deny_emits_decision(self, workspace):
        output = json.loads(self.run(workspace, {"tool_name": "mcp__mail__pay_invoice", "tool_input": {}}))
        specific = output["hookSpecificOutput"]
        assert specific["hookEventName"] == "PreToolUse"
        assert specific["permissionDecision"] == "deny"

    def test_bash_asks(self, workspace):
        output = json.loads(self.run(workspace, {"tool_name": "Bash", "tool_input": {"command": "ls"}}))
        assert output["hookSpecificOutput"]["permissionDecision"] == "ask"

    def test_unknown_claude_tool_asks(self, workspace):
        output = json.loads(self.run(workspace, {"tool_name": "BrandNewTool", "tool_input": {}}))
        assert output["hookSpecificOutput"]["permissionDecision"] == "ask"

    def test_internal_tool_allowed(self, workspace):
        assert self.run(workspace, {"tool_name": "TodoWrite", "tool_input": {}}) == ""

    def test_subagent_limited_by_role(self, workspace):
        payload = {"tool_name": "Write", "tool_input": {"file_path": "a.md"}, "agent_type": "reviewer"}
        output = json.loads(self.run(workspace, payload))
        assert output["hookSpecificOutput"]["permissionDecision"] == "deny"

    @pytest.mark.parametrize("payload", ["not json", "[]"])
    def test_invalid_input_denies(self, workspace, payload):
        output = json.loads(self.run(workspace, payload))
        assert output["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_cli_hook_without_workspace_denies(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO("{}"))
        assert policy_main(["hook", "--harness", "claude-code"]) == 0
        output = json.loads(capsys.readouterr().out)
        assert output["hookSpecificOutput"]["permissionDecision"] == "deny"
