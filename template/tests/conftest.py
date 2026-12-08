"""Fixtures: a minimal, self-contained workspace built in a temp directory.

Policies and the registry schema are copied from this workspace so the tests
exercise the real files; everything else is written by the fixture.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

SOURCE_ROOT = Path(__file__).resolve().parents[1]

REGISTRY = {
    "version": 1,
    "servers": {
        "mail": {
            "description": "Mail",
            "transport": "stdio",
            "version": "1.2.3",
            "command": ["npx", "-y", "example-mail-mcp@1.2.3"],
            "env": {"MAIL_TOKEN": "${MAIL_TOKEN}"},
            "default_tier": "T0",
            "tool_tiers": {"send_message": "T2", "pay_invoice": "T3", "save_draft": "T1"},
            "tool_targets": {"send_message": ["to", "cc"]},
            "max_data_class": "personal",
        },
        "docs": {
            "description": "Docs",
            "transport": "http",
            "version": "2.0.0",
            "url": "https://docs.example.com/mcp",
            "headers": {"Authorization": "Bearer ${DOCS_TOKEN}"},
            "default_tier": "T2",
            "tool_tiers": {"search": "T0"},
            "max_data_class": "public",
        },
    },
}

MODELS = {
    "version": 1,
    "size_classes": ["large", "medium", "small"],
    "providers": {
        "anthropic": {
            "api": "anthropic",
            "base_url": "https://api.anthropic.com",
            "api_key_env": "ANTHROPIC_API_KEY",
            "max_data_class": "internal",
        },
        "ollama-local": {
            "api": "anthropic",
            "base_url": "http://localhost:11434",
            "auth_token": "ollama",
            "max_data_class": "personal",
        },
        "ollama-cloud": {
            "api": "anthropic",
            "base_url": "https://ollama.com",
            "api_key_env": "OLLAMA_API_KEY",
            "max_data_class": "internal",
        },
        "openai-compatible": {
            "api": "openai",
            "base_url_env": "OPENAI_COMPATIBLE_BASE_URL",
            "api_key_env": "OPENAI_COMPATIBLE_API_KEY",
            "max_data_class": "internal",
        },
    },
    "profiles": {
        "default": {
            "provider": "anthropic",
            "models": {"large": "claude-opus-5-5", "medium": "claude-sonnet-5-5", "small": "claude-haiku-5-5"},
            "primary": "large",
        },
        "local": {
            "provider": "ollama-local",
            "models": {"large": "m:1", "medium": "m:1", "small": "m:1"},
            "primary": "medium",
        },
        "cloud": {
            "provider": "ollama-cloud",
            "models": {"large": "c:1", "medium": "c:1", "small": "c:1"},
            "primary": "medium",
        },
        "other": {
            "provider": "openai-compatible",
            "models": {"large": "x", "medium": "x", "small": "x"},
            "primary": "medium",
        },
    },
    "active_profile": "default",
}

ROLE = """---
name: {name}
description: Test role {name}
model: {model}
capabilities: {capabilities}
max_tier: {max_tier}
---

# Role {name}

Body text.
"""

SKILL = """---
name: {name}
description: Does {name} things. Use when testing.
---

# {name}
"""


def write_yaml(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def add_role(root: Path, name: str, *, model: str = "medium", capabilities: str = "[read, web]", max_tier: str = "T1") -> None:
    path = root / "agents" / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ROLE.format(name=name, model=model, capabilities=capabilities, max_tier=max_tier), encoding="utf-8")


def add_skill(base: Path, name: str, *, declared: str | None = None) -> Path:
    directory = base / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SKILL.md").write_text(SKILL.format(name=declared or name), encoding="utf-8")
    return directory


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("KNOWLEDGE_PATH", raising=False)
    root = tmp_path / "ws"
    (root / "policies").mkdir(parents=True)
    for name in ("action-tiers.yaml", "data-classes.yaml"):
        shutil.copy(SOURCE_ROOT / "policies" / name, root / "policies" / name)
    (root / "mcp").mkdir()
    shutil.copy(SOURCE_ROOT / "mcp" / "servers.schema.json", root / "mcp" / "servers.schema.json")
    write_yaml(root / "mcp" / "servers.yaml", REGISTRY)
    write_yaml(root / "models.yaml", MODELS)
    (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
    (root / "knowledge").mkdir()
    add_role(root, "researcher")
    add_role(root, "reviewer", capabilities="[read, search]", max_tier="T0")
    add_skill(root / "skills", "summarize")
    return root
