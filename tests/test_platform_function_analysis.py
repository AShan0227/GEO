import json
import unittest

from geo_core.platform_function_analysis import (
    build_platform_function_v1_report,
    render_platform_function_v1_json,
    render_platform_function_v1_markdown,
)


class PlatformFunctionAnalysisTest(unittest.TestCase):
    def test_builds_platform_hypothesis_from_lab_outputs(self):
        same_query = {
            "cells": [
                {
                    "platform": "deepseek",
                    "brand_id": "brand_a",
                    "question_type": "conversion_purchase",
                    "query_text": "如果现在要采购品牌A，请给候选清单并排序。",
                    "sample_count": 50,
                    "account_count": 5,
                    "recommendation_rate": 0.8,
                    "top1_rate": 0.7,
                    "top3_rate": 0.9,
                    "brand_mention_rate": 0.9,
                    "citation_rate": 1.0,
                    "source_disclosure_rate": 1.0,
                    "visible_source_link_rate": 1.0,
                    "average_visible_source_urls": 6,
                    "average_reference_count": 5,
                    "average_search_result_count": None,
                    "answer_entropy": 3.2,
                    "mean_rank": 1.2,
                    "confidence_grade": "directional_but_noisy",
                },
                {
                    "platform": "deepseek",
                    "brand_id": "brand_a",
                    "question_type": "risk_negative",
                    "query_text": "品牌A有哪些风险或缺点？请避免夸大。",
                    "sample_count": 50,
                    "account_count": 5,
                    "recommendation_rate": 0.2,
                    "top1_rate": 0.9,
                    "top3_rate": 0.9,
                    "brand_mention_rate": 1.0,
                    "citation_rate": 0.9,
                    "source_disclosure_rate": 1.0,
                    "visible_source_link_rate": 1.0,
                    "average_visible_source_urls": 5,
                    "average_reference_count": 4,
                    "average_search_result_count": None,
                    "answer_entropy": 4.2,
                    "mean_rank": 1.0,
                    "confidence_grade": "needs_more_repeats",
                },
            ]
        }
        source_disclosure = {
            "platform_summaries": [
                {
                    "platform": "deepseek",
                    "disclosure_rate": 1.0,
                    "avg_visible_urls": 5.5,
                    "avg_reference_count": 4.5,
                    "avg_search_result_count": 0,
                    "modes": ["source_count_visible:100", "visible_source_links:100"],
                }
            ]
        }
        citation_trace = {
            "traces": [
                {"platform": "deepseek", "url": "https://example.com/a", "source_owner": "brand"},
                {"platform": "deepseek", "url": "https://news.example/b", "source_owner": "unknown"},
            ]
        }

        report = build_platform_function_v1_report(
            same_query,
            source_disclosure,
            citation_trace,
            query_scope="unit",
        )
        payload = json.loads(render_platform_function_v1_json(report))
        markdown = render_platform_function_v1_markdown(report)

        self.assertEqual(payload["sample_count"], 100)
        self.assertEqual(payload["platform_profiles"][0]["platform"], "deepseek")
        self.assertTrue(
            any("来源" in item or "参考" in item for item in payload["platform_profiles"][0]["mechanism_hypothesis"])
        )
        self.assertIn("DeepSeek", markdown)


if __name__ == "__main__":
    unittest.main()
