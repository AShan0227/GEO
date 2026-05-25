import unittest

from geo_core.platform_preference import (
    CitationPreferenceObservation,
    diagnose_platform_source_gap,
    learn_platform_citation_profiles,
    profile_for,
)


class PlatformPreferenceTest(unittest.TestCase):
    def test_learns_selection_support_and_absorption_rates(self):
        observations = [
            CitationPreferenceObservation(
                platform="Perplexity",
                query_category="conversion",
                source_owner="brand",
                source_kind="faq",
                citation_selected=True,
                claim_supported=True,
                answer_absorbed=True,
                confidence=1.0,
                rank_position=1,
                evidence_ids=("ev_1",),
            ),
            CitationPreferenceObservation(
                platform="Perplexity",
                query_category="conversion",
                source_owner="third_party",
                source_kind="media",
                citation_selected=True,
                claim_supported=False,
                answer_absorbed=False,
                confidence=0.5,
                rank_position=3,
                evidence_ids=("ev_2",),
            ),
        ]

        profile = learn_platform_citation_profiles(observations)[0]

        self.assertEqual(profile.platform, "perplexity")
        self.assertEqual(profile.observation_count, 2)
        self.assertAlmostEqual(profile.selection_rate, 1.0)
        self.assertAlmostEqual(profile.support_rate, 1.0 / 1.5)
        self.assertAlmostEqual(profile.absorption_rate, 1.0 / 1.5)
        self.assertEqual(profile.average_rank_position, 2.0)
        self.assertAlmostEqual(profile.source_owner_weights["brand"], 1.0 / 1.5)
        self.assertIn("ev_1", profile.evidence_ids)
        self.assertGreater(profile.citation_absorption_score, 0.7)
        self.assertEqual(profile.certainty, "low")

    def test_profile_lookup_and_gap_diagnosis(self):
        profiles = learn_platform_citation_profiles(
            [
                CitationPreferenceObservation("Kimi", "brand_mind", "brand", "official_site", True, True, False),
                CitationPreferenceObservation("Kimi", "brand_mind", "competitor", "media", True, True, True),
                CitationPreferenceObservation("Kimi", "brand_mind", "competitor", "media", True, True, True),
                CitationPreferenceObservation("Kimi", "brand_mind", "third_party", "media", True, True, True),
            ]
        )
        combined = profile_for(profiles, platform="Kimi", query_category="brand_mind")
        competitor = learn_platform_citation_profiles(
            [
                CitationPreferenceObservation("Kimi", "brand_mind", "competitor", "media", True, True, True),
                CitationPreferenceObservation("Kimi", "brand_mind", "third_party", "media", True, True, True),
            ]
        )[0]
        brand = learn_platform_citation_profiles(
            [
                CitationPreferenceObservation("Kimi", "brand_mind", "brand", "official_site", True, True, False),
            ]
        )[0]

        gap = diagnose_platform_source_gap(
            platform="Kimi",
            query_category="brand_mind",
            brand_profile=brand,
            competitor_profile=competitor,
        )

        self.assertIsNotNone(combined)
        self.assertIsNotNone(gap)
        self.assertGreater(gap.competitor_advantage, 0.1)
        self.assertIn(gap.recommended_action_family, {"build_third_party_source", "strengthen_owned_source"})
        self.assertEqual(gap.attribution_level, "observed")


if __name__ == "__main__":
    unittest.main()
