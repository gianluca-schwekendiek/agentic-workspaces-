"""Command line: `agentic-models` - merged model profiles as JSON for scripts.

Unlike the generated `.claude/profiles/*.json`, this output includes the
machine-specific overrides from `models.local.yaml` (ADR-016).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from policy.config import ConfigError, find_root, load_models

from .claude_code import profile_env


def describe(root: Path) -> dict[str, Any]:
    config = load_models(root, include_local=True)
    providers = config.get("providers") or {}
    profiles: dict[str, Any] = {}
    for name, profile in sorted((config.get("profiles") or {}).items()):
        provider = providers[profile["provider"]]
        claude = profile_env(config, name)
        profiles[name] = {
            "description": profile.get("description", ""),
            "provider": profile["provider"],
            "api": provider.get("api"),
            "base_url": provider.get("base_url"),
            "models": sorted({str(model) for model in (profile.get("models") or {}).values()}),
            "claude_code": None if claude is None else {"env": claude[0], "secret_env": claude[1]},
        }
    return {"active_profile": config["active_profile"], "profiles": profiles}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agentic-models", description="Print the merged model profiles as JSON"
    )
    parser.add_argument("--root", type=Path, help="workspace root (default: nearest AGENTS.md)")
    args = parser.parse_args(argv)
    try:
        root = (args.root or find_root()).resolve()
        print(json.dumps(describe(root), indent=2, sort_keys=True))
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
