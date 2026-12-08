"""Command line: `policy check` and `policy hook`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import audit, claude_code
from .config import ConfigError, find_root
from .engine import Decision, Request, check


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="policy", description="Workspace policy engine")
    parser.add_argument("--root", type=Path, help="workspace root (default: nearest AGENTS.md)")
    sub = parser.add_subparsers(dest="command", required=True)

    check_cmd = sub.add_parser("check", help="evaluate one tool call")
    check_cmd.add_argument("--server", help="MCP server; omit for a built-in tool")
    check_cmd.add_argument("--tool", required=True)
    check_cmd.add_argument("--args", default="{}", help="tool arguments as JSON object")
    check_cmd.add_argument("--harness", default="native")
    check_cmd.add_argument("--agent", help="role name (agents/<name>.md)")
    check_cmd.add_argument(
        "--content-derived",
        action="append",
        default=[],
        metavar="ARG",
        help="argument whose value came from tool content (repeatable)",
    )
    check_cmd.add_argument("--no-audit", action="store_true")

    hook_cmd = sub.add_parser("hook", help="harness hook adapter (reads stdin)")
    hook_cmd.add_argument("--harness", choices=["claude-code"], required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        root = (args.root or find_root()).resolve()
    except ConfigError as exc:
        if args.command == "hook":
            # Fail closed: without a workspace there is no policy.
            print(json.dumps(claude_code.to_output(Decision("deny", str(exc), rule="policy-error"))))
            return 0
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.command == "hook":
        sys.stdout.write(claude_code.run_hook(sys.stdin.read(), root, check, audit.record))
        return 0

    try:
        tool_args = json.loads(args.args)
        if not isinstance(tool_args, dict):
            raise ValueError("--args must be a JSON object")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    request = Request(
        harness=args.harness,
        tool=args.tool,
        server=args.server,
        args=tool_args,
        agent=args.agent,
        content_derived=frozenset(args.content_derived),
    )
    decision = check(root, request)
    if not args.no_audit:
        audit.record(root, request, decision)
    print(json.dumps(decision.as_dict(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
