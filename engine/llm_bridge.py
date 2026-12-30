from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Callable, TypedDict
import urllib.parse

try:
    import requests
except ImportError:  # LLM support is optional.
    requests = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class LLMProviderSpec(TypedDict, total=False):
    url: str
    model: str
    api_key: str


class LLMBridge:
    DEFAULT_URL: str = "http://127.0.0.1:11434/v1/chat/completions"
    DEFAULT_MODEL: str = "gemma4:12b"
    DEFAULT_REASONING_EFFORT: str = "none"
    CONNECT_TIMEOUT: float = 2.0
    TIMEOUT: float = 30.0
    COOLDOWN_SECONDS: float = 30.0
    _cooldown_lock: threading.Lock = threading.Lock()
    _unreachable_until: dict[tuple[str, str], float] = {}
    _no_reasoning_param_keys: set[tuple[str, str]] = set()

    @classmethod
    def reset_cooldowns(cls) -> None:
        """Clear cached provider failure cooldowns."""
        with cls._cooldown_lock:
            cls._unreachable_until.clear()
            cls._no_reasoning_param_keys.clear()

    @staticmethod
    def get_api_url(configured_url: str | None = None) -> str:
        return configured_url or os.getenv("NARRATRIX_LLM_URL", LLMBridge.DEFAULT_URL)

    @staticmethod
    def _resolve_api_key(
        configured_key: str | None = None,
        env_var: str | None = None,
    ) -> str:
        if configured_key and configured_key.strip():
            return configured_key.strip()
        if env_var:
            env_val = os.getenv(env_var, "").strip()
            if env_val:
                return env_val
        return ""

    @classmethod
    def resolve_providers(
        cls,
        *,
        api_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        fallback_url: str | None = None,
        fallback_model: str | None = None,
        fallback_api_key: str | None = None,
        providers: list[dict[str, Any]] | None = None,
    ) -> list[LLMProviderSpec]:
        """Build ordered OpenAI-compatible provider chain (primary -> fallbacks)."""
        ordered: list[LLMProviderSpec] = []

        if providers:
            for entry in providers:
                if not isinstance(entry, dict):
                    continue
                url = str(entry.get("url") or "").strip()
                if not url:
                    continue
                spec: LLMProviderSpec = {
                    "url": url,
                    "model": str(entry.get("model") or cls.DEFAULT_MODEL).strip(),
                }
                key = cls._resolve_api_key(
                    entry.get("api_key"), entry.get("api_key_env")
                )
                if key:
                    spec["api_key"] = key
                ordered.append(spec)
        else:
            primary_url = str(cls.get_api_url(api_url) or "").strip()
            if primary_url:
                primary_spec: LLMProviderSpec = {
                    "url": primary_url,
                    "model": str(
                        model or os.getenv("NARRATRIX_LLM_MODEL", cls.DEFAULT_MODEL)
                    ).strip(),
                }
                primary_key = cls._resolve_api_key(api_key, "NARRATRIX_LLM_API_KEY")
                if primary_key:
                    primary_spec["api_key"] = primary_key
                ordered.append(primary_spec)

        fb_url = str(
            fallback_url or os.getenv("NARRATRIX_LLM_FALLBACK_URL", "")
        ).strip()
        if fb_url:
            fb_model = str(
                fallback_model
                or os.getenv("NARRATRIX_LLM_FALLBACK_MODEL", cls.DEFAULT_MODEL)
            ).strip()
            fb_spec: LLMProviderSpec = {"url": fb_url, "model": fb_model}
            fb_key = cls._resolve_api_key(
                fallback_api_key, "NARRATRIX_LLM_FALLBACK_KEY"
            ) or cls._resolve_api_key(None, "NARRATRIX_LLM_FALLBACK_API_KEY")
            if fb_key:
                fb_spec["api_key"] = fb_key
            ordered.append(fb_spec)

        deduped: list[LLMProviderSpec] = []
        seen: set[tuple[str, str, str]] = set()
        for spec in ordered:
            marker = (
                spec.get("url", ""),
                spec.get("model", ""),
                spec.get("api_key", ""),
            )
            if marker[0] and marker not in seen:
                seen.add(marker)
                deduped.append(spec)
        return deduped

    @classmethod
    def _resolve_timeout(cls, timeout: float | None) -> float:
        if timeout is not None:
            return max(1.0, float(timeout))
        env_raw = os.getenv("NARRATRIX_LLM_TIMEOUT", "").strip()
        if env_raw:
            try:
                return max(1.0, float(env_raw))
            except ValueError:
                pass
        return cls.TIMEOUT

    @classmethod
    def _post_completion(
        cls,
        provider: LLMProviderSpec,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        reasoning_effort: str | None = None,
        timeout: float | None = None,
    ) -> str | None:
        if requests is None:
            return None
        url = provider["url"]
        model_name = str(provider.get("model", cls.DEFAULT_MODEL))
        cooldown_key = (url, model_name)
        headers: dict[str, str] = {"Content-Type": "application/json"}
        api_key = provider.get("api_key")
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload: dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        resolved_effort = (
            os.getenv("NARRATRIX_LLM_REASONING_EFFORT", cls.DEFAULT_REASONING_EFFORT)
            if reasoning_effort is None
            else reasoning_effort
        ).strip()
        with cls._cooldown_lock:
            supports_reasoning_param = cooldown_key not in cls._no_reasoning_param_keys
        if resolved_effort and supports_reasoning_param:
            payload["reasoning_effort"] = resolved_effort
        resolved_timeout = cls._resolve_timeout(timeout)
        try:
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=(cls.CONNECT_TIMEOUT, resolved_timeout),
            )
            if (
                getattr(response, "status_code", 200) in (400, 422)
                and "reasoning_effort" in payload
            ):
                with cls._cooldown_lock:
                    cls._no_reasoning_param_keys.add(cooldown_key)
                retry_payload = dict(payload)
                retry_payload.pop("reasoning_effort", None)
                response = requests.post(
                    url,
                    headers=headers,
                    json=retry_payload,
                    timeout=(cls.CONNECT_TIMEOUT, resolved_timeout),
                )
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                return None
            choices = data.get("choices")
            if not isinstance(choices, list) or not choices:
                return None
            first_choice = choices[0]
            if not isinstance(first_choice, dict):
                return None
            message = first_choice.get("message")
            if not isinstance(message, dict):
                return None
            content = message.get("content")
            if not isinstance(content, str):
                return None
            cleaned = content.strip().strip('"')
            if not cleaned:
                return None
            with cls._cooldown_lock:
                cls._unreachable_until.pop(cooldown_key, None)
            return cleaned
        except requests.exceptions.ConnectionError:
            with cls._cooldown_lock:
                cls._unreachable_until[cooldown_key] = time.monotonic() + cls.COOLDOWN_SECONDS
        except requests.exceptions.Timeout:
            logger.warning("LLM Timeout (%s) - Server antwortet zu langsam.", url)
            with cls._cooldown_lock:
                cls._unreachable_until[cooldown_key] = time.monotonic() + cls.COOLDOWN_SECONDS
        except (ValueError, KeyError, TypeError, AttributeError, requests.RequestException) as exc:
            logger.warning("LLM Fehler (%s): %s", url, exc)
            with cls._cooldown_lock:
                cls._unreachable_until[cooldown_key] = time.monotonic() + cls.COOLDOWN_SECONDS
        return None

    @staticmethod
    def call(
        system_prompt: str,
        user_message: str,
        api_url: str | None = None,
        model: str | None = None,
        history: list[dict[str, str]] | None = None,
        *,
        api_key: str | None = None,
        fallback_url: str | None = None,
        fallback_model: str | None = None,
        fallback_api_key: str | None = None,
        providers: list[dict[str, Any]] | None = None,
        response_filter: Callable[[str], str | None] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        reasoning_effort: str | None = None,
        timeout: float | None = None,
    ) -> str | None:
        if requests is None:
            return None
        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        if history:
            for turn in history:
                role = turn.get("role")
                content = turn.get("content", "")
                if role in {"user", "assistant"} and content:
                    messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_message})

        chain = LLMBridge.resolve_providers(
            api_url=api_url,
            model=model,
            api_key=api_key,
            fallback_url=fallback_url,
            fallback_model=fallback_model,
            fallback_api_key=fallback_api_key,
            providers=providers,
        )
        if not chain:
            return None

        now = time.monotonic()
        with LLMBridge._cooldown_lock:
            active_chain = [
                spec
                for spec in chain
                if LLMBridge._unreachable_until.get(
                    (spec["url"], spec.get("model", LLMBridge.DEFAULT_MODEL)), 0.0
                )
                <= now
            ]
        if not active_chain:
            return None

        resolved_temp = 0.7 if temperature is None else float(temperature)
        resolved_max_tokens = 1024 if max_tokens is None else int(max_tokens)
        for spec in active_chain:
            raw = LLMBridge._post_completion(
                spec,
                messages,
                temperature=resolved_temp,
                max_tokens=resolved_max_tokens,
                reasoning_effort=reasoning_effort,
                timeout=timeout,
            )
            if not raw:
                continue
            if response_filter is not None:
                filtered = response_filter(raw)
                if not filtered:
                    continue
                return filtered
            return raw
        return None

    @staticmethod
    def _build_models_url(chat_url: str) -> str:
        if chat_url.endswith("/chat/completions"):
            return chat_url[: -len("/chat/completions")] + "/models"
        if "/chat/completions" in chat_url:
            return chat_url.replace("/chat/completions", "/models")
        return chat_url.rstrip("/") + "/models"

    @staticmethod
    def _build_ollama_tags_url(chat_url: str) -> str:
        parsed = urllib.parse.urlsplit(chat_url)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}/api/tags"
        return ""

    @staticmethod
    def _extract_model_names(payload: Any) -> list[str]:
        if not isinstance(payload, dict):
            return []
        raw_items: list[Any] = []
        if isinstance(payload.get("data"), list):
            raw_items = payload["data"]
        elif isinstance(payload.get("models"), list):
            raw_items = payload["models"]

        models: list[str] = []
        seen: set[str] = set()
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("id") or entry.get("name") or entry.get("model") or "").strip()
            if name and name not in seen:
                seen.add(name)
                models.append(name)
        return models

    @staticmethod
    def list_available_models(
        api_url: str | None = None,
        *,
        api_key: str | None = None,
        timeout: float = 2.0,
    ) -> tuple[bool, list[str]]:
        """Check whether an Ollama/OpenAI-compatible server is active and list models."""
        if requests is None:
            return False, []

        resolved_url = LLMBridge.get_api_url(api_url)
        headers: dict[str, str] = {}
        resolved_key = LLMBridge._resolve_api_key(api_key, "NARRATRIX_LLM_API_KEY")
        if resolved_key:
            headers["Authorization"] = f"Bearer {resolved_key}"

        models_url = LLMBridge._build_models_url(resolved_url)
        tags_url = LLMBridge._build_ollama_tags_url(resolved_url)
        candidate_urls = [models_url]
        if tags_url and tags_url not in candidate_urls:
            candidate_urls.append(tags_url)

        for target_url in candidate_urls:
            try:
                response = requests.get(target_url, headers=headers, timeout=timeout)
                if not response.ok:
                    continue
                try:
                    payload = response.json()
                except ValueError:
                    return True, []
                return True, LLMBridge._extract_model_names(payload)
            except requests.RequestException:
                continue
        return False, []
