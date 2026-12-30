"""Thin LLM provider abstraction with official `google-genai` Gemini adapter (§7)."""
from __future__ import annotations

import logging
import time
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from app.core.config import Settings

log = logging.getLogger("app.llm.client")

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Base exception for all LLM client failures."""


class LLMNotConfiguredError(LLMError):
    """Raised when the LLM API key or provider is not configured."""


class LLMTimeoutError(LLMError):
    """Raised when an LLM request exceeds `llm_timeout_seconds`."""


class LLMProviderError(LLMError):
    """Raised when the upstream LLM provider returns an error or unparseable output."""


class LLMClient(Protocol):
    @property
    def is_configured(self) -> bool: ...

    @property
    def provider_name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        temperature: float = 0.1,
    ) -> T: ...


def supports_thinking_budget(model: str) -> bool:
    """Return True for Gemini 2.5+ / 3+ / 4+ models that accept `thinkingConfig.thinkingBudget`."""
    m = model.strip().lower()
    if m.startswith(("gemini-1.", "gemini-1-", "gemini-2.0")):
        return False
    return m.startswith("gemini-")


class GeminiLLMClient:
    """Gemini Developer API adapter built on `google-genai` (never `google-generativeai`)."""

    def __init__(
        self,
        *,
        api_key: str | None,
        model: str = "gemini-4-hydrogen",
        timeout_seconds: float = 20.0,
        thinking_budget: int | None = 0,
        httpx_client: Any = None,
    ) -> None:
        if model.endswith("-latest"):
            raise ValueError(
                f"Disallowed floating alias {model!r}; pass an explicit Gemini model string"
            )
        self._api_key = (api_key or "").strip() or None
        self._model = model
        self._timeout_seconds = max(1.0, float(timeout_seconds))
        self._thinking_budget = thinking_budget
        self._httpx_client = httpx_client
        self._sdk_client = None

    @property
    def is_configured(self) -> bool:
        return self._api_key is not None

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def thinking_budget(self) -> int | None:
        return self._thinking_budget

    @property
    def httpx_client(self) -> Any:
        return self._httpx_client

    def _get_sdk_client(self):
        if not self._api_key:
            raise LLMNotConfiguredError("GEMINI_API_KEY is not configured")
        if self._sdk_client is None:
            from google import genai
            from google.genai import types

            timeout_ms = max(1000, int(self._timeout_seconds * 1000))
            http_kwargs: dict[str, Any] = {"timeout": timeout_ms}
            if self._httpx_client is not None:
                http_kwargs["httpx_client"] = self._httpx_client
            self._sdk_client = genai.Client(
                api_key=self._api_key,
                http_options=types.HttpOptions(**http_kwargs),
            )
        return self._sdk_client

    def _build_generate_config(
        self,
        *,
        system_prompt: str,
        schema: type[BaseModel],
        temperature: float,
        include_thinking: bool = True,
    ):
        from google.genai import types

        cfg_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": temperature,
            "response_mime_type": "application/json",
            "response_json_schema": schema.model_json_schema(),
        }
        if (
            include_thinking
            and self._thinking_budget is not None
            and supports_thinking_budget(self._model)
        ):
            cfg_kwargs["thinking_config"] = types.ThinkingConfig(
                thinking_budget=self._thinking_budget,
            )
        return types.GenerateContentConfig(**cfg_kwargs)

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        temperature: float = 0.1,
    ) -> T:
        if not self.is_configured:
            raise LLMNotConfiguredError("GEMINI_API_KEY is not configured")

        client = self._get_sdk_client()
        response = None
        last_exc: Exception | None = None
        use_thinking = True

        for attempt in range(2):
            try:
                config = self._build_generate_config(
                    system_prompt=system_prompt,
                    schema=schema,
                    temperature=temperature,
                    include_thinking=use_thinking,
                )
                response = client.models.generate_content(
                    model=self._model,
                    contents=user_prompt,
                    config=config,
                )
                last_exc = None
                break
            except TimeoutError as exc:
                raise LLMTimeoutError(f"Gemini request timed out after {self._timeout_seconds:g}s") from exc
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                emsg = str(exc).lower()
                if attempt == 0 and use_thinking and "thinking" in emsg and "400" in emsg:
                    log.warning("Model %s rejected thinking_config; retrying without thinking_config", self._model)
                    use_thinking = False
                    continue
                if attempt == 0 and ("503" in emsg or "unavailable" in emsg):
                    time.sleep(0.6)
                    continue
                ename = type(exc).__name__.lower()
                if "timeout" in ename or "timed out" in emsg or "deadline" in emsg:
                    raise LLMTimeoutError(f"Gemini request timed out: {type(exc).__name__}") from exc
                raise LLMProviderError(f"Gemini provider error ({type(exc).__name__}): {exc}") from exc
        if last_exc is not None:
            raise LLMProviderError(f"Gemini provider error ({type(last_exc).__name__}): {last_exc}") from last_exc

        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, schema):
            return parsed

        raw_text = getattr(response, "text", None)
        if not raw_text:
            raise LLMProviderError("Gemini returned an empty response")
        try:
            return schema.model_validate_json(raw_text)
        except Exception as exc:  # noqa: BLE001
            raise LLMProviderError(f"Gemini output failed {schema.__name__} validation: {exc}") from exc


def build_llm_client(settings: Settings, *, httpx_client: Any = None) -> LLMClient:
    provider = settings.llm_provider.lower()
    if provider != "gemini":
        raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider!r} (expected 'gemini')")
    return GeminiLLMClient(
        api_key=settings.gemini_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        thinking_budget=settings.llm_thinking_budget,
        httpx_client=httpx_client,
    )


def build_parse_llm_client(settings: Settings, *, httpx_client: Any = None) -> LLMClient:
    """Build `/api/v1/parse` client with `thinking_budget=0` and optional `LLM_PARSE_MODEL` override."""
    provider = settings.llm_provider.lower()
    if provider != "gemini":
        raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider!r} (expected 'gemini')")
    parse_model = settings.llm_parse_model or settings.llm_model
    return GeminiLLMClient(
        api_key=settings.gemini_api_key,
        model=parse_model,
        timeout_seconds=settings.llm_timeout_seconds,
        thinking_budget=0,
        httpx_client=httpx_client,
    )
