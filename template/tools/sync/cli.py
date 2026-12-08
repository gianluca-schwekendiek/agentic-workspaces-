"""Command line: `agentic-sync [--check]`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from policy.config import ConfigError, find_root

from . import claude_code, native
from .sources import load_sources
from .writer import apply


def build_outputs(root: Path) -> dict[str, bytes]:
    sources = load_sources(root)
    outputs: dict[str, bytes] = {}
    if sources.adapter_enabled("claude_code"):
        outputs.update(claude_code.build(sources))
    if sources.adapter_enabled("native"):
        outputs.update(native.build(sources))
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agentic-sync", description="Generate harness adapters from the neutral sources"
    )
    parser.add_argument("--root", type=Path, help="workspace root (default: nearest AGENTS.md)")
    parser.add_argument("--check", action="store_true", help="report drift, write nothing")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    try:
        root = (args.root or find_root()).resolve()
        report = apply(root, build_outputs(root), check=args.check)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.check:
        if report.drift:
            print("adapters out of date (run `uv run agentic-sync`):", file=sys.stderr)
            for entry in report.drift:
                print(f"  {entry}", file=sys.stderr)
            return 1
        if not args.quiet:
            print("adapters up to date")
        return 0
    if not args.quiet:
        for entry in report.written:
            print(f"wrote   {entry}")
        for entry in report.removed:
            print(f"removed {entry}")
        if not report.written and not report.removed:
            print("adapters up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
