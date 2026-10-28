import unittest

from geo_core.intake_autofill import (
    autofill_from_official_site,
    classify_intake_fields,
    generate_brand_onboarding_next_question,
    generate_gap_questions,
    parse_official_site_html,
)


class IntakeAutofillTest(unittest.TestCase):
    def test_classifies_fields_into_onboarding_buckets(self):
        buckets = classify_intake_fields()

        self.assertIn("brand_name", {field.field_id for field in buckets["required"]})
        self.assertIn("target_queries", {field.field_id for field in buckets["optional"]})
        self.assertIn("public_facts", {field.field_id for field in buckets["auto"]})
        self.assertIn("baseline_metrics", {field.field_id for field in buckets["internal"]})

    def test_gap_questions_use_missing_customer_fields_in_order(self):
        questions = generate_gap_questions({"brand_name": "AlphaCRM", "official_site": "   "})

        self.assertEqual(questions[0].field_id, "official_site")
        self.assertEqual(questions[0].bucket, "required")
        self.assertIn("官网", questions[0].question)
        self.assertIn("competitors", [question.field_id for question in questions])

    def test_parse_official_site_html_extracts_verifiable_autofill(self):
        html = """
        <html>
          <head>
            <title>AlphaCRM - Manufacturing CRM</title>
            <meta name="description" content="AlphaCRM helps manufacturing teams manage dealers and sales.">
            <meta property="og:site_name" content="AlphaCRM">
            <link rel="canonical" href="/products/crm">
          </head>
          <body>
            <a href="/pricing">Pricing</a>
            <a href="https://docs.alpha.example">Docs</a>
          </body>
        </html>
        """

        result = parse_official_site_html("https://alpha.example", html)
        patch = result.as_patch()

        self.assertEqual(result.title, "AlphaCRM - Manufacturing CRM")
        self.assertEqual(result.meta_description, "AlphaCRM helps manufacturing teams manage dealers and sales.")
        self.assertEqual(patch["official_site"], "https://alpha.example/products/crm")
        self.assertEqual(patch["brand_name"], "AlphaCRM")
        self.assertIn("官网标题", patch["public_facts"])
        self.assertIn("Pricing -> https://alpha.example/pricing", patch["public_facts"])

    def test_autofill_from_official_site_uses_injected_fetcher_only(self):
        requested_urls = []

        def fake_fetcher(url):
            requested_urls.append(url)
            return "<html><head><title>Beta Shop | Natural snacks</title></head></html>"

        result = autofill_from_official_site("https://beta.example", fetcher=fake_fetcher)

        self.assertEqual(requested_urls, ["https://beta.example"])
        self.assertEqual(result.as_patch()["brand_name"], "Beta Shop")
        with self.assertRaises(ValueError):
            autofill_from_official_site("https://beta.example")

    def test_onboarding_next_question_prefers_missing_required_fields(self):
        next_question = generate_brand_onboarding_next_question({"brand_name": "AlphaCRM"})

        self.assertEqual(next_question.field_id, "official_site")
        self.assertEqual(next_question.bucket, "required")
        self.assertIn("官网", next_question.prompt)

    def test_onboarding_next_question_confirms_autofilled_brand_when_required_complete(self):
        autofill = parse_official_site_html(
            "https://alpha.example",
            "<html><head><title>AlphaCRM - Manufacturing CRM</title></head></html>",
        )
        provided = {
            "official_site": "https://alpha.example",
            "business_goal": "企业线索",
            "products": ["CRM"],
            "differentiators": ["制造业线索流程"],
            "competitors": ["HubSpot"],
            "priority_platforms": ["ChatGPT"],
            "must_not_say": ["不承诺收益"],
        }

        next_question = generate_brand_onboarding_next_question(provided, autofill=autofill)

        self.assertEqual(next_question.field_id, "brand_name")
        self.assertIn("AlphaCRM", next_question.prompt)
        self.assertIn("官网证据", next_question.autofill_hint)


if __name__ == "__main__":
    unittest.main()
