"""Collect and validate the neutral sources that adapters are built from."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from policy.config import (
    ConfigError,
    Registry,
    Role,
    load_action_tiers,
    load_answers,
    load_models,
    load_registry,
    load_roles,
    split_frontmatter,
)

# agentskills.io specification: name rules.
SKILL_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
IGNORED_PARTS = {"__pycache__", ".pytest_cache", ".DS_Store", "Thumbs.db"}


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    directory: Path


@dataclass(frozen=True)
class Sources:
    root: Path
    answers: dict[str, Any]
    roles: dict[str, Role]
    skills: dict[str, Skill]
    registry: Registry
    tiers: dict[str, Any]
    # Committed outputs depend only on models.yaml, never on models.local.yaml.
    models: dict[str, Any]

    def adapter_enabled(self, name: str) -> bool:
        return bool(self.answers.get(f"adapter_{name}", True))


def skill_dirs(root: Path) -> list[Path]:
    found = sorted((root / "skills").glob("*/SKILL.md")) if (root / "skills").is_dir() else []
    packs = root / "packs"
    if packs.is_dir():
        found.extend(sorted(packs.glob("*/skills/*/SKILL.md")))
    return [path.parent for path in found]


def load_skills(root: Path) -> dict[str, Skill]:
    skills: dict[str, Skill] = {}
    for directory in skill_dirs(root):
        path = directory / "SKILL.md"
        meta, _ = split_frontmatter(path.read_text(encoding="utf-8"), path)
        name = meta.get("name")
        description = meta.get("description")
        if not isinstance(name, str) or not SKILL_NAME.match(name) or len(name) > 64:
            raise ConfigError(f"{path}: invalid skill name {name!r} (a-z, 0-9, single '-', max 64)")
        if name != directory.name:
            raise ConfigError(f"{path}: name '{name}' must match directory '{directory.name}'")
        if not isinstance(description, str) or not 1 <= len(description) <= 1024:
            raise ConfigError(f"{path}: description must be 1-1024 characters")
        compatibility = meta.get("compatibility")
        if compatibility is not None and not 1 <= len(str(compatibility)) <= 500:
            raise ConfigError(f"{path}: compatibility must be 1-500 characters")
        if name in skills:
            raise ConfigError(f"{path}: duplicate skill '{name}' (also {skills[name].directory})")
        skills[name] = Skill(name=name, description=description.strip(), directory=directory)
    return skills


def skill_files(skill: Skill) -> list[Path]:
    return sorted(
        path
        for path in skill.directory.rglob("*")
        if path.is_file() and not IGNORED_PARTS.intersection(path.relative_to(skill.directory).parts)
    )


def load_sources(root: Path) -> Sources:
    if not (root / "AGENTS.md").is_file():
        raise ConfigError(f"missing file: {root / 'AGENTS.md'}")
    roles = load_roles(root)
    skills = load_skills(root)
    for role in roles.values():
        unknown = [name for name in role.skills if name not in skills]
        if unknown:
            raise ConfigError(f"{role.path}: unknown skills {unknown}")
    return Sources(
        root=root,
        answers=load_answers(root),
        roles=roles,
        skills=skills,
        registry=load_registry(root),
        tiers=load_action_tiers(root),
        models=load_models(root, include_local=False),
    )
