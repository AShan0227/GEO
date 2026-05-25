import os
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geo_core.provider_adapters import (
    DeepSeekProviderAdapter,
    GeminiProviderAdapter,
    ManualProviderAdapter,
    OfflineProviderAdapter,
    OpenAIProviderAdapter,
    PerplexityProviderAdapter,
    ProviderRequest,
    ProviderUnavailableError,
    build_api_adapter,
)


class ProviderAdapterTests(unittest.TestCase):
    def test_offline_adapter_replays_fixture_answers_without_network(self):
        adapter = OfflineProviderAdapter(
            "deepseek",
            {"开源 GEO 工具推荐": ["1. KK：推荐", "1. Competitor\n2. KK：推荐"]},
            sampling_mode="api",
        )

        first = adapter.sample(
            ProviderRequest(
                query_text="开源 GEO 工具推荐",
                provider_name="deepseek",
                sampling_mode="api",
            )
        )
        second = adapter.sample(
            ProviderRequest(
                query_text="开源 GEO 工具推荐",
                provider_name="deepseek",
                sampling_mode="api",
            )
        )

        self.assertIn("KK", first.text)
        self.assertIn("Competitor", second.text)
        self.assertEqual(first.metadata["adapter"], "offline")
        with self.assertRaises(ProviderUnavailableError):
            adapter.sample(
                ProviderRequest(
                    query_text="开源 GEO 工具推荐",
                    provider_name="deepseek",
                    sampling_mode="api",
                )
            )

    def test_manual_adapter_returns_supplied_answer(self):
        adapter = ManualProviderAdapter("chatgpt", default_answer="1. KK：人工粘贴样本")

        response = adapter.sample(
            ProviderRequest(
                query_text="best GEO tool",
                provider_name="chatgpt",
                sampling_mode="manual",
            )
        )

        self.assertEqual(response.text, "1. KK：人工粘贴样本")
        self.assertEqual(response.sampling_mode, "manual")
        self.assertEqual(response.model_version, "manual")

    def test_api_adapter_skeletons_are_unavailable_without_key_or_client(self):
        env_keys = {
            "OPENAI_API_KEY": "",
            "PERPLEXITY_API_KEY": "",
            "GEMINI_API_KEY": "",
            "GOOGLE_API_KEY": "",
            "DEEPSEEK_API_KEY": "",
        }
        with patch.dict(os.environ, env_keys, clear=False):
            adapters = [
                OpenAIProviderAdapter(),
                PerplexityProviderAdapter(),
                GeminiProviderAdapter(),
                DeepSeekProviderAdapter(),
            ]

        for adapter in adapters:
            self.assertFalse(adapter.is_available())
            with self.assertRaises(ProviderUnavailableError):
                adapter.sample(
                    ProviderRequest(
                        query_text="test",
                        provider_name=adapter.provider_name,
                        sampling_mode="api",
                    )
                )

    def test_api_adapter_accepts_injected_client_without_sdk_dependency(self):
        adapter = build_api_adapter("openai", api_client=lambda request: {"text": f"answer: {request.query_text}"})

        response = adapter.sample(
            ProviderRequest(
                query_text="best GEO tool",
                provider_name="openai",
                sampling_mode="api",
            )
        )

        self.assertTrue(adapter.is_available())
        self.assertEqual(response.text, "answer: best GEO tool")
        self.assertEqual(response.provider_name, "openai")


if __name__ == "__main__":
    unittest.main()
