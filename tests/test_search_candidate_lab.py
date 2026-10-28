import json
import unittest

from geo_core.search_candidate_lab import (
    build_search_candidate_lab,
    render_search_candidate_json,
    search_candidates_from_rows,
    source_snapshots_from_candidates,
)


class SearchCandidateLabTest(unittest.TestCase):
    def test_reconstructs_candidate_pool_and_detects_owned_gap(self):
        rows = (
            {"query_text": "儿童早教学习机推荐", "platform": "doubao", "url": "https://competitor.example/review", "rank": "1", "source_channel": "search"},
            {"query_text": "儿童早教学习机推荐", "platform": "doubao", "url": "https://zhihu.com/question/1", "rank": "2", "source_channel": "community"},
        )
        candidates = search_candidates_from_rows(rows, owned_domains=("alilo.com.cn",), competitor_domains=("competitor.example",))
        report = build_search_candidate_lab(candidates, ai_visible_urls=("https://competitor.example/review",))
        payload = json.loads(render_search_candidate_json(report))
        snapshots = source_snapshots_from_candidates(candidates)

        self.assertEqual(payload["schema_version"], "hedgehog.search_candidate_lab.v1")
        self.assertEqual(payload["candidate_count"], 2)
        self.assertEqual(payload["owner_share"]["competitor"], 0.5)
        self.assertTrue(payload["gaps"])
        self.assertEqual(snapshots[0].owner, "competitor")
        self.assertGreater(payload["top_candidates"][0]["candidate_weight"], 0.7)


if __name__ == "__main__":
    unittest.main()
