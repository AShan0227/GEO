import unittest

from geo_core.models import Citation, ClaimSourceMatch
from geo_core.source_evidence_map import build_platform_source_graph, build_source_evidence_map


class SourceEvidenceMapTest(unittest.TestCase):
    def test_groups_sources_without_causal_claim(self):
        citations = [
            Citation(url="https://alpha.example/case"),
            Citation(url="https://media.example/review"),
            Citation(url="https://beta.example/page"),
        ]
        matches = [ClaimSourceMatch(claim_id="c1", source_id="s1", confidence=0.6)]
        source_map = build_source_evidence_map(citations, matches, owned_domains=["alpha.example"], competitor_domains=["beta.example"])

        self.assertEqual(len(source_map.owned_sources), 1)
        self.assertEqual(len(source_map.third_party_sources), 1)
        self.assertEqual(len(source_map.competitor_sources), 1)
        self.assertFalse(source_map.causal_claim_allowed)

    def test_builds_platform_source_graph_with_owner_delta(self):
        graph = build_platform_source_graph(
            [
                {"url": "https://brand.example/facts", "explicit_citation": True, "claim_support_count": 2},
                {"url": "https://competitor.example/page", "explicit_citation": True, "claim_support_count": 1},
                {"url": "https://competitor.example/review", "explicit_citation": False, "claim_support_count": 0},
                {"url": "https://media.example/list", "tier": "B", "explicit_citation": True},
            ],
            platform="doubao",
            owned_domains=["brand.example"],
            competitor_domains=["competitor.example"],
        )

        self.assertEqual(graph.platform, "doubao")
        self.assertEqual(graph.node_count, 4)
        self.assertGreater(graph.owner_share["competitor"], graph.owner_share["brand"])
        self.assertTrue(graph.owned_source_gap)


if __name__ == "__main__":
    unittest.main()
