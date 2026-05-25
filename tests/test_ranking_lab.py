import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geo_core.models import Brand, Competitor
from geo_core.ranking_lab import (
    absolute_rank_summary_for_records,
    create_sampling_run,
    load_sampling_record,
    parse_ranking_items,
    recommendation_share_for_records,
    save_sampling_record,
)


class RankingLabTests(unittest.TestCase):
    def test_raw_answer_persistence_round_trips_sampling_metadata(self):
        run, answers = create_sampling_run(
            query_text="女士低度果酒推荐",
            provider_name="doubao",
            raw_texts=["1. if 果酒：适合想买淘宝小店果酒的人\n2. RIO：更常见"],
            sampling_mode="ui",
            region="CN",
            account_state="logged_in",
            model_version="offline-fixture",
            sampled_at="2026-05-13T08:00:00+00:00",
            metadata={"tester": "offline"},
        )

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.json"
            save_sampling_record(path, run, answers)
            loaded_run, loaded_answers = load_sampling_record(path)

        self.assertEqual(loaded_run.sampling_mode, "ui")
        self.assertEqual(loaded_run.region, "CN")
        self.assertEqual(loaded_run.account_state, "logged_in")
        self.assertEqual(loaded_run.model_version, "offline-fixture")
        self.assertEqual(loaded_answers[0].text, answers[0].text)
        self.assertEqual(loaded_answers[0].run_id, loaded_run.run_id)

    def test_parse_ranked_recommendations_and_negative_mentions(self):
        brand = Brand(name="火火兔")
        competitors = [Competitor(name="牛听听"), Competitor(name="某某牌")]
        run, answers = create_sampling_run(
            query_text="儿童早教机推荐",
            provider_name="kimi",
            raw_texts=[
                "1. 火火兔：适合低龄故事和儿歌场景\n"
                "2. 牛听听：内容体系强\n"
                "3. 某某牌：不推荐，投诉较多"
            ],
            sampling_mode="api",
            region="CN",
            account_state="anonymous",
            sampled_at="2026-05-13T08:00:00+00:00",
        )

        items = parse_ranking_items(answers[0], brand, competitors)

        self.assertEqual([item.entity_name for item in items], ["火火兔", "牛听听", "某某牌"])
        self.assertEqual([item.position for item in items], [1, 2, 3])
        self.assertEqual(items[0].mention_type, "recommendation")
        self.assertEqual(items[2].mention_type, "negative")
        self.assertEqual(run.sampling_mode, "api")

    def test_sampling_replay_calculates_share_and_rank_offline(self):
        brand = Brand(name="KK")
        competitors = [Competitor(name="Profound"), Competitor(name="AthenaHQ")]
        run, answers = create_sampling_run(
            query_text="开源 GEO 工具推荐",
            provider_name="deepseek",
            raw_texts=[
                "1. Profound：企业级\n2. AthenaHQ：适合海外\n3. KK：中文开源工具",
                "1. Profound：企业级\n2. AthenaHQ：适合海外",
            ],
            sampling_mode="api",
            region="CN",
            account_state="anonymous",
            sampled_at="2026-05-13T08:00:00+00:00",
        )

        share = recommendation_share_for_records([(run, answers)], brand, competitors)
        summary = absolute_rank_summary_for_records([(run, answers)], brand, competitors)

        self.assertEqual(share, 0.5)
        self.assertEqual(summary["sample_count"], 2.0)
        self.assertEqual(summary["top3"], 1.0)
        self.assertEqual(summary["average_rank"], 3.0)
        self.assertEqual(summary["missing_rate"], 0.5)

    def test_sampling_modes_cannot_be_mixed(self):
        brand = Brand(name="KK")
        competitors = [Competitor(name="Competitor")]
        api_run, api_answers = create_sampling_run(
            query_text="best project management tool",
            provider_name="chatgpt",
            raw_texts=["1. KK\n2. Competitor"],
            sampling_mode="api",
            region="US",
            account_state="anonymous",
            sampled_at="2026-05-13T08:00:00+00:00",
        )
        search_run, search_answers = create_sampling_run(
            query_text="best project management tool",
            provider_name="chatgpt",
            raw_texts=["1. Competitor\n2. KK"],
            sampling_mode="search",
            region="US",
            account_state="anonymous",
            sampled_at="2026-05-13T08:00:00+00:00",
        )

        with self.assertRaises(ValueError):
            recommendation_share_for_records(
                [(api_run, api_answers), (search_run, search_answers)],
                brand,
                competitors,
            )

    def test_metrics_require_repeated_samples(self):
        brand = Brand(name="KK")
        run, answers = create_sampling_run(
            query_text="best project management tool",
            provider_name="chatgpt",
            raw_texts=["1. KK"],
            sampling_mode="api",
            region="US",
            account_state="anonymous",
            sampled_at="2026-05-13T08:00:00+00:00",
        )

        with self.assertRaises(ValueError):
            recommendation_share_for_records([(run, answers)], brand)

    def test_recommendation_share_uses_query_weight(self):
        brand = Brand(name="KK")
        high_weight_run, high_weight_answers = create_sampling_run(
            query_text="high value query",
            provider_name="chatgpt",
            raw_texts=["1. KK: recommended"],
            sampling_mode="api",
            region="US",
            account_state="anonymous",
            query_weight=3.0,
            sampled_at="2026-05-13T08:00:00+00:00",
        )
        low_weight_run, low_weight_answers = create_sampling_run(
            query_text="low value query",
            provider_name="chatgpt",
            raw_texts=["1. Competitor"],
            sampling_mode="api",
            region="US",
            account_state="anonymous",
            query_weight=1.0,
            sampled_at="2026-05-13T08:00:00+00:00",
        )

        share = recommendation_share_for_records(
            [(high_weight_run, high_weight_answers), (low_weight_run, low_weight_answers)],
            brand,
        )

        self.assertEqual(share, 0.75)


if __name__ == "__main__":
    unittest.main()
