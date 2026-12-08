"""Commit message and identity rules (AGENTS.md, ADR-017)."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

TYPES = ("feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert")
SUBJECT = re.compile(rf"^({'|'.join(TYPES)})(\([a-z0-9][a-z0-9._/-]*\))?!?: \S.*$")
# Subjects git writes itself; accepted without the Conventional Commits check.
GIT_GENERATED = re.compile(r'^(Merge (branch|pull request|remote-tracking branch|tag) |Revert ")')
MAX_SUBJECT = 100

AI_NAMES = r"(claude|anthropic|chatgpt|openai|copilot|gemini|cursor|devin|codex)"
ATTRIBUTION = [
    (re.compile(rf"^co-authored-by:.*{AI_NAMES}", re.IGNORECASE | re.MULTILINE), "AI co-author trailer"),
    (re.compile(r"generated (with|by|using) .{0,40}" + AI_NAMES, re.IGNORECASE), "'Generated with/by' AI note"),
    (re.compile(r"claude\.ai/(code|chat|share)", re.IGNORECASE), "Claude session link"),
    (re.compile("\N{ROBOT FACE}"), "robot emoji attribution"),
]
AI_IDENTITY = re.compile(rf"noreply@anthropic\.com|^{AI_NAMES}$", re.IGNORECASE)
SCISSORS = "# ------------------------ >8 ------------------------"


@dataclass(frozen=True)
class Problem:
    commit: str
    message: str

    def __str__(self) -> str:
        return f"{self.commit}: {self.message}" if self.commit else self.message


def clean_message(raw: str) -> str:
    """Message as git stores it: no comment lines, nothing below the scissors line."""
    lines: list[str] = []
    for line in raw.replace("\r\n", "\n").split("\n"):
        if line == SCISSORS:
            break
        if line.startswith("#"):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def check_message(message: str, commit: str = "") -> list[Problem]:
    text = clean_message(message)
    if not text:
        return [Problem(commit, "empty commit message")]
    problems: list[Problem] = []
    subject = text.split("\n", 1)[0]
    if not GIT_GENERATED.match(subject):
        if not SUBJECT.match(subject):
            problems.append(
                Problem(commit, f"subject is not a Conventional Commit ({'|'.join(TYPES)}[(scope)][!]: text): {subject!r}")
            )
        if len(subject) > MAX_SUBJECT:
            problems.append(Problem(commit, f"subject longer than {MAX_SUBJECT} characters"))
    for pattern, label in ATTRIBUTION:
        if pattern.search(text):
            problems.append(Problem(commit, f"AI attribution not allowed: {label}"))
    return problems


def check_identity(commit: str, role: str, name: str, email: str) -> list[Problem]:
    if AI_IDENTITY.search(email) or AI_IDENTITY.search(name.strip()):
        return [Problem(commit, f"{role} is an AI identity: {name} <{email}>")]
    return []


def check_range(repo: Path, revision_range: str) -> list[Problem]:
    """Check every commit in a git revision range (e.g. `base..head` or a single sha)."""
    output = subprocess.run(
        ["git", "log", "--format=%H%x00%an%x00%ae%x00%cn%x00%ce%x00%B%x1e", revision_range],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    problems: list[Problem] = []
    for record in output.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        sha, author, author_email, committer, committer_email, body = record.split("\x00", 5)
        short = sha[:12]
        problems += check_identity(short, "author", author, author_email)
        problems += check_identity(short, "committer", committer, committer_email)
        problems += check_message(body, short)
    return problems
