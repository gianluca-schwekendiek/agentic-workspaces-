"""Minimal chat client for models.yaml providers (stdlib HTTP, ADR-020).

api: anthropic -> POST {base_url}/v1/messages (Anthropic, Ollama local/cloud)
api: openai    -> POST {base_url}/chat/completions (OpenAI-compatible servers)
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from policy.config import ConfigError

ANTHROPIC_VERSION = "2026-10-21"
DEFAULT_MAX_TOKENS = 16000
DEFAULT_TIMEOUT = 600.0


class ProviderError(Exception):
    """The provider could not be reached or rejected the request."""


@dataclass(frozen=True)
class Reply:
    text: str
    stop_reason: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    seconds: float = 0.0


@dataclass(frozen=True)
class Target:
    """One model of one profile, resolved from models.yaml (+ models.local.yaml)."""

    profile: str
    provider: str
    api: str
    base_url: str
    model: str
    max_data_class: str
    headers: dict[str, str]
    missing_secret: str | None = None


Transport = Callable[[str, dict[str, str], bytes, float], dict[str, Any]]


def read_dotenv(path: Path) -> dict[str, str]:
    """KEY=VALUE lines of a .env file; comments and blank lines are ignored."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def lookup_env(root: Path, name: str) -> str | None:
    """Process environment first, then the workspace .env (like start-claude.ps1)."""
    value = os.environ.get(name)
    if value:
        return value
    return read_dotenv(root / ".env").get(name) or None


def resolve_target(
    root: Path, models: dict[str, Any], profile: str, size: str | None = None, *, require_secret: bool = True
) -> Target:
    profiles = models.get("profiles") or {}
    if profile not in profiles:
        raise ConfigError(f"unknown model profile '{profile}' (known: {', '.join(sorted(profiles))})")
    spec = profiles[profile]
    provider_name = spec["provider"]
    provider = (models.get("providers") or {})[provider_name]
    chosen = size or spec.get("primary")
    model = (spec.get("models") or {}).get(chosen)
    if not model:
        raise ConfigError(f"profile '{profile}' has no model for size '{chosen}'")
    api = provider.get("api")
    base_url = provider.get("base_url")
    if not base_url and provider.get("base_url_env"):
        base_url = lookup_env(root, provider["base_url_env"])
    if not base_url:
        raise ConfigError(f"provider '{provider_name}' has no base_url (set {provider.get('base_url_env', 'base_url')})")
    secret = None
    missing = None
    if provider.get("auth_token"):
        secret = str(provider["auth_token"])
    elif provider.get("api_key_env"):
        secret = lookup_env(root, provider["api_key_env"])
        if not secret:
            missing = provider["api_key_env"]
            if require_secret:
                raise ConfigError(f"provider '{provider_name}' needs {missing} (environment or .env)")
    headers = {"content-type": "application/json"}
    if api == "anthropic":
        headers["anthropic-version"] = ANTHROPIC_VERSION
        if secret and provider_name == "anthropic" and not provider.get("auth_token"):
            headers["x-api-key"] = secret
        elif secret:
            headers["authorization"] = f"Bearer {secret}"
    elif api == "openai":
        if secret:
            headers["authorization"] = f"Bearer {secret}"
    else:
        raise ConfigError(f"provider '{provider_name}': unsupported api '{api}'")
    return Target(
        profile=profile,
        provider=provider_name,
        api=api,
        base_url=base_url.rstrip("/"),
        model=str(model),
        max_data_class=provider.get("max_data_class", "public"),
        headers=headers,
        missing_secret=missing,
    )


def http_transport(url: str, headers: dict[str, str], body: bytes, timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - URL from models.yaml
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise ProviderError(f"HTTP {exc.code} from {url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise ProviderError(f"cannot reach {url}: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise ProviderError(f"invalid JSON from {url}") from exc


def complete(
    target: Target,
    system: str,
    prompt: str,
    *,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    timeout: float = DEFAULT_TIMEOUT,
    transport: Transport = http_transport,
) -> Reply:
    """Send one system + user message and return the text reply."""
    started = time.monotonic()
    if target.api == "anthropic":
        url = f"{target.base_url}/v1/messages"
        payload = {
            "model": target.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        data = transport(url, target.headers, json.dumps(payload).encode("utf-8"), timeout)
        if data.get("type") == "error":
            raise ProviderError(f"{url}: {data.get('error')}")
        text = "".join(
            block.get("text", "") for block in data.get("content") or [] if block.get("type") == "text"
        )
        stop_reason = data.get("stop_reason")
        usage = data.get("usage") or {}
    else:
        url = f"{target.base_url}/chat/completions"
        payload = {
            "model": target.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        }
        data = transport(url, target.headers, json.dumps(payload).encode("utf-8"), timeout)
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError(f"{url}: no choices in response")
        text = (choices[0].get("message") or {}).get("content") or ""
        stop_reason = choices[0].get("finish_reason")
        usage = data.get("usage") or {}
    if stop_reason == "refusal":
        raise ProviderError("model refused the request (stop_reason=refusal)")
    return Reply(text=text, stop_reason=stop_reason, usage=usage, seconds=time.monotonic() - started)
