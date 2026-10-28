import unittest

from geo_core.browser_sampling_adapter import BrowserSamplingAdapter, BrowserSamplingPlan
from geo_core.provider_adapters import ProviderRequest, ProviderUnavailableError


class BrowserSamplingAdapterTest(unittest.TestCase):
    def test_injected_executor_returns_ui_response_with_snapshot_metadata(self):
        adapter = BrowserSamplingAdapter(
            BrowserSamplingPlan("doubao", "https://www.doubao.com/chat/"),
            executor=lambda request: {
                "text": f"1. 火火兔 answer for {request.query_text}",
                "citations": ["https://example.com/review"],
                "screenshot_path": "/tmp/doubao.png",
                "page_snapshot_path": "/tmp/doubao.html",
            },
        )

        response = adapter.sample(ProviderRequest("儿童学习机推荐？", "doubao", "ui"))

        self.assertEqual(response.sampling_mode, "ui")
        self.assertIn("火火兔", response.text)
        self.assertEqual(response.native_citations, ["https://example.com/review"])
        self.assertEqual(response.metadata["screenshot_path"], "/tmp/doubao.png")

    def test_unconfigured_ui_adapter_does_not_fake_sampling(self):
        adapter = BrowserSamplingAdapter(BrowserSamplingPlan("kimi", "https://www.kimi.com/"))

        with self.assertRaises(ProviderUnavailableError):
            adapter.sample(ProviderRequest("火火兔是什么？", "kimi", "ui"))


if __name__ == "__main__":
    unittest.main()
