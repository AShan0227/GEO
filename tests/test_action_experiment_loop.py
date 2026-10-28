import json
import unittest

from geo_core.action_experiment_loop import (
    audit_account_pool,
    build_action_experiment_loop,
    classify_citation_sources,
    render_action_experiment_loop_json,
)


class ActionExperimentLoopTests(unittest.TestCase):
    def test_classifies_visible_sources_and_detects_owned_gap(self):
        payload = {
            "traces": [
                {"url": "https://www.ithome.com/0/1.htm", "platform": "kimi", "trace_type": "visible", "confidence": 0.8, "turn_kind": "main_probe"},
                {"url": "https://post.smzdm.com/p/abc", "platform": "deepseek", "trace_type": "visible", "confidence": 0.8, "turn_kind": "main_probe"},
                {"url": "https://www.alilo.com.cn/brand", "platform": "doubao", "trace_type": "visible", "confidence": 0.8, "turn_kind": "main_probe"},
            ]
        }

        summary = classify_citation_sources(payload, owned_domains=("alilo.com.cn",))

        self.assertEqual(summary.classified_count, 3)
        self.assertEqual(summary.source_class_counts["owned_brand"], 1)
        self.assertEqual(summary.source_class_counts["authority_media"], 1)
        self.assertEqual(summary.source_class_counts["community_review"], 1)
        self.assertFalse(summary.owned_source_gap)

    def test_builds_action_loop_from_platform_candidates(self):
        citation_trace = {
            "traces": [
                {"url": "https://www.ithome.com/0/1.htm", "platform": "kimi", "trace_type": "visible", "confidence": 0.8, "turn_kind": "main_probe"},
                {"url": "https://post.smzdm.com/p/abc", "platform": "yuanbao", "trace_type": "visible", "confidence": 0.8, "turn_kind": "main_probe"},
            ]
        }
        adoption = {
            "candidates": [
                {"platform": "kimi", "action_bias": ["third_party_citable_source_pack", "owned_entity_and_category_fact_page"]},
                {"platform": "doubao", "action_bias": ["claim_boundary_and_reputation_repair", "source_disclosure_trace_retest"]},
            ]
        }
        publish_rows = (
            {"asset": "owned-site/pages/alilo-brand-facts.md", "publish_target": "官网/CMS"},
            {"asset": "owned-site/pages/early-education-learning-device-guide.md", "publish_target": "官网/CMS"},
            {"asset": "third-party/media-brief.md", "publish_target": "媒体"},
        )

        report = build_action_experiment_loop(
            project_id="seed",
            brand="火火兔 / Alilo",
            query_scope="早教机推荐",
            citation_trace_payload=citation_trace,
            platform_adoption_payload=adoption,
            publish_queue_rows=publish_rows,
            owned_domains=("alilo.com.cn",),
        )
        payload = json.loads(render_action_experiment_loop_json(report))

        self.assertEqual(payload["schema_version"], "hedgehog.action_experiment_loop.v1")
        self.assertEqual(report.status, "ready_for_action_experiment")
        action_types = {item["action_type"] for item in payload["actions"]}
        self.assertIn("claim_boundary_and_reputation_repair", action_types)
        self.assertIn("third_party_citable_source_pack", action_types)
        self.assertIn("owned_entity_and_category_fact_page", action_types)
        self.assertTrue(any(item["holdout_query_families"] for item in payload["actions"]))

    def test_account_pool_reports_unusable_accounts_only(self):
        pool = {
            "accounts": [
                {"account_id": "doubao_a01", "platform": "doubao", "status": "ready", "login_state": "logged_in_profile_verified"},
                {"account_id": "yuanbao_a05", "platform": "yuanbao", "status": "needs_login", "login_state": "manual_login_required"},
            ]
        }

        health = audit_account_pool(pool)

        self.assertEqual(len(health), 1)
        self.assertEqual(health[0].account_id, "yuanbao_a05")
        self.assertEqual(health[0].action_required, "relogin_or_replace_account")


if __name__ == "__main__":
    unittest.main()
