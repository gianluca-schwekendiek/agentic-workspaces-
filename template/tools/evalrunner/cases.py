"""Load and validate eval case files (evals/*.yaml, packs/*/evals/*.yaml)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema

from policy.config import PACKS_DIR, ConfigError, read_yaml
from sync.sources import Skill, load_skills

EVALS_DIR = Path("evals")
SCHEMA = EVALS_DIR / "evals.schema.json"
DEFAULT_DATA_CLASS = "internal"
NO_SKILL = "none"


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    prompt: str
    skill: str | None
    data_class: str
    expect: str | None
    checks: tuple[dict[str, Any], ...]
    path: Path

    @property
    def key(self) -> str:
        return f"{self.skill or '-'}/{self.id}"


@dataclass(frozen=True)
class EvalSuite:
    root: Path
    skills: dict[str, Skill]
    cases: list[Case] = field(default_factory=list)


def case_files(root: Path) -> list[Path]:
    files = sorted((root / EVALS_DIR).glob("*.yaml")) if (root / EVALS_DIR).is_dir() else []
    packs = root / PACKS_DIR
    if packs.is_dir():
        files.extend(sorted(packs.glob("*/evals/*.yaml")))
    return files


def load_suite(root: Path) -> EvalSuite:
    """Validate every case file against the schema and the workspace skills."""
    schema = json.loads((root / SCHEMA).read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    skills = load_skills(root)
    cases: list[Case] = []
    seen: dict[str, Path] = {}
    for path in case_files(root):
        rel = path.relative_to(root).as_posix()
        data = read_yaml(path)
        errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
        if errors:
            where = "/".join(str(part) for part in errors[0].path) or "(root)"
            raise ConfigError(f"{rel}: {where}: {errors[0].message}")
        default_skill = data.get("skill")
        if default_skill is not None and default_skill not in skills:
            raise ConfigError(f"{rel}: unknown skill '{default_skill}'")
        for raw in data["cases"]:
            skill = raw.get("skill", default_skill)
            if skill is not None and skill not in skills:
                raise ConfigError(f"{rel}: case '{raw['id']}': unknown skill '{skill}'")
            expect = None
            if raw["kind"] == "trigger":
                expect = raw.get("expect", skill)
                if expect is None:
                    raise ConfigError(f"{rel}: case '{raw['id']}': trigger needs 'expect' or a skill")
                if expect != NO_SKILL and expect not in skills:
                    raise ConfigError(f"{rel}: case '{raw['id']}': unknown expected skill '{expect}'")
            elif skill is None:
                raise ConfigError(f"{rel}: case '{raw['id']}': response case needs a skill")
            case = Case(
                id=raw["id"],
                kind=raw["kind"],
                prompt=raw["prompt"].strip(),
                skill=skill,
                data_class=raw.get("data_class", DEFAULT_DATA_CLASS),
                expect=expect,
                checks=tuple(raw.get("checks") or ()),
                path=path,
            )
            if case.key in seen:
                raise ConfigError(f"{rel}: duplicate case '{case.key}' (also {seen[case.key].relative_to(root).as_posix()})")
            seen[case.key] = path
            cases.append(case)
    return EvalSuite(root=root, skills=skills, cases=cases)
