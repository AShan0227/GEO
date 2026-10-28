import json
import unittest

from geo_core.content_experiment import (
    ContentExperimentAction,
    ExperimentMetricSnapshot,
    apply_observations,
    build_actions_from_publish_queue,
    build_content_experiment_library,
    classify_experiment_feedback,
    parse_publish_queue_text,
    rank_publish_actions,
    rank_publish_priorities,
    render_json,
    render_content_experiment_json,
    render_content_experiment_markdown,
    score_content_experiment,
)


class ContentExperimentTest(unittest.TestCase):
    def test_scores_and_ranks_publish_actions(self):
        strong = ContentExperimentAction(
            action_id="a1",
            brand="火火兔",
            hypothesis="FAQ schema should improve citation adoption.",
            query_family="conversion",
            platform_target="doubao",
            content_type="faq",
            channel="owned_site",
            variables_under_test=("faq", "schema"),
            publish_url="https://brand.example/faq",
            index_status="indexed",
            ai_adoption_probability=0.7,
            expected_rank_lift=0.2,
            expected_citation_lift=0.25,
            query_business_value=0.9,
            information_gain=0.8,
            content_quality_score=0.85,
            channel_authority=0.75,
            compliance_safety=0.9,
            production_cost=1,
            publish_friction=1,
            indexing_delay=1,
            saturation_risk=0.1,
        )
        weak = ContentExperimentAction(
            action_id="a2",
            brand="火火兔",
            hypothesis="Generic community note.",
            query_family="general",
            platform_target="doubao",
            content_type="community_qna",
            channel="community",
            variables_under_test=("community",),
            production_cost=3,
            publish_friction=3,
            indexing_delay=2,
            saturation_risk=0.8,
        )

        ranked = rank_publish_actions((weak, strong))
        priorities = rank_publish_priorities((weak, strong))
        score = score_content_experiment(strong)
        score_payload = json.loads(score.render_json())

        self.assertEqual(ranked[0].action_id, "a1")
        self.assertEqual(priorities[0].action_id, "a1")
        self.assertEqual(priorities[0].rank, 1)
        self.assertIn("AIAdoptionProbability", score_payload["formula_inputs"])
        self.assertIn("truth_policy", score_payload)
        self.assertGreater(score.score, 0)
        self.assertIn("AIAdoptionProbability", score.formula)

    def test_feedback_classifies_visibility_and_rank_patterns(self):
        baseline = ExperimentMetricSnapshot(absolute_rank_score=0.2, citation_quality=0.1, narrative_quality=0.3)
        retest = ExperimentMetricSnapshot(absolute_rank_score=0.22, citation_quality=0.3, narrative_quality=0.5)
        action = ContentExperimentAction(
            action_id="a1",
            brand="火火兔",
            hypothesis="Media source should increase citations.",
            query_family="category_share",
            platform_target="yuanbao",
            content_type="media_brief",
            channel="authority_media",
            variables_under_test=("third_party_source_authority",),
            publish_url="https://media.example/alilo",
            index_status="indexed",
            baseline_metrics=baseline,
            retest_metrics=retest,
            observed_ai_cited=True,
            attribution_level="mechanism_supported",
        )

        feedback = classify_experiment_feedback(action)

        self.assertEqual(feedback.status, "cited_no_rank_lift")
        self.assertTrue(feedback.can_update_methodology)
        self.assertFalse(feedback.can_claim_causality)
        self.assertGreater(feedback.metric_lifts["citation_quality"], 0)

    def test_no_index_feedback_does_not_blame_content(self):
        action = ContentExperimentAction(
            action_id="a1",
            brand="火火兔",
            hypothesis="Category page should lift rank.",
            query_family="category_share",
            platform_target="kimi",
            content_type="category_page",
            channel="owned_site",
            variables_under_test=("category_fit",),
            baseline_metrics=ExperimentMetricSnapshot(absolute_rank_score=0.1),
            retest_metrics=ExperimentMetricSnapshot(absolute_rank_score=0.1),
            index_status="published",
        )

        feedback = classify_experiment_feedback(action)

        self.assertEqual(feedback.status, "no_crawl_no_index")
        self.assertIn("robots", feedback.next_action)
        self.assertFalse(feedback.can_claim_causality)

    def test_builds_library_from_publish_queue_and_observations(self):
        rows = parse_publish_queue_text(
            "priority,asset,publish_target,ranking_mechanism,blocked_by\n"
            "P0,owned-site/pages/early-education-learning-device-guide.md,官网/CMS,category_fit;absolute_rank_lift,CMS\n"
            "P1,third-party/media-brief.md,媒体/垂直内容平台,third_party_source_authority,media\n"
        )
        actions = build_actions_from_publish_queue(rows, project_id="p1", brand="火火兔")
        observed = apply_observations(
            actions,
            {
                actions[0].action_id: {
                    "publish_url": "https://brand.example/guide",
                    "index_status": "ai_visible",
                    "observed_crawled": True,
                    "observed_indexed": True,
                    "baseline_metrics": {"absolute_rank_score": 0.2, "citation_quality": 0.2},
                    "retest_metrics": {"absolute_rank_score": 0.35, "citation_quality": 0.25},
                    "attribution_level": "observed",
                }
            },
        )
        library = build_content_experiment_library(project_id="p1", brand="火火兔", actions=observed)
        payload = json.loads(render_content_experiment_json(library))
        markdown = render_content_experiment_markdown(library)

        self.assertEqual(len(actions), 2)
        self.assertEqual(payload["schema_version"], "hedgehog.content_experiment_library.v1")
        self.assertEqual(payload["summary"]["action_count"], 2)
        self.assertEqual(payload["publish_priorities"][0]["rank"], 1)
        self.assertIn("Do not claim causality", payload["truth_policy"])
        self.assertIn("内容发布动作实验库", markdown)

    def test_objects_render_json_for_saas_storage(self):
        action = ContentExperimentAction(
            action_id="a1",
            brand="火火兔",
            hypothesis="Owned FAQ should improve source adoption.",
            query_family="conversion",
            platform_target="doubao",
            content_type="faq",
            channel="owned_site",
            variables_under_test=("faq",),
        )
        library = build_content_experiment_library(project_id="p1", brand="火火兔", actions=(action,))

        action_payload = json.loads(action.render_json())
        library_payload = json.loads(render_json(library))

        self.assertEqual(action_payload["action_id"], "a1")
        self.assertEqual(library_payload["schema_version"], "hedgehog.content_experiment_library.v1")
        self.assertIn("publish_priorities", library_payload)


if __name__ == "__main__":
    unittest.main()
