import unittest

from geo_core.source_reliability import (
    CollectionArtifact,
    SourceObservation,
    observation_from_artifact,
    reliability_gate,
    serialize_reliability_report,
    tier_for_source_kind,
)


class SourceReliabilityTest(unittest.TestCase):
    def test_artifact_hash_and_source_kind_tier_are_stable(self):
        artifact = CollectionArtifact(
            source_id="official_home",
            source_kind="official_site",
            capture_method="public_web_crawl",
            url="https://brand.example",
            title="Brand",
            raw_content="Brand source of truth",
        )

        observation = observation_from_artifact(artifact, claim_match_confidence=0.8)

        self.assertEqual(tier_for_source_kind("official_site"), "B")
        self.assertEqual(observation.tier, "B")
        self.assertEqual(observation.content_hash, artifact.content_hash)
        self.assertEqual(len(artifact.content_hash), 64)
        self.assertGreaterEqual(observation.reliability_score, 0.7)

    def test_first_party_customer_connector_passes_gate(self):
        artifact = CollectionArtifact(
            source_id="gsc_export",
            source_kind="search_console",
            capture_method="customer_connector",
            raw_content="indexed pages export",
        )
        observation = observation_from_artifact(artifact, customer_controlled=True)

        gate = reliability_gate([observation])

        self.assertTrue(gate.passed)
        self.assertTrue(gate.deterministic_allowed)
        self.assertEqual(gate.tier_counts["S"], 1)

    def test_ai_self_report_alone_is_capped_and_not_deterministic(self):
        observation = SourceObservation(
            source_id="self_report_1",
            source_kind="ai_self_report",
            tier="D",
            verification_status="unverified",
            url="https://maybe.example",
        )

        gate = reliability_gate([observation])

        self.assertLessEqual(observation.reliability_score, 0.28)
        self.assertFalse(gate.passed)
        self.assertFalse(gate.deterministic_allowed)
        self.assertIn("only AI self-reported source leads are present", gate.reasons)

    def test_self_report_can_join_deterministic_evidence_only_after_corroboration(self):
        self_report = SourceObservation(
            source_id="self_report_1",
            source_kind="ai_self_report",
            tier="D",
            verification_status="corroborated",
            url="https://source.example/review",
            claim_match_confidence=0.9,
            explicit_citation=True,
        )
        explicit_citation = SourceObservation(
            source_id="citation_1",
            source_kind="ai_explicit_citation",
            tier="A",
            verification_status="verified",
            url="https://source.example/review",
            explicit_citation=True,
        )

        gate = reliability_gate([self_report, explicit_citation])

        self.assertTrue(gate.passed)
        self.assertTrue(gate.deterministic_allowed)

    def test_contradicted_source_blocks_gate(self):
        observation = SourceObservation(
            source_id="bad_source",
            source_kind="official_site",
            tier="B",
            verification_status="contradicted",
            url="https://brand.example/old",
        )

        gate = reliability_gate([observation])

        self.assertEqual(observation.reliability_score, 0.0)
        self.assertFalse(gate.passed)
        self.assertIn("at least one source observation is contradicted", gate.reasons)

    def test_serialized_report_contains_truth_policy_and_scores(self):
        observation = SourceObservation(
            source_id="citation_1",
            source_kind="ai_explicit_citation",
            tier="A",
            verification_status="verified",
            explicit_citation=True,
        )

        report = serialize_reliability_report([observation])

        self.assertEqual(report["schema_version"], "geo.source_reliability.v1")
        self.assertIn("AI self-reported sources are leads", report["truth_policy"])
        self.assertIn("reliability_score", report["observations"][0])


if __name__ == "__main__":
    unittest.main()
