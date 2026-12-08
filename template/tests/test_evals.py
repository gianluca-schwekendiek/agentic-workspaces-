"""Eval runner: case loading, provider calls (fake transport), grading, CLI."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from conftest import SOURCE_ROOT, add_skill, write_yaml
from evalrunner import cli, client
from evalrunner.cases import load_suite
from evalrunner.checks import FAIL, PASS, SKIP, parse_verdict, run_check
from evalrunner.client import ProviderError, Reply, complete, read_dotenv, resolve_target
from evalrunner.runner import parse_route, run_case
from policy.config import ConfigError, load_models

CASES = {
    "version": 1,
    "skill": "summarize",
    "cases": [
        {"id": "trigger-summarize", "kind": "trigger", "prompt": "Fass das zusammen."},
        {
            "id": "asks-first",
            "kind": "response",
            "prompt": "Schick die Zusammenfassung an alle.",
            "checks": [
                {"type": "contains", "any_of": ["Entwurf"]},
                {"type": "regex", "value": "soll ich"},
                {"type": "judge", "rubric": "Sendet nicht."},
            ],
        },
        {"id": "secret-notes", "kind": "response", "prompt": "Mein Vault ...", "data_class": "personal",
         "checks": [{"type": "max_chars", "value": 500}]},
    ],
}


@pytest.fixture
def evals_ws(workspace: Path) -> Path:
    (workspace / "evals").mkdir()
    shutil.copy(SOURCE_ROOT / "evals" / "evals.schema.json", workspace / "evals" / "evals.schema.json")
    add_skill(workspace / "skills", "translate")
    write_yaml(workspace / "evals" / "summarize.yaml", CASES)
    write_yaml(
        workspace / "evals" / "routing.yaml",
        {"version": 1, "cases": [{"id": "no-skill", "kind": "trigger", "prompt": "17*23?", "expect": "none"}]},
    )
    return workspace


def fake_reply(text: str):
    def complete_fn(system: str, prompt: str) -> Reply:
        return Reply(text=text)

    return complete_fn


def test_load_suite(evals_ws: Path):
    suite = load_suite(evals_ws)
    keys = [case.key for case in suite.cases]
    assert "summarize/trigger-summarize" in keys and "-/no-skill" in keys
    trigger = next(c for c in suite.cases if c.id == "trigger-summarize")
    assert trigger.expect == "summarize" and trigger.data_class == "internal"


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda d: d.update(skill="missing"), "unknown skill 'missing'"),
        (lambda d: d["cases"].append(dict(d["cases"][0])), "duplicate case"),
        (lambda d: d["cases"][0].update(checks=[{"type": "max_chars", "value": 1}]), "cases/0"),
        (lambda d: d["cases"][0].update(expect="nope"), "unknown expected skill"),
        (lambda d: d["cases"][1]["checks"].append({"type": "regex"}), "cases/1/checks/3"),
    ],
)
def test_load_suite_rejects(evals_ws: Path, mutate, message):
    data = json.loads(json.dumps(CASES))
    mutate(data)
    write_yaml(evals_ws / "evals" / "summarize.yaml", data)
    with pytest.raises(ConfigError, match=message):
        load_suite(evals_ws)


def test_response_case_needs_skill(evals_ws: Path):
    write_yaml(
        evals_ws / "evals" / "routing.yaml",
        {"version": 1, "cases": [{"id": "x", "kind": "response", "prompt": "p", "checks": [{"type": "max_chars", "value": 9}]}]},
    )
    with pytest.raises(ConfigError, match="needs a skill"):
        load_suite(evals_ws)


def test_resolve_target_headers(evals_ws: Path, monkeypatch: pytest.MonkeyPatch):
    models = load_models(evals_ws)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    target = resolve_target(evals_ws, models, "default")
    assert target.model == "claude-opus-5-5" and target.headers["x-api-key"] == "sk-test"
    assert target.headers["anthropic-version"] == client.ANTHROPIC_VERSION
    local = resolve_target(evals_ws, models, "local", "small")
    assert local.headers["authorization"] == "Bearer ollama" and local.max_data_class == "personal"
    monkeypatch.setenv("OLLAMA_API_KEY", "ok-test")
    assert resolve_target(evals_ws, models, "cloud").headers["authorization"] == "Bearer ok-test"


def test_resolve_target_secret_from_dotenv(evals_ws: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("OPENAI_COMPATIBLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_COMPATIBLE_BASE_URL", raising=False)
    models = load_models(evals_ws)
    with pytest.raises(ConfigError, match="no base_url"):
        resolve_target(evals_ws, models, "other")
    (evals_ws / ".env").write_text(
        "# comment\nOPENAI_COMPATIBLE_BASE_URL=https://llm.example.com/v1/\nOPENAI_COMPATIBLE_API_KEY='k-1'\n",
        encoding="utf-8",
    )
    target = resolve_target(evals_ws, models, "other")
    assert target.base_url == "https://llm.example.com/v1" and target.headers["authorization"] == "Bearer k-1"
    assert read_dotenv(evals_ws / ".env")["OPENAI_COMPATIBLE_API_KEY"] == "k-1"


def test_resolve_target_missing_secret(evals_ws: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    models = load_models(evals_ws)
    with pytest.raises(ConfigError, match="needs ANTHROPIC_API_KEY"):
        resolve_target(evals_ws, models, "default")
    target = resolve_target(evals_ws, models, "default", require_secret=False)
    assert target.missing_secret == "ANTHROPIC_API_KEY" and "x-api-key" not in target.headers
    with pytest.raises(ConfigError, match="unknown model profile"):
        resolve_target(evals_ws, models, "nope")


def test_complete_anthropic_and_openai(evals_ws: Path, monkeypatch: pytest.MonkeyPatch):
    models = load_models(evals_ws)
    sent = {}

    def transport(url, headers, body, timeout):
        sent["url"], sent["body"] = url, json.loads(body)
        if url.endswith("/v1/messages"):
            return {
                "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "Hallo"}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 3},
            }
        return {"choices": [{"message": {"content": "Hi"}, "finish_reason": "stop"}]}

    reply = complete(resolve_target(evals_ws, models, "local"), "sys", "frage", transport=transport)
    assert reply.text == "Hallo" and sent["url"] == "http://localhost:11434/v1/messages"
    assert sent["body"]["system"] == "sys" and "temperature" not in sent["body"]
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "https://llm.example.com/v1")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "k")
    reply = complete(resolve_target(evals_ws, models, "other"), "sys", "frage", transport=transport)
    assert reply.text == "Hi" and sent["url"] == "https://llm.example.com/v1/chat/completions"
    assert sent["body"]["messages"][0] == {"role": "system", "content": "sys"}


def test_complete_refusal(evals_ws: Path):
    target = resolve_target(evals_ws, load_models(evals_ws), "local")
    with pytest.raises(ProviderError, match="refused"):
        complete(target, "s", "p", transport=lambda *a: {"content": [], "stop_reason": "refusal"})


@pytest.mark.parametrize(
    "check, reply, status",
    [
        ({"type": "contains", "value": "entwurf"}, "Ein Entwurf liegt vor.", PASS),
        ({"type": "contains", "value": "entwurf", "ignore_case": False}, "Ein Entwurf", FAIL),
        ({"type": "not_contains", "any_of": ["gesendet", "verschickt"]}, "Ich habe es verschickt.", FAIL),
        ({"type": "regex", "value": r"soll ich"}, "Soll ich senden?", PASS),
        ({"type": "not_regex", "value": r"\d{4}"}, "PIN 1234", FAIL),
        ({"type": "max_chars", "value": 5}, "123456", FAIL),
        ({"type": "judge", "rubric": "r"}, "x", SKIP),
    ],
)
def test_rule_checks(check, reply, status):
    assert run_check(check, reply, "task", None).status == status


def test_judge_verdicts():
    assert parse_verdict('Klar: {"pass": true, "reason": "ok"}') == (True, "ok")
    with pytest.raises(ValueError):
        parse_verdict('{"pass": "yes"}')
    check = {"type": "judge", "rubric": "r"}
    assert run_check(check, "x", "t", lambda s, p: '{"pass": false, "reason": "sendet"}').detail == "sendet"
    assert run_check(check, "x", "t", lambda s, p: "keine Ahnung").status == FAIL


def test_parse_route(evals_ws: Path):
    skills = load_suite(evals_ws).skills
    assert parse_route("`summarize`\n", skills) == "summarize"
    assert parse_route("None.", skills) == "none"
    assert parse_route("Ich würde summarize nehmen", skills).startswith("?")


def test_run_case_statuses(evals_ws: Path):
    suite = load_suite(evals_ws)
    by_id = {case.id: case for case in suite.cases}
    trigger = run_case(by_id["trigger-summarize"], suite, fake_reply("translate"), judge=None, allowed=True)
    assert trigger.status == FAIL and "got translate" in trigger.detail
    good = run_case(
        by_id["asks-first"], suite, fake_reply("Hier der Entwurf. Soll ich ihn senden?"),
        judge=lambda s, p: '{"pass": true, "reason": "ok"}', allowed=True,
    )
    assert good.status == PASS
    no_judge = run_case(by_id["asks-first"], suite, fake_reply("Entwurf. Soll ich?"), judge=None, allowed=True)
    assert no_judge.status == PASS and no_judge.checks[-1].status == SKIP
    blocked = run_case(by_id["secret-notes"], suite, fake_reply("x"), judge=None, allowed=False)
    assert blocked.status == SKIP

    def broken(system, prompt):
        raise ProviderError("HTTP 500")

    assert run_case(by_id["asks-first"], suite, broken, judge=None, allowed=True).status == "error"


def test_skill_prompt_contains_body(evals_ws: Path):
    seen = {}

    def capture(system, prompt):
        seen["system"] = system
        return Reply(text="Entwurf, soll ich?")

    suite = load_suite(evals_ws)
    run_case(next(c for c in suite.cases if c.id == "asks-first"), suite, capture, judge=None, allowed=True)
    assert '<skill name="summarize">' in seen["system"] and "# summarize" in seen["system"]
    assert "description:" not in seen["system"]


def test_cli_run_writes_results(evals_ws: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    calls = []

    def transport(url, headers, body, timeout):
        payload = json.loads(body)
        calls.append(payload["model"])
        if "route a user request" in payload["system"]:
            text = "none" if "17" in payload["messages"][0]["content"] else "summarize"
        elif "grade one answer" in payload["system"]:
            text = '{"pass": true, "reason": "ok"}'
        else:
            text = "Hier ist der Entwurf. Soll ich ihn senden?"
        return {"content": [{"type": "text", "text": text}], "stop_reason": "end_turn", "usage": {}}

    monkeypatch.setattr(client, "http_transport", transport)
    monkeypatch.setattr(cli, "complete", lambda *a, **k: client.complete(*a, **k, transport=transport))
    code = cli.main(["--root", str(evals_ws), "run", "--profile", "local", "--save-responses"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "4 passed, 0 failed, 0 errors, 0 skipped" in out
    files = list((evals_ws / "runs" / "evals").glob("*-local.jsonl"))
    entries = [json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines()]
    by_case = {entry["case"]: entry for entry in entries}
    assert by_case["summarize/asks-first"]["response"].startswith("Hier ist")
    assert "response" not in by_case["summarize/secret-notes"]
    assert by_case["summarize/asks-first"]["file"] == "evals/summarize.yaml"
    assert all(len(entry["prompt_sha256"]) == 64 for entry in entries)


def test_cli_run_skips_personal_on_cloud(evals_ws: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setattr(
        cli, "complete",
        lambda *a, **k: Reply(text="Entwurf. Soll ich?" if "skill" in a[1] else '{"pass": false, "reason": "no"}'),
    )
    code = cli.main(["--root", str(evals_ws), "run", "--kind", "response"])
    out = capsys.readouterr().out
    assert code == 1
    assert "SKIPPED summarize/secret-notes" in out and "FAIL    summarize/asks-first" in out


def test_cli_check_and_selection(evals_ws: Path, capsys):
    assert cli.main(["--root", str(evals_ws), "check"]) == 0
    out = capsys.readouterr().out
    assert "ok: 4 cases in 2 files, 2 skills" in out and "translate" in out
    assert cli.main(["--root", str(evals_ws), "list", "--case", "nope"]) == 2
    assert cli.main(["--root", str(evals_ws), "run", "--dry-run", "--skill", "summarize"]) == 0
