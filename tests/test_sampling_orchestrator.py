import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geo_core.provider_adapters import (
    OfflineProviderAdapter,
    ProviderRequest,
    ProviderResponse,
    ProviderTransientError,
)
from geo_core.sampling_orchestrator import (
    RateLimitGate,
    RateLimitPolicy,
    RetryPolicy,
    SamplingJob,
    SamplingOrchestrator,
)


class FlakyAdapter:
    provider_name = "openai"
    sampling_mode = "api"
    model_version = "flaky-fixture"

    def __init__(self) -> None:
        self.calls = 0

    def is_available(self) -> bool:
        return True

    def sample(self, request: ProviderRequest) -> ProviderResponse:
        self.calls += 1
        if self.calls == 1:
            raise ProviderTransientError("temporary 503")
        return ProviderResponse(
            text="1. KK：推荐",
            provider_name=self.provider_name,
            sampling_mode=self.sampling_mode,
            model_version=self.model_version,
        )


class SamplingOrchestratorTests(unittest.TestCase):
    def test_job_runs_multiple_offline_samples_into_sampling_records(self):
        orchestrator = SamplingOrchestrator(
            adapters=[
                OfflineProviderAdapter(
                    "deepseek",
                    {"开源 GEO 工具推荐": ["1. Profound\n2. KK：推荐", "1. KK：推荐"]},
                    sampling_mode="api",
                    model_version="offline-v1",
                )
            ]
        )
        job = SamplingJob(
            queries=["开源 GEO 工具推荐"],
            providers=["deepseek"],
            sampling_mode="api",
            samples_per_query=2,
            region="CN",
            account_state="anonymous",
        )

        result = orchestrator.run_job(job)

        self.assertEqual(result.answer_count, 2)
        self.assertEqual(result.failures, [])
        run, answers = result.records[0]
        self.assertEqual(run.sampling_mode, "api")
        self.assertEqual(run.region, "CN")
        self.assertEqual(run.model_version, "offline-v1")
        self.assertEqual([answer.metadata["sample_index"] for answer in answers], [1, 2])
        self.assertTrue(all(answer.run_id == run.run_id for answer in answers))

    def test_retry_policy_retries_transient_provider_errors(self):
        adapter = FlakyAdapter()
        orchestrator = SamplingOrchestrator(
            adapters=[adapter],
            retry_policy=RetryPolicy(max_attempts=2, backoff_seconds=0),
        )
        job = SamplingJob(
            queries=["best GEO tool"],
            providers=["openai"],
            sampling_mode="api",
        )

        result = orchestrator.run_job(job)

        self.assertEqual(adapter.calls, 2)
        self.assertEqual(result.answer_count, 1)
        self.assertEqual(result.records[0][1][0].metadata["attempts"], 2)

    def test_sampling_mode_mismatch_is_rejected(self):
        orchestrator = SamplingOrchestrator(
            adapters=[
                OfflineProviderAdapter(
                    "chatgpt",
                    {"best GEO tool": "1. KK：推荐"},
                    sampling_mode="manual",
                )
            ]
        )
        job = SamplingJob(
            queries=["best GEO tool"],
            providers=["chatgpt"],
            sampling_mode="api",
        )

        with self.assertRaises(ValueError):
            orchestrator.run_job(job)

    def test_rate_limit_gate_placeholder_can_be_injected(self):
        sleeps: list[float] = []
        clock = [100.0, 100.0, 100.0]

        def now() -> float:
            return clock.pop(0) if clock else 100.0

        gate = RateLimitGate(
            RateLimitPolicy(min_interval_seconds=2.5),
            sleep=sleeps.append,
            now=now,
        )

        gate.wait("deepseek", "api")
        gate.wait("deepseek", "api")

        self.assertEqual(sleeps, [2.5])


if __name__ == "__main__":
    unittest.main()
