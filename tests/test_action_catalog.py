import unittest

from geo_core.action_catalog import (
    ACTION_CATALOG,
    find_actions_by_failure_type,
    find_actions_by_target_metric,
    get_action,
    validate_catalog,
)


class ActionCatalogTest(unittest.TestCase):
    def test_catalog_has_required_granular_actions(self):
        action_ids = {action.action_id for action in ACTION_CATALOG}

        required = {
            "robots_allow_ai_crawlers",
            "robots_allow_oai_searchbot",
            "robots_allow_perplexitybot",
            "sitemap_refresh_ai_paths",
            "canonical_fix_primary_urls",
            "schema_org_organization",
            "schema_product",
            "schema_faq",
            "schema_review",
            "merchant_product_feed",
            "brand_fact_sheet",
            "product_fact_sheet",
            "comparison_page",
            "use_case_page",
            "human_faq_page",
            "llms_txt",
            "llms_full_txt",
            "ai_markdown_summary",
            "brand_json",
            "product_json",
            "third_party_source_pitch",
            "authoritative_citation",
            "error_claim_correction",
            "negative_source_mitigation",
            "positive_review_collection",
        }

        self.assertTrue(required.issubset(action_ids))
        self.assertGreaterEqual(len(ACTION_CATALOG), 25)

    def test_every_action_binds_metric_mechanism_evidence_risk_cost_and_delay(self):
        validate_catalog()

        for action in ACTION_CATALOG:
            self.assertTrue(action.failure_type)
            self.assertTrue(action.target_metric)
            self.assertTrue(action.expected_mechanism)
            self.assertTrue(action.evidence_required)
            self.assertGreaterEqual(action.risk, 0)
            self.assertGreater(action.cost, 0)
            self.assertGreater(action.time_delay, 0)

    def test_actions_are_queryable_by_failure_type_and_metric(self):
        crawler_actions = find_actions_by_failure_type("crawler_access_blocked")
        structured_actions = find_actions_by_failure_type("structured_data_gap")
        citation_actions = find_actions_by_target_metric("citation_score")

        self.assertIn("robots_allow_oai_searchbot", {action.action_id for action in crawler_actions})
        self.assertIn("schema_product", {action.action_id for action in structured_actions})
        self.assertIn("product_json", {action.action_id for action in citation_actions})

    def test_related_failure_type_lookup_includes_granular_action(self):
        actions = find_actions_by_failure_type("crawl_failure")

        self.assertIn("robots_allow_perplexitybot", {action.action_id for action in actions})
        self.assertEqual("schema_product", get_action("schema_product").action_id)


if __name__ == "__main__":
    unittest.main()
