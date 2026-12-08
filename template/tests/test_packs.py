"""Checks the packs shipped with this workspace (registries, skills, evals)."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
import yaml
from evalrunner.cases import load_suite
from policy.config import split_frontmatter
from sync.sources import load_skills

SOURCE_ROOT = Path(__file__).resolve().parents[1]
REGISTRIES = sorted(SOURCE_ROOT.glob("packs/*/mcp/servers.yaml"))
SKILLS = sorted(SOURCE_ROOT.glob("packs/*/skills/*/SKILL.md"))


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.mark.skipif(not REGISTRIES, reason="no packs in this workspace")
@pytest.mark.parametrize("path", REGISTRIES, ids=lambda p: p.parts[-3])
def test_pack_registry(path: Path):
    schema = json.loads((SOURCE_ROOT / "mcp" / "servers.schema.json").read_text(encoding="utf-8"))
    data = load(path)
    jsonschema.validate(data, schema)
    pack = path.parts[-3]
    for name, server in data["servers"].items():
        assert server["pack"] == pack, name
        # Unknown tools must ask (ADR-018).
        assert server["default_tier"] == "T2", name
        tiers = server.get("tool_tiers") or {}
        for tool in list(server.get("tool_targets") or {}) + list(server.get("arg_tiers") or {}):
            assert tool in tiers, f"{name}.{tool} has rules but no tier"
        for tool, targets in (server.get("tool_targets") or {}).items():
            assert tiers[tool] == "T2", f"{name}.{tool}: targets only apply to T2"


@pytest.mark.skipif(not SKILLS, reason="no packs in this workspace")
def test_pack_skills():
    skills = load_skills(SOURCE_ROOT)
    for path in SKILLS:
        meta, _ = split_frontmatter(path.read_text(encoding="utf-8"), path)
        assert meta["name"] in skills
        assert meta["metadata"]["pack"] == path.parts[-4]


@pytest.mark.skipif(not SKILLS, reason="no packs in this workspace")
def test_pack_skills_have_evals():
    """Every pack skill has a trigger and a response case (ADR-020)."""
    suite = load_suite(SOURCE_ROOT)
    for path in SKILLS:
        name = path.parts[-2]
        kinds = {case.kind for case in suite.cases if case.skill == name}
        assert kinds == {"trigger", "response"}, f"{name}: {sorted(kinds)}"
        for case in suite.cases:
            if case.skill == name:
                assert case.path.parts[-3] == path.parts[-4], f"{case.key} not in its pack"
