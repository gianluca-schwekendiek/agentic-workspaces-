from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from policy.config import ConfigError
from sync.cli import build_outputs, main as sync_main
from sync.writer import SYNC_MANIFEST, apply

from conftest import add_skill, write_yaml


def run_sync(root: Path, *extra: str) -> int:
    return sync_main(["--root", str(root), "--quiet", *extra])


def frontmatter(text: str) -> dict:
    return yaml.safe_load(text.split("---\n")[1])


def test_generates_claude_code_files(workspace):
    assert run_sync(workspace) == 0
    assert "@AGENTS.md" in (workspace / "CLAUDE.md").read_text(encoding="utf-8")

    agent = (workspace / ".claude/agents/researcher.md").read_text(encoding="utf-8")
    meta = frontmatter(agent)
    assert meta["model"] == "sonnet"
    assert meta["tools"] == "Read, Glob, Grep, WebSearch, WebFetch"
    assert "Body text." in agent

    assert (workspace / ".claude/skills/summarize/SKILL.md").is_file()

    mcp = json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    assert mcp["mail"] == {
        "type": "stdio",
        "command": "cmd",
        "args": ["/c", "npx", "-y", "example-mail-mcp@1.2.3"],
        "env": {"MAIL_TOKEN": "${MAIL_TOKEN}"},
    }
    assert mcp["docs"]["headers"] == {"Authorization": "Bearer ${DOCS_TOKEN}"}


def test_mcp_json_remote_oauth_and_defaults(workspace):
    path = workspace / "mcp" / "servers.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["servers"]["remote"] = {
        "description": "Remote service without a pinnable version",
        "transport": "http",
        "url": "https://remote.example.com/mcp",
        "oauth": {"client_id": "abc", "callback_port": 12798},
        "default_tier": "T2",
        "max_data_class": "internal",
    }
    data["servers"]["local"] = {
        "description": "uvx server",
        "transport": "stdio",
        "version": "1.0.0",
        "command": ["uvx", "local-mcp==1.0.0"],
        "env": {"LOCAL_TENANT": "${LOCAL_TENANT:-consumers}", "LOCAL_KEY": "${LOCAL_KEY:-}"},
        "default_tier": "T0",
        "max_data_class": "public",
    }
    write_yaml(path, data)
    assert run_sync(workspace) == 0
    mcp = json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    assert mcp["remote"] == {
        "type": "http",
        "url": "https://remote.example.com/mcp",
        "oauth": {"clientId": "abc", "callbackPort": 12798},
    }
    assert mcp["local"]["command"] == "uvx"
    assert mcp["local"]["env"]["LOCAL_TENANT"] == "${LOCAL_TENANT:-consumers}"


@pytest.mark.parametrize(
    "change",
    [
        {"env": {"MAIL_TOKEN": "literal-secret"}},
        {"env": {"MAIL_TOKEN": "${MAIL_TOKEN:-${OTHER}}"}},
        {"version": None},
        {"oauth": {"client_id": "x"}},
        {"arg_tiers": {"send_message": {"to": "T9"}}},
        {"arg_tiers": {"send_message": {}}},
    ],
)
def test_registry_schema_rejects(workspace, change):
    path = workspace / "mcp" / "servers.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    server = data["servers"]["mail"]
    for key, value in change.items():
        if value is None:
            server.pop(key)
        else:
            server[key] = value
    write_yaml(path, data)
    with pytest.raises(ConfigError):
        build_outputs(workspace)


def test_settings_permissions_and_hook(workspace):
    run_sync(workspace)
    settings = json.loads((workspace / ".claude/settings.json").read_text(encoding="utf-8"))
    rules = settings["permissions"]
    assert "Read" in rules["allow"] and "Edit(/**)" in rules["allow"]
    assert "Bash" in rules["ask"]
    assert "mcp__mail" in rules["allow"]
    assert "mcp__mail__send_message" in rules["ask"]
    assert "mcp__mail__pay_invoice" in rules["deny"]
    assert "mcp__docs" not in rules["allow"] + rules["ask"]  # T2 default enforced by hook
    assert "mcp__docs__search" in rules["allow"]
    assert "Read(/**/.env)" in rules["deny"]
    hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]
    assert hook["onFailure"] == "block"
    assert hook["args"][-3:] == ["hook", "--harness", "claude-code"]
    assert settings["attribution"] == {"commit": "", "pr": "", "sessionUrl": False}
    assert "env" not in settings


