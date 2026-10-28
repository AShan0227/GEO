import json
import unittest

from geo_core.customer_connectors import (
    assess_customer_connector_readiness,
    build_customer_connector_plan,
    generate_customer_connector_json,
    generate_customer_connector_markdown,
    parse_ga4_csv,
    parse_product_feed_csv,
    parse_search_console_csv,
    parse_server_log_csv,
)


class CustomerConnectorsTest(unittest.TestCase):
    def test_plan_covers_closed_loop_customer_systems(self):
        plan = build_customer_connector_plan()
        connector_ids = {item["connector_id"] for item in plan["connectors"]}

        self.assertEqual(plan["schema_version"], "geo.customer_connectors.v1")
        for connector_id in ("official_site", "cms", "search_console", "bing_webmaster", "ga4", "server_logs", "product_feed"):
            self.assertIn(connector_id, connector_ids)
        self.assertIn("不能说成确定性因果", plan["closed_loop_rule"])

    def test_readiness_blocks_without_permissioned_connectors(self):
        report = assess_customer_connector_readiness({"official_site": "https://brand.example"})

        self.assertEqual(report.status, "blocked")
        self.assertGreater(report.blocked_count, 0)
        self.assertTrue(any(item.connector_id == "search_console" and item.status == "blocked" for item in report.items))

    def test_readiness_ready_when_all_connectors_are_provided(self):
        plan = build_customer_connector_plan()
        provided = {item["connector_id"]: "provided" for item in plan["connectors"]}

        report = assess_customer_connector_readiness(provided)

        self.assertEqual(report.status, "ready")
        self.assertEqual(report.blocked_count, 0)

    def test_markdown_and_json_outputs(self):
        markdown = generate_customer_connector_markdown()
        payload = json.loads(generate_customer_connector_json())

        self.assertIn("GEO 客户权限与连接器清单", markdown)
        self.assertEqual(payload["schema_version"], "geo.customer_connectors.v1")

    def test_customer_export_parsers_normalize_key_fields(self):
        gsc = parse_search_console_csv("Top queries,URL,Clicks,Impressions,CTR,Avg. position\n火火兔,https://brand.example,10,100,10%,3.2\n")
        logs = parse_server_log_csv("time,path,status,ua\n2026-05-14,/ai/brand.md,200,Googlebot\n")
        feed = parse_product_feed_csv("product_id,name,description,url,price,availability,brand\nv12,V12,早教,https://brand.example/v12,999 CNY,in stock,火火兔\n")
        ga4 = parse_ga4_csv("landing_page,sessions,engaged sessions,key events\n/ai/brand.md,20,12,2\n")

        self.assertEqual(gsc.status, "ready")
        self.assertEqual(logs.normalized_records[0]["user_agent"], "Googlebot")
        self.assertEqual(feed.normalized_records[0]["link"], "https://brand.example/v12")
        self.assertEqual(ga4.normalized_records[0]["conversions"], "2")


if __name__ == "__main__":
    unittest.main()
