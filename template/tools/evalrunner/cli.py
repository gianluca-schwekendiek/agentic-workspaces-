"""Command line: `agentic-evals check | list | run` (ADR-020)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from policy.config import ConfigError, find_root, load_models

from .cases import Case, EvalSuite, load_suite
from .checks import FAIL, PASS
from .client import DEFAULT_MAX_TOKENS, DEFAULT_TIMEOUT, Target, complete, resolve_target
from .runner import ERROR, data_class_ranks, run_case, summary, write_results


def select(suite: EvalSuite, skills: list[str], packs: list[str], ids: list[str], kinds: list[str]) -> list[Case]:
    chosen = []
    for case in suite.cases:
        rel = case.path.relative_to(suite.root).parts
        pack = rel[1] if rel[0] == "packs" else None
        if skills and case.skill not in skills and case.expect not in skills:
            continue
        if packs and pack not in packs:
            continue
        if ids and case.id not in ids:
            continue
        if kinds and case.kind not in kinds:
            continue
        chosen.append(case)
    return chosen


def _describe(target: Target) -> str:
    return f"{target.profile} ({target.provider}, {target.model}, max_data_class={target.max_data_class})"


def cmd_check(suite: EvalSuite) -> int:
    covered = {case.skill for case in suite.cases if case.skill}
    missing = sorted(set(suite.skills) - covered)
    print(f"ok: {len(suite.cases)} cases in {len({c.path for c in suite.cases})} files, {len(suite.skills)} skills")
    if missing:
        print(f"note: skills without cases: {', '.join(missing)}")
    return 0


def cmd_list(cases: list[Case]) -> int:
    for case in cases:
        target = f" -> {case.expect}" if case.kind == "trigger" else f" ({len(case.checks)} checks)"
        print(f"{case.key:<55} {case.kind:<8} {case.data_class:<8}{target}")
    return 0


def cmd_run(root: Path, suite: EvalSuite, cases: list[Case], args: argparse.Namespace) -> int:
    models = load_models(root, include_local=True)
    profile = args.profile or models["active_profile"]
    strict = not args.dry_run
    target = resolve_target(root, models, profile, args.size, require_secret=strict)
    judge_target = target
    if args.judge_profile:
        judge_target = resolve_target(root, models, args.judge_profile, args.judge_size, require_secret=strict)
    ranks = data_class_ranks(root)
    print(f"model:  {_describe(target)}")
    if not args.no_judge:
        print(f"judge:  {_describe(judge_target)}")
    if args.dry_run:
        for item in (target, judge_target) if judge_target is not target else (target,):
            if item.missing_secret:
                print(f"warning: {item.missing_secret} is not set (environment or .env)")
        for case in cases:
            allowed = ranks[case.data_class] <= ranks[target.max_data_class]
            print(f"would run {case.key} ({case.kind})" + ("" if allowed else " -> skipped (data class)"))
        return 0

    def ask(system: str, prompt: str):
        return complete(target, system, prompt, max_tokens=args.max_tokens, timeout=args.timeout)

    def judge(system: str, prompt: str) -> str:
        return complete(judge_target, system, prompt, max_tokens=args.max_tokens, timeout=args.timeout).text

    results = []
    for case in cases:
        allowed = ranks[case.data_class] <= ranks[target.max_data_class]
        judge_allowed = ranks[case.data_class] <= ranks[judge_target.max_data_class]
        use_judge = None if args.no_judge or not judge_allowed else judge
        result = run_case(case, suite, ask, judge=use_judge, allowed=allowed)
        results.append(result)
        line = f"{result.status.upper():<7} {case.key}"
        print(line + (f"  - {result.detail}" if result.detail and result.status != PASS else ""))
    meta = {"profile": target.profile, "provider": target.provider, "model": target.model}
    path = write_results(root, results, meta, save_responses=args.save_responses)
    counts = summary(results)
    print(
        f"\n{counts[PASS]} passed, {counts[FAIL]} failed, {counts[ERROR]} errors, "
        f"{counts['skipped']} skipped -> {path.relative_to(root).as_posix()}"
    )
    return 1 if counts[FAIL] or counts[ERROR] else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentic-evals", description="Skill evals (routing and behaviour)")
    parser.add_argument("--root", type=Path, help="workspace root (default: search upwards for AGENTS.md)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="validate all case files offline (CI)")
    for name in ("list", "run"):
        cmd = sub.add_parser(name, help="list cases" if name == "list" else "run cases against a model")
        cmd.add_argument("--skill", action="append", default=[], help="only cases of this skill (repeatable)")
        cmd.add_argument("--pack", action="append", default=[], help="only cases of this pack (repeatable)")
        cmd.add_argument("--case", action="append", default=[], help="only this case id (repeatable)")
        cmd.add_argument("--kind", action="append", default=[], choices=["trigger", "response"])
        if name == "run":
            cmd.add_argument("--profile", help="models.yaml profile (default: active_profile)")
            cmd.add_argument("--size", choices=["large", "medium", "small"], help="model size (default: primary)")
            cmd.add_argument("--judge-profile", help="profile for judge checks (default: same as --profile)")
            cmd.add_argument("--judge-size", choices=["large", "medium", "small"])
            cmd.add_argument("--no-judge", action="store_true", help="skip judge checks")
            cmd.add_argument("--save-responses", action="store_true", help="store reply texts (never for personal)")
            cmd.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
            cmd.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="seconds per request")
            cmd.add_argument("--dry-run", action="store_true", help="show the selection, call no model")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        root = (args.root or find_root()).resolve()
        suite = load_suite(root)
        if args.command == "check":
            return cmd_check(suite)
        cases = select(suite, args.skill, args.pack, args.case, args.kind)
        if not cases:
            print("no cases selected", file=sys.stderr)
            return 2
        if args.command == "list":
            return cmd_list(cases)
        return cmd_run(root, suite, cases, args)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