def test_profiles(workspace):
    run_sync(workspace)
    profiles = workspace / ".claude/profiles"
    assert sorted(p.name for p in profiles.iterdir()) == ["cloud.json", "default.json", "local.json"]
    default = json.loads((profiles / "default.json").read_text(encoding="utf-8"))
    assert default["env"]["ANTHROPIC_DEFAULT_OPUS_MODEL"] == "claude-opus-5-5"
    assert default["env"]["ANTHROPIC_MODEL"] == "claude-opus-5-5"
    assert "ANTHROPIC_BASE_URL" not in default["env"]
    local = json.loads((profiles / "local.json").read_text(encoding="utf-8"))
    assert local["env"]["ANTHROPIC_BASE_URL"] == "http://localhost:11434"
    assert local["env"]["ANTHROPIC_AUTH_TOKEN"] == "ollama"
    cloud = json.loads((profiles / "cloud.json").read_text(encoding="utf-8"))
    assert cloud["secret_env"] == {"ANTHROPIC_AUTH_TOKEN": "OLLAMA_API_KEY"}


def test_models_local_does_not_change_outputs(workspace):
    before = build_outputs(workspace)
    write_yaml(workspace / "models.local.yaml", {"active_profile": "local", "profiles": {"local": {"models": {"large": "other:2"}}}})
    assert build_outputs(workspace) == before


def test_native_manifest(workspace):
    run_sync(workspace)
    manifest = json.loads((workspace / ".agentic/native.json").read_text(encoding="utf-8"))
    assert [role["name"] for role in manifest["roles"]] == ["researcher", "reviewer"]
    assert manifest["mcp_servers"]["mail"]["source"] == "mcp/servers.yaml"


def test_idempotent(workspace):
    run_sync(workspace)
    report = apply(workspace, build_outputs(workspace), check=False)
    assert report.written == [] and report.removed == []
    assert run_sync(workspace, "--check") == 0


def test_check_detects_drift_and_writes_nothing(workspace):
    run_sync(workspace)
    target = workspace / ".claude/agents/researcher.md"
    target.write_text("edited by hand\n", encoding="utf-8")
    assert run_sync(workspace, "--check") == 1
    assert target.read_text(encoding="utf-8") == "edited by hand\n"


def test_check_ignores_crlf(workspace):
    run_sync(workspace)
    target = workspace / "CLAUDE.md"
    target.write_bytes(target.read_bytes().replace(b"\n", b"\r\n"))
    assert run_sync(workspace, "--check") == 0


def test_check_on_fresh_workspace_reports_missing(workspace):
    assert run_sync(workspace, "--check") == 1


def test_removed_source_removes_stale_output(workspace):
    run_sync(workspace)
    (workspace / "skills/summarize/SKILL.md").unlink()
    (workspace / "skills/summarize").rmdir()
    assert run_sync(workspace, "--check") == 1
    run_sync(workspace)
    assert not (workspace / ".claude/skills/summarize").exists()
    manifest = json.loads((workspace / SYNC_MANIFEST).read_text(encoding="utf-8"))
    assert ".claude/skills/summarize/SKILL.md" not in manifest["generated"]


def test_adapter_flags_from_answers(workspace):
    run_sync(workspace)
    write_yaml(workspace / ".copier-answers.yml", {"adapter_claude_code": False, "adapter_native": True})
    run_sync(workspace)
    assert not (workspace / "CLAUDE.md").exists()
    assert not (workspace / ".claude/settings.json").exists()
    assert (workspace / ".agentic/native.json").is_file()


def test_pack_skills_and_servers_are_merged(workspace):
    add_skill(workspace / "packs/research/skills", "deep-dive")
    write_yaml(
        workspace / "packs/research/mcp/servers.yaml",
        {"version": 1, "servers": {"search": {
            "description": "Search", "transport": "http", "version": "1.0.0",
            "url": "https://search.example.com/mcp", "default_tier": "T0",
            "max_data_class": "public", "pack": "research"}}},
    )
    run_sync(workspace)
    assert (workspace / ".claude/skills/deep-dive/SKILL.md").is_file()
    assert "search" in json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]


def test_server_name_collision_is_error(workspace):
    write_yaml(workspace / "packs/x/mcp/servers.yaml", {"version": 1, "servers": {"mail": {
        "description": "Dup", "transport": "http", "version": "1.0.0", "url": "https://x.example.com",
        "default_tier": "T0", "max_data_class": "public"}}})
    with pytest.raises(ConfigError, match="duplicate MCP server"):
        build_outputs(workspace)
    assert run_sync(workspace) == 2


@pytest.mark.parametrize(
    ("directory", "declared"),
    [("Bad-Name", None), ("a--b", None), ("mismatch", "other-name")],
)
def test_invalid_skill_is_error(workspace, directory, declared):
    add_skill(workspace / "skills", directory, declared=declared)
    with pytest.raises(ConfigError):
        build_outputs(workspace)


def test_unknown_capability_is_error(workspace):
    (workspace / "agents/bad.md").write_text(
        "---\nname: bad\ndescription: x\nmodel: medium\ncapabilities: [fly]\nmax_tier: T0\n---\nBody\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="unknown capabilities"):
        build_outputs(workspace)


def test_latest_pin_is_error(workspace):
    path = workspace / "mcp/servers.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("@1.2.3", "@latest"), encoding="utf-8")
    assert run_sync(workspace) == 2
