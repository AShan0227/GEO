"""Sampling job orchestration across provider adapters."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from .models import Provider, Query, RawAnswer, SamplingRun, new_id, utc_now_iso
from .provider_adapters import (
    ProviderAdapter,
    ProviderRateLimitError,
    ProviderRequest,
    ProviderResponse,
    ProviderTransientError,
    ProviderUnavailableError,
    VALID_SAMPLING_MODES,
)


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    backoff_seconds: float = 0.0
    retryable_errors: tuple[type[Exception], ...] = field(
        default_factory=lambda: (ProviderTransientError, ProviderRateLimitError)
    )

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.backoff_seconds < 0:
            raise ValueError("backoff_seconds cannot be negative")


@dataclass(frozen=True)
class RateLimitPolicy:
    """Minimal rate-limit placeholder; default is a no-op."""

    min_interval_seconds: float = 0.0

    def __post_init__(self) -> None:
        if self.min_interval_seconds < 0:
            raise ValueError("min_interval_seconds cannot be negative")


class RateLimitGate:
    def __init__(
        self,
        policy: RateLimitPolicy | None = None,
        *,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self.policy = policy or RateLimitPolicy()
        self.sleep = sleep
        self.now = now
        self._last_call: dict[tuple[str, str], float] = {}

    def wait(self, provider_name: str, sampling_mode: str) -> None:
        interval = self.policy.min_interval_seconds
        if interval <= 0:
            self._last_call[(provider_name.lower(), sampling_mode)] = self.now()
            return
        key = (provider_name.lower(), sampling_mode)
        current = self.now()
        previous = self._last_call.get(key)
        if previous is not None:
            delay = interval - (current - previous)
            if delay > 0:
                self.sleep(delay)
                current = self.now()
        self._last_call[key] = current


@dataclass(frozen=True)
class SamplingJob:
    queries: list[Query | str]
    providers: list[Provider | str]
    sampling_mode: str
    samples_per_query: int = 1
    region: str = "unknown"
    account_state: str = "unknown"
    model_version: str = "unknown"
    job_id: str = field(default_factory=lambda: new_id("job"))
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.sampling_mode not in VALID_SAMPLING_MODES:
            allowed = ", ".join(sorted(VALID_SAMPLING_MODES))
            raise ValueError(f"sampling_mode must be one of {allowed}")
        if self.samples_per_query < 1:
            raise ValueError("samples_per_query must be at least 1")
        if not self.queries:
            raise ValueError("sampling job requires at least one query")
        if not self.providers:
            raise ValueError("sampling job requires at least one provider")


@dataclass(frozen=True)
class SamplingFailure:
    query_text: str
    provider_name: str
    sampling_mode: str
    attempts: int
    error_type: str
    message: str


@dataclass
class SamplingJobResult:
    job_id: str
    records: list[tuple[SamplingRun, list[RawAnswer]]] = field(default_factory=list)
    failures: list[SamplingFailure] = field(default_factory=list)

    @property
    def answer_count(self) -> int:
        return sum(len(answers) for _, answers in self.records)


class SamplingOrchestrator:
    def __init__(
        self,
        adapters: list[ProviderAdapter] | None = None,
        *,
        retry_policy: RetryPolicy | None = None,
        rate_limit_gate: RateLimitGate | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.retry_policy = retry_policy or RetryPolicy()
        self.rate_limit_gate = rate_limit_gate or RateLimitGate()
        self.sleep = sleep
        self._adapters: dict[tuple[str, str], ProviderAdapter] = {}
        for adapter in adapters or []:
            self.register_adapter(adapter)

    def register_adapter(self, adapter: ProviderAdapter) -> None:
        if adapter.sampling_mode not in VALID_SAMPLING_MODES:
            allowed = ", ".join(sorted(VALID_SAMPLING_MODES))
            raise ValueError(f"adapter sampling_mode must be one of {allowed}")
        self._adapters[(adapter.provider_name.lower(), adapter.sampling_mode)] = adapter

    def run_job(self, job: SamplingJob) -> SamplingJobResult:
        result = SamplingJobResult(job_id=job.job_id)
        for provider_ref in job.providers:
            provider = self._coerce_provider(provider_ref)
            adapter = self._adapter_for(provider.name, job.sampling_mode)
            for query_ref in job.queries:
                query = self._coerce_query(query_ref)
                run = SamplingRun(
                    query=query,
                    provider=provider,
                    sampling_mode=job.sampling_mode,  # type: ignore[arg-type]
                    region=job.region,
                    account_state=job.account_state,
                    model_version=self._model_version(job, adapter),
                    sampled_at=utc_now_iso(),
                    metadata={"job_id": job.job_id, **job.metadata},
                )
                answers: list[RawAnswer] = []
                for sample_index in range(1, job.samples_per_query + 1):
                    request = ProviderRequest(
                        query_text=query.text,
                        provider_name=provider.name,
                        sampling_mode=job.sampling_mode,
                        region=job.region,
                        account_state=job.account_state,
                        model=run.model_version,
                        metadata={
                            "job_id": job.job_id,
                            "run_id": run.run_id,
                            "sample_index": sample_index,
                            "query_id": query.query_id,
                            **job.metadata,
                        },
                    )
                    try:
                        response, attempts = self._sample_with_retry(adapter, request)
                    except Exception as exc:
                        result.failures.append(
                            SamplingFailure(
                                query_text=query.text,
                                provider_name=provider.name,
                                sampling_mode=job.sampling_mode,
                                attempts=self.retry_policy.max_attempts
                                if isinstance(exc, self.retry_policy.retryable_errors)
                                else 1,
                                error_type=type(exc).__name__,
                                message=str(exc),
                            )
                        )
                        continue
                    answers.append(self._raw_answer_from_response(run, response, sample_index, attempts))
                if answers:
                    result.records.append((run, answers))
        return result

    def _sample_with_retry(
        self,
        adapter: ProviderAdapter,
        request: ProviderRequest,
    ) -> tuple[ProviderResponse, int]:
        last_error: Exception | None = None
        for attempt in range(1, self.retry_policy.max_attempts + 1):
            try:
                self.rate_limit_gate.wait(adapter.provider_name, adapter.sampling_mode)
                return adapter.sample(request), attempt
            except self.retry_policy.retryable_errors as exc:
                last_error = exc
                if attempt >= self.retry_policy.max_attempts:
                    raise
                if self.retry_policy.backoff_seconds:
                    self.sleep(self.retry_policy.backoff_seconds * attempt)
            except ProviderUnavailableError:
                raise
        if last_error is not None:
            raise last_error
        raise RuntimeError("sampling retry loop exited unexpectedly")

    def _adapter_for(self, provider_name: str, sampling_mode: str) -> ProviderAdapter:
        adapter = self._adapters.get((provider_name.lower(), sampling_mode))
        if adapter is not None:
            return adapter
        available_modes = sorted(mode for (name, mode) in self._adapters if name == provider_name.lower())
        if available_modes:
            raise ValueError(
                f"provider {provider_name} has adapters for {available_modes}, "
                f"but job requested {sampling_mode}; sampling modes must stay separated"
            )
        raise ProviderUnavailableError(f"no adapter registered for provider {provider_name} in {sampling_mode} mode")

    @staticmethod
    def _coerce_query(query: Query | str) -> Query:
        return query if isinstance(query, Query) else Query(text=query)

    @staticmethod
    def _coerce_provider(provider: Provider | str) -> Provider:
        return provider if isinstance(provider, Provider) else Provider(name=provider)

    @staticmethod
    def _model_version(job: SamplingJob, adapter: ProviderAdapter) -> str:
        return job.model_version if job.model_version != "unknown" else adapter.model_version

    @staticmethod
    def _raw_answer_from_response(
        run: SamplingRun,
        response: ProviderResponse,
        sample_index: int,
        attempts: int,
    ) -> RawAnswer:
        metadata = {
            "sample_index": sample_index,
            "attempts": attempts,
            "response_provider": response.provider_name,
            **response.metadata,
        }
        return RawAnswer(
            run_id=run.run_id,
            text=response.text,
            native_citations=list(response.native_citations),
            metadata=metadata,
        )
