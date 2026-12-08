"""Command line: `repo-check commit-msg <file>` | `repo-check commits <range>`."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .commits import check_message, check_range


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="repo-check", description="Repository checks")
    commands = parser.add_subparsers(dest="command", required=True)
    msg = commands.add_parser("commit-msg", help="check a commit message file (git commit-msg hook)")
    msg.add_argument("file", type=Path)
    rng = commands.add_parser("commits", help="check messages and identities of a revision range")
    rng.add_argument("range", help="git revision range, e.g. origin/main..HEAD")
    rng.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)

    if args.command == "commit-msg":
        problems = check_message(args.file.read_text(encoding="utf-8"))
    else:
        try:
            problems = check_range(args.repo, args.range)
        except subprocess.CalledProcessError as exc:
            print(f"error: git log failed: {exc.stderr.strip()}", file=sys.stderr)
            return 2
    for problem in problems:
        print(f"commit check: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
