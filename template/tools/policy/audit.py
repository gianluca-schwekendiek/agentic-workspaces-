"""Append-only JSONL audit log of policy decisions."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .engine import Decision, Request

AUDIT_DIR = Path("runs/audit")


def args_hash(args: dict[str, Any]) -> str:
    canonical = json.dumps(args, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def record(root: Path, request: Request, decision: Decision, *, now: datetime | None = None) -> Path:
    """Write one line per decision; arguments are stored only as a hash."""
    moment = now or datetime.now(UTC)
    entry = {
        "timestamp": moment.isoformat(timespec="milliseconds"),
        "harness": request.harness,
        "agent": request.agent,
        "server": request.server,
        "tool": request.tool,
        "args_sha256": args_hash(request.args),
        "tier": decision.tier,
        "decision": decision.decision,
        "rule": decision.rule,
    }
    directory = root / AUDIT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{moment:%Y-%m-%d}.jsonl"
    line = json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n"
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(line)
    return path
