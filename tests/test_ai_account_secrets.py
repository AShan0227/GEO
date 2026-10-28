import json
import unittest

from geo_core.ai_account_secrets import build_ai_account_secret_manifest


class AIAccountSecretsTest(unittest.TestCase):
    def test_manifest_keeps_ai_entry_accounts_as_refs_without_plaintext(self):
        manifest = build_ai_account_secret_manifest(
            brand_id="seed-001-huohuotu",
            source_ref="unit-test",
            platform_accounts={
                "Perplexity": "ops@example.test",
                "元宝": ["13900001234", "13800138000"],
            },
        )

        payload = manifest.to_dict()
        serialized = json.dumps(payload, ensure_ascii=False)

        self.assertEqual(payload["schema_version"], "hedgehog.ai_account_secret_manifest.v1")
        self.assertEqual(payload["record_count"], 3)
        self.assertIn("local-intake://seed-001-huohuotu/unit-test/ai-entry/perplexity/primary", serialized)
        self.assertIn("local-intake://seed-001-huohuotu/unit-test/ai-entry/yuanbao/backup_1", serialized)
        self.assertIn("login_email", serialized)
        self.assertIn("login_phone", serialized)
        self.assertNotIn("ops@example.test", serialized)
        self.assertNotIn("13900001234", serialized)
        self.assertNotIn("13800138000", serialized)


if __name__ == "__main__":
    unittest.main()
