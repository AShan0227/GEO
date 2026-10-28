"""Provider adapter interfaces for replayable GEO sampling.

The production API adapters are intentionally thin skeletons: they expose
availability from environment keys and accept an injected client, but they do
not import provider SDKs or make network calls by default.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, runtime_checkable


VALID_SAMPLING_MODES = {"api", "ui", "search", "manual"}


class ProviderAdapterError(RuntimeError):
    """Base exception for provider adapter failures."""


class ProviderUnavailableError(ProviderAdapterError):
    """Raised when an adapter is not configured or has no answer fixture."""


class ProviderTransientError(ProviderAdapterError):
    """Raised for retryable temporary provider failures."""


class ProviderRateLimitError(ProviderTransientError):
    """Raised for retryable provider rate-limit responses."""


@dataclass(frozen=True)
class ProviderRequest:
    query_text: str
    provider_name: str
    sampling_mode: str
    region: str = "unknown"
    account_state: str = "unknown"
    model: str = "unknown"
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.sampling_mode not in VALID_SAMPLING_MODES:
            allowed = ", ".join(sorted(VALID_SAMPLING_MODES))
            raise ValueError(f"sampling_mode must be one of {allowed}")


@dataclass(frozen=True)
class ProviderResponse:
    text: str
    provider_name: str
    sampling_mode: str
    model_version: str = "unknown"
    native_citations: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.sampling_mode not in VALID_SAMPLING_MODES:
            allowed = ", ".join(sorted(VALID_SAMPLING_MODES))
            raise ValueError(f"sampling_mode must be one of {allowed}")


@runtime_checkable
class ProviderAdapter(Protocol):
    provider_name: str
    sampling_mode: str
    model_version: str

    def is_available(self) -> bool:
        """Return whether the adapter is configured for sampling."""

    def sample(self, request: ProviderRequest) -> ProviderResponse:
        """Return one provider answer for the request."""


class BaseProviderAdapter:
    provider_name = "unknown"
    sampling_mode = "api"
    model_version = "unknown"

    def _validate_request(self, request: ProviderRequest) -> None:
        if request.provider_name.lower() != self.provider_name.lower():
            raise ValueError(f"adapter {self.provider_name} cannot sample provider {request.provider_name}")
        if request.sampling_mode != self.sampling_mode:
            raise ValueError(
                f"adapter {self.provider_name} is configured for {self.sampling_mode} samples, "
                f"not {request.sampling_mode}"
            )

    def is_available(self) -> bool:
        return True


class ManualProviderAdapter(BaseProviderAdapter):
    """Manual answer adapter for UI copy/paste or analyst-entered samples."""

    sampling_mode = "manual"
    model_version = "manual"

    def __init__(
        self,
        provider_name: str,
        answers: dict[str, str] | None = None,
        *,
        default_answer: str | None = None,
    ) -> None:
        self.provider_name = provider_name
        self.answers = dict(answers or {})
        self.default_answer = default_answer

    def sample(self, request: ProviderRequest) -> ProviderResponse:
        self._validate_request(request)
        text = self.answers.get(request.query_text, self.default_answer)
        if text is None:
            raise ProviderUnavailableError(f"no manual answer supplied for query: {request.query_text}")
        return ProviderResponse(
            text=text,
            provider_name=self.provider_name,
            sampling_mode=self.sampling_mode,
            model_version=self.model_version,
            metadata={"adapter": "manual"},
        )


class OfflineProviderAdapter(BaseProviderAdapter):
    """Deterministic fixture adapter used for offline sampling and tests."""

    def __init__(
        self,
        provider_name: str,
        fixtures: dict[str, list[str] | str],
        *,
        sampling_mode: str = "api",
        model_version: str = "offline-fixture",
    ) -> None:
        if sampling_mode not in VALID_SAMPLING_MODES:
            allowed = ", ".join(sorted(VALID_SAMPLING_MODES))
            raise ValueError(f"sampling_mode must be one of {allowed}")
        self.provider_name = provider_name
        self.sampling_mode = sampling_mode
        self.model_version = model_version
        self._fixtures = {
            query: ([answer] if isinstance(answer, str) else list(answer))
            for query, answer in fixtures.items()
        }
        self._cursors = {query: 0 for query in self._fixtures}

    def sample(self, request: ProviderRequest) -> ProviderResponse:
        self._validate_request(request)
        answers = self._fixtures.get(request.query_text)
        if not answers:
            raise ProviderUnavailableError(f"no offline fixture supplied for query: {request.query_text}")
        cursor = self._cursors[request.query_text]
        if cursor >= len(answers):
            raise ProviderUnavailableError(f"offline fixtures exhausted for query: {request.query_text}")
        self._cursors[request.query_text] = cursor + 1
        return ProviderResponse(
            text=answers[cursor],
            provider_name=self.provider_name,
            sampling_mode=self.sampling_mode,
            model_version=self.model_version,
            metadata={"adapter": "offline", "fixture_index": cursor + 1},
        )


ClientCallable = Callable[[ProviderRequest], ProviderResponse | str | dict[str, Any]]


class EnvKeyAPIProviderAdapter(BaseProviderAdapter):
    """Optional API adapter skeleton with no SDK import or network behavior."""

    env_var = ""
    provider_name = "unknown"
    default_model = "unknown"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_client: ClientCallable | None = None,
        model_version: str | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv(self.env_var)
        self.api_client = api_client
        self.model_version = model_version or self.default_model
        self.sampling_mode = "api"

    def is_available(self) -> bool:
        return bool(self.api_client or self.api_key)

    def sample(self, request: ProviderRequest) -> ProviderResponse:
        self._validate_request(request)
        if not self.is_available():
            raise ProviderUnavailableError(f"{self.provider_name} API adapter is not configured; set {self.env_var}")
        if self.api_client is None:
            raise ProviderUnavailableError(
                f"{self.provider_name} API adapter has credentials but no client implementation configured"
            )
        return self._coerce_response(self.api_client(request), request)

    def _coerce_response(self, raw: ProviderResponse | str | dict[str, Any], request: ProviderRequest) -> ProviderResponse:
        if isinstance(raw, ProviderResponse):
            return raw
        if isinstance(raw, str):
            return ProviderResponse(
                text=raw,
                provider_name=self.provider_name,
                sampling_mode=self.sampling_mode,
                model_version=self.model_version,
                metadata={"adapter": "api_skeleton"},
            )
        return ProviderResponse(
            text=str(raw.get("text", "")),
            provider_name=str(raw.get("provider_name", self.provider_name)),
            sampling_mode=str(raw.get("sampling_mode", request.sampling_mode)),
            model_version=str(raw.get("model_version", self.model_version)),
            native_citations=list(raw.get("native_citations", [])),
            metadata=dict(raw.get("metadata", {"adapter": "api_skeleton"})),
        )


class OpenAIProviderAdapter(EnvKeyAPIProviderAdapter):
    provider_name = "openai"
    env_var = "OPENAI_API_KEY"
    default_model = "openai-api"


class PerplexityProviderAdapter(EnvKeyAPIProviderAdapter):
    provider_name = "perplexity"
    env_var = "PERPLEXITY_API_KEY"
    default_model = "perplexity-api"


class GeminiProviderAdapter(EnvKeyAPIProviderAdapter):
    provider_name = "gemini"
    env_var = "GEMINI_API_KEY"
    default_model = "gemini-api"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_client: ClientCallable | None = None,
        model_version: str | None = None,
    ) -> None:
        super().__init__(
            api_key=api_key if api_key is not None else os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"),
            api_client=api_client,
            model_version=model_version,
        )


class DeepSeekProviderAdapter(EnvKeyAPIProviderAdapter):
    provider_name = "deepseek"
    env_var = "DEEPSEEK_API_KEY"
    default_model = "deepseek-api"


API_ADAPTERS: dict[str, type[EnvKeyAPIProviderAdapter]] = {
    "openai": OpenAIProviderAdapter,
    "chatgpt": OpenAIProviderAdapter,
    "perplexity": PerplexityProviderAdapter,
    "gemini": GeminiProviderAdapter,
    "google": GeminiProviderAdapter,
    "deepseek": DeepSeekProviderAdapter,
}


def build_api_adapter(provider_name: str, **kwargs: Any) -> EnvKeyAPIProviderAdapter:
    adapter_cls = API_ADAPTERS.get(provider_name.lower())
    if adapter_cls is None:
        supported = ", ".join(sorted(API_ADAPTERS))
        raise ValueError(f"unsupported API provider {provider_name!r}; supported: {supported}")
    adapter = adapter_cls(**kwargs)
    adapter.provider_name = provider_name.lower()
    return adapter
