from __future__ import annotations

import json

from conftest import write_yaml
from sync.models import describe, main as models_main


def test_describe_lists_profiles_with_claude_env(workspace):
    data = describe(workspace)
    assert data["active_profile"] == "default"
    local = data["profiles"]["local"]
    assert local["base_url"] == "http://localhost:11434"
    assert local["models"] == ["m:1"]
    assert local["claude_code"]["env"]["ANTHROPIC_AUTH_TOKEN"] == "ollama"
    assert data["profiles"]["cloud"]["claude_code"]["secret_env"] == {"ANTHROPIC_AUTH_TOKEN": "OLLAMA_API_KEY"}
    assert data["profiles"]["other"]["claude_code"] is None


def test_describe_applies_local_overrides(workspace):
    write_yaml(
        workspace / "models.local.yaml",
        {"active_profile": "local", "profiles": {"local": {"models": {"large": "big:2"}}}},
    )
    data = describe(workspace)
    assert data["active_profile"] == "local"
    assert data["profiles"]["local"]["models"] == ["big:2", "m:1"]
    assert data["profiles"]["local"]["claude_code"]["env"]["ANTHROPIC_DEFAULT_OPUS_MODEL"] == "big:2"


def test_cli_prints_json(workspace, capsys):
    assert models_main(["--root", str(workspace)]) == 0
    assert "local" in json.loads(capsys.readouterr().out)["profiles"]


def test_cli_config_error(workspace):
    write_yaml(workspace / "models.local.yaml", {"active_profile": "missing"})
    assert models_main(["--root", str(workspace)]) == 2
