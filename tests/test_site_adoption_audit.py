import unittest

from geo_core.site_adoption_audit import audit_site


class SiteAdoptionAuditTest(unittest.TestCase):
    def test_robots_block_is_detected(self):
        audit = audit_site(
            base_url="https://alpha.example",
            robots_txt="User-agent: GPTBot\nDisallow: /\n",
            sitemap_xml="<urlset><url><loc>https://alpha.example/</loc></url></urlset>",
            html_pages=[("https://alpha.example", "<html><title>A</title><h1>A</h1><p>" + "Text " * 80 + "</p></html>")],
            schema_documents=[{"@context": "https://schema.org", "@type": "Organization", "name": "Alpha", "url": "https://alpha.example"}],
        )
        self.assertIn("GPTBot", audit.crawl_result.blocked_ai_bots)

    def test_schema_validation_and_extractability(self):
        schema = {"@context": "https://schema.org", "@type": "Organization", "name": "Alpha", "url": "https://a.example"}
        audit = audit_site(
            base_url="https://alpha.example",
            robots_txt="User-agent: *\nAllow: /\n",
            sitemap_xml="<urlset><url><loc>https://alpha.example/</loc></url></urlset>",
            schema_documents=[schema],
            html_pages=[("https://alpha.example", "<html><title>Alpha</title><body><h1>Alpha</h1><p>" + "Alpha CRM helps teams. " * 20 + "</p></body></html>")],
        )
        self.assertEqual(audit.crawl_result.blocked_ai_bots, ())
        self.assertTrue(audit.schema_check.valid)
        self.assertGreaterEqual(audit.extractability_score, 70)

    def test_full_audit_tracks_sitemap_schema_and_html_evidence(self):
        html = """
        <html><head><title>AlphaCRM</title>
        <script type="application/ld+json">
        {"@context":"https://schema.org","@type":"Product","name":"AlphaCRM","description":"CRM for manufacturing teams.","brand":{"@type":"Brand","name":"AlphaCRM"},"offers":{"@type":"Offer","price":"99","priceCurrency":"USD"}}
        </script></head><body><h1>AlphaCRM</h1><p>AlphaCRM helps manufacturing teams manage sales pipelines,
        dealer relationships, and repeatable customer follow up. The public product page includes enough static
        text for crawlers to extract the product entity, category, audience, and evidence-backed claims.</p></body></html>
        """
        audit = audit_site(
            base_url="https://alpha.example",
            robots_txt="User-agent: *\nAllow: /\nSitemap: https://alpha.example/sitemap.xml\n",
            sitemap_xml="""<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
              <url><loc>https://alpha.example/products/crm</loc></url>
            </urlset>""",
            html_pages=[("https://alpha.example/products/crm", html)],
        )

        self.assertTrue(audit.passed)
        self.assertIn("Product", audit.schema_check.schema_types)
        self.assertEqual(audit.crawl_result.sitemap_urls, ("https://alpha.example/products/crm",))
        self.assertTrue(audit.crawl_result.evidence)
        self.assertTrue(audit.html_check.evidence)

    def test_full_audit_keeps_findings_evidence_backed(self):
        audit = audit_site(
            base_url="https://blocked.example",
            robots_txt="User-agent: GPTBot\nDisallow: /\n",
            sitemap_xml="not xml",
            html_pages=[("https://blocked.example", "<html><body><div id=\"root\"></div></body></html>")],
        )

        codes = {issue.code for issue in audit.issues}
        self.assertIn("robots_ai_bot_blocked", codes)
        self.assertIn("sitemap_invalid_xml", codes)
        self.assertIn("schema_missing", codes)
        self.assertIn("html_low_readable_text", codes)
        self.assertLess(audit.extractability_score, 50)
        self.assertTrue(all(issue.evidence for issue in audit.issues))


if __name__ == "__main__":
    unittest.main()
