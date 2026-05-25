import unittest

from geo_core.saas_production import (
    assess_production_readiness,
    auth_session_for_token,
    build_production_saas_plan,
    fingerprint_secret,
    hash_password,
    hash_session_token,
    password_credential_for_user,
    redact_secret,
    secret_record_from_ref,
    verify_password,
)


class SaaSProductionTest(unittest.TestCase):
    def test_password_hashing_and_session_token_hashing(self):
        encoded = hash_password("correct-horse")
        token = "session-token"

        self.assertTrue(verify_password("correct-horse", encoded))
        self.assertFalse(verify_password("wrong-horse", encoded))
        self.assertEqual(hash_session_token(token), hash_session_token(token))
        self.assertNotIn(token, hash_session_token(token))

    def test_secret_record_uses_reference_and_redaction(self):
        record = secret_record_from_ref(
            workspace_id="ws",
            key_name="OPENAI_API_KEY",
            provider="openai",
            secret_ref="env:OPENAI_API_KEY",
            secret_value_for_fingerprint="sk-test-123456789",
        )

        self.assertEqual(record.secret_ref, "env:OPENAI_API_KEY")
        self.assertEqual(record.secret_hash, fingerprint_secret("sk-test-123456789"))
        self.assertEqual(record.redacted_value, "sk-t...6789")
        self.assertNotEqual(record.redacted_value, "sk-test-123456789")
        self.assertEqual(redact_secret("short"), "*****")

    def test_factories_return_repository_models(self):
        credential = password_credential_for_user("user_1", "strong-password")
        session = auth_session_for_token("user_1", "token")

        self.assertEqual(credential.user_id, "user_1")
        self.assertEqual(session.user_id, "user_1")
        self.assertTrue(session.expires_at)

    def test_plan_and_readiness_explain_external_dependencies(self):
        plan = build_production_saas_plan()
        report = assess_production_readiness()

        capability_ids = {item["capability_id"] for item in plan["capabilities"]}
        self.assertIn("user_auth", capability_ids)
        self.assertIn("secret_management", capability_ids)
        self.assertIn("billing", capability_ids)
        self.assertEqual(report.status, "partial")
        self.assertGreater(report.partial_count, 0)


if __name__ == "__main__":
    unittest.main()
