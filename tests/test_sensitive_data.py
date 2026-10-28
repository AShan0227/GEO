import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import geo_cli
from geo_core.product_identity import PRODUCT_CN_NAME, PRODUCT_EN_NAME, product_display_name
from geo_core.sensitive_data import (
    assert_customer_visible_text_is_sanitized,
    build_sensitive_data_report,
    extract_docx_text,
    redact_sensitive_text,
    sanitize_payload,
)


class SensitiveDataTest(unittest.TestCase):
    def test_product_identity_is_hedgehog(self):
        self.assertEqual(PRODUCT_CN_NAME, "刺猬")
        self.assertEqual(PRODUCT_EN_NAME, "Hedgehog")
        self.assertEqual(product_display_name(), "刺猬 (Hedgehog) GEO")

    def test_redacts_contacts_secrets_and_password_locations(self):
        text = "\n".join(
            [
                "公司专用邮箱：ops@example.test",
                "公司专用手机号：13900001234",
                "API Key 位置：Secret-DS-001",
                "密码/密钥临时存放位置：飞书账号管理表",
            ]
        )

        redacted = redact_sensitive_text(text)

        self.assertNotIn("ops@example.test", redacted)
        self.assertNotIn("13900001234", redacted)
        self.assertNotIn("Secret-DS-001", redacted)
        self.assertNotIn("飞书账号管理表", redacted)
        self.assertIn("<redacted:email>", redacted)
        self.assertIn("<redacted:password_or_secret_location>", redacted)

    def test_manifest_contains_fingerprints_not_raw_values(self):
        report = build_sensitive_data_report("邮箱：ops@example.com\nDeepSeek API Key：Secret-DS-001", source_ref="doc")
        payload = report.to_dict()
        serialized = json.dumps(payload, ensure_ascii=False)

        self.assertEqual(report.status, "contains_sensitive_data")
        self.assertGreaterEqual(report.finding_count, 2)
        self.assertNotIn("ops@example.com", serialized)
        self.assertNotIn("Secret-DS-001", serialized)
        self.assertTrue(payload["records"][0]["fingerprint"])

    def test_recursive_payload_sanitization(self):
        payload = {
            "company_email": "ops@example.com",
            "nested": {"api_secret": "Secret-GEMINI-001", "safe": "public fact"},
        }

        sanitized = sanitize_payload(payload)

        self.assertEqual(sanitized["company_email"], "<redacted:email>")
        self.assertEqual(sanitized["nested"]["api_secret"], "<redacted:api_secret>")
        self.assertEqual(sanitized["nested"]["safe"], "public fact")

    def test_customer_visible_gate_rejects_raw_sensitive_text(self):
        with self.assertRaises(ValueError):
            assert_customer_visible_text_is_sanitized("联系邮箱 ops@example.com")

    def test_customer_visible_gate_allows_redaction_markers(self):
        assert_customer_visible_text_is_sanitized("公司专用邮箱：<redacted:email>")
        assert_customer_visible_text_is_sanitized("API Key引用：<redacted:api_secret>")
        assert_customer_visible_text_is_sanitized("正式报告不输出具体手机号、邮箱或热线")
        assert_customer_visible_text_is_sanitized('{"outputs": ["secret_manifest"], "field": "api_secret"}')
        assert_customer_visible_text_is_sanitized('{"account_state": "logged_in_controlled_account"}')

    def test_cli_sanitize_secrets_writes_sanitized_text_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.txt"
            out_path = root / "sanitized.txt"
            manifest_path = root / "manifest.json"
            input_path.write_text("邮箱：ops@example.test\n手机号：13900001234\n", encoding="utf-8")

            stdout = StringIO()
            with redirect_stdout(stdout):
                code = geo_cli.main(
                    [
                        "sanitize-secrets",
                        "--input",
                        str(input_path),
                        "--out",
                        str(out_path),
                        "--manifest-out",
                        str(manifest_path),
                    ]
                )

            self.assertEqual(code, 0)
            self.assertNotIn("ops@example.test", out_path.read_text(encoding="utf-8"))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema_version"], "hedgehog.sensitive_data_report.v1")
            self.assertGreaterEqual(manifest["finding_count"], 2)

    def test_docx_extraction_preserves_table_cells_as_field_lines(self):
        document_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>账号表</w:t></w:r></w:p>
    <w:tbl>
      <w:tr>
        <w:tc><w:p><w:r><w:t>平台</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>账号/登录方式</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>API Key引用</w:t></w:r></w:p></w:tc>
      </w:tr>
      <w:tr>
        <w:tc><w:p><w:r><w:t>DeepSeek</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>ops@example.com</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>Secret-DS-001</w:t></w:r></w:p></w:tc>
      </w:tr>
    </w:tbl>
  </w:body>
</w:document>"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.docx"
            with zipfile.ZipFile(path, "w") as docx:
                docx.writestr("word/document.xml", document_xml)

            text = extract_docx_text(path)
            report = build_sensitive_data_report(text, source_ref="sample.docx")

        self.assertIn("DeepSeek | 账号/登录方式：ops@example.com", text)
        self.assertIn("DeepSeek | API Key引用：Secret-DS-001", text)
        self.assertGreaterEqual(report.finding_count, 2)
        self.assertNotIn("ops@example.com", report.sanitized_text)
        self.assertNotIn("Secret-DS-001", report.sanitized_text)


if __name__ == "__main__":
    unittest.main()
