import json
import unittest

from geo_core.ai_native_surface import EvidenceSource, build_ai_native_surface


class AiNativeSurfaceTest(unittest.TestCase):
    def test_build_assets_and_validate_consistency(self):
        brand = {
            "name": "AlphaCRM",
            "description": "AlphaCRM helps manufacturing teams manage sales.",
            "website": "https://alpha.example",
        }
        result = build_ai_native_surface(
            brand,
            products=[{"name": "AlphaCRM", "description": "Manufacturing CRM", "url": "https://alpha.example/product"}],
            faqs=[{"question": "Who uses AlphaCRM", "answer": "Manufacturing teams use AlphaCRM.", "url": "https://alpha.example/faq"}],
            evidence=[EvidenceSource("ev1", "https://alpha.example", "Alpha", "AlphaCRM helps manufacturing teams manage sales.")],
            human_pages={
                "https://alpha.example": "AlphaCRM helps manufacturing teams manage sales.",
                "https://alpha.example/product": "AlphaCRM Manufacturing CRM",
                "https://alpha.example/faq": "Manufacturing teams use AlphaCRM.",
            },
            updated_at="2026-05-13",
        )

        assets = result.asset_map()
        self.assertIn("/llms.txt", assets)
        self.assertIn("/llms-full.txt", assets)
        self.assertIn("/.well-known/ai-summary.json", assets)
        self.assertTrue(result.fact_consistent)

    def test_assets_include_brand_product_faq_evidence_and_schema(self):
        result = build_ai_native_surface(
            {
                "name": "AlphaCRM",
                "tagline": "CRM for manufacturing sales teams.",
                "description": "AlphaCRM helps manufacturing teams manage sales.",
                "website": "https://alpha.example",
                "faq_url": "https://alpha.example/faq",
            },
            products=[
                {
                    "name": "AlphaCRM Pro",
                    "description": "Manufacturing CRM with dealer pipeline tracking.",
                    "url": "https://alpha.example/product",
                    "price": "99",
                    "category": "CRM",
                    "currency": "USD",
                }
            ],
            faqs=[
                {
                    "question": "Who uses AlphaCRM?",
                    "answer": "Manufacturing teams use AlphaCRM.",
                    "url": "https://alpha.example/faq",
                }
            ],
            evidence=[EvidenceSource("ev1", "https://alpha.example/facts", "Facts", "Official facts.")],
            human_pages={
                "https://alpha.example": "CRM for manufacturing sales teams. AlphaCRM helps manufacturing teams manage sales.",
                "https://alpha.example/product": "AlphaCRM Pro Manufacturing CRM with dealer pipeline tracking. 99 CRM",
                "https://alpha.example/faq": "Manufacturing teams use AlphaCRM.",
            },
            updated_at="2026-05-13",
        )

        assets = result.asset_map()
        self.assertIn("/ai/brand.md", assets)
        self.assertIn("/ai/brand.json", assets)
        self.assertIn("/ai/product.json", assets)
        self.assertIn("/ai/products.json", assets)
        self.assertIn("/ai/faq.json", assets)
        self.assertIn("/ai/comparison.md", assets)
        self.assertIn("/ai/evidence.md", assets)
        self.assertIn("/ai/evidence.json", assets)
        self.assertIn("/ai/feeds/products.json", assets)
        self.assertIn("/ai/feeds/faq.json", assets)
        self.assertIn("/ai/feeds/evidence.json", assets)
        self.assertEqual(json.loads(assets["/schema/products.json"])[0]["@type"], "Product")
        self.assertEqual(json.loads(assets["/schema/faq.json"])["@type"], "FAQPage")
        self.assertEqual(json.loads(assets["/ai/feeds/products.json"])["feed_type"], "geo.ai_native.products.v1")
        self.assertIn("claim_anchor_base", json.loads(assets["/ai/brand.json"]))
        self.assertIn("claim:brand.tagline", assets["/ai/comparison.md"])
        self.assertIn("Supports claims", assets["/ai/evidence.md"])
        self.assertTrue(all(claim.canonical_url and claim.updated_at and claim.evidence_ids for claim in result.claims))

    def test_fact_consistency_flags_claim_missing_from_human_page(self):
        result = build_ai_native_surface(
            {
                "name": "AlphaCRM",
                "tagline": "CRM for manufacturing sales teams.",
                "description": "AlphaCRM helps manufacturing teams manage sales.",
                "website": "https://alpha.example",
            },
            products=[
                {
                    "name": "AlphaCRM Pro",
                    "description": "Manufacturing CRM with dealer pipeline tracking.",
                    "url": "https://alpha.example/product",
                }
            ],
            faqs=[],
            evidence=[EvidenceSource("ev1", "https://alpha.example/facts", "Facts", "Official facts.")],
            human_pages={
                "https://alpha.example": "AlphaCRM helps manufacturing teams manage sales.",
                "https://alpha.example/product": "AlphaCRM Pro",
            },
            updated_at="2026-05-13",
        )

        self.assertFalse(result.fact_consistent)
        missing = {issue.claim_id for issue in result.consistency_report.issues}
        self.assertIn("brand.tagline", missing)
        self.assertIn("product.1.description", missing)


if __name__ == "__main__":
    unittest.main()
