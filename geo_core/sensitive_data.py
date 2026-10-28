"""Sensitive data detection, redaction, and local secret manifest helpers."""

from __future__ import annotations

import hashlib
import html
import json
import re
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping
from xml.etree import ElementTree

from .models import new_id, utc_now_iso
from .saas_production import fingerprint_secret, redact_secret


EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[-\s]?)?1[3-9]\d{9}(?!\d)|(?<!\d)\+?1[-\s]?\(?\d{3}\)?[-\s]?\d{3}[-\s]?\d{4}(?!\d)")
API_SECRET_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{8,}|Secret-[A-Za-z0-9_-]{3,}|[A-Za-z0-9_]*(?:API|KEY|TOKEN|SECRET)[A-Za-z0-9_]*[-_=:/][A-Za-z0-9_.:/-]{6,})\b",
    re.IGNORECASE,
)

SENSITIVE_FIELD_HINTS = (
    "邮箱",
    "email",
    "手机号",
    "phone",
    "手机验证码",
    "验证码",
    "2fa",
    "登录账号",
    "account",
    "登录方式",
    "密码",
    "password",
    "密钥",
    "api key",
    "secret",
    "token",
    "付款方式",
    "备用邮箱",
    "备用手机号",
)

STRICT_REDACTION_MARK = "<redacted:{kind}>"
REDACTION_MARK_RE = re.compile(r"<redacted:[a-z0-9_]+>")
WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


@dataclass(frozen=True)
class SensitiveFinding:
    finding_id: str
    kind: str
    redacted_value: str
    fingerprint: str
    line_index: int | None = None
    field_hint: str = ""
    storage_policy: str = "internal_secret_manifest_only"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class LocalSecretManifestRecord:
    field_path: str
    kind: str
    secret_ref: str
    redacted_value: str
    fingerprint: str
    storage_policy: str
    record_id: str = field(default_factory=lambda: new_id("local_secret"))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SensitiveDataReport:
    status: str
    finding_count: int
    records: tuple[LocalSecretManifestRecord, ...]
    sanitized_text: str
    created_at: str = field(default_factory=utc_now_iso)
    schema_version: str = "hedgehog.sensitive_data_report.v1"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "created_at": self.created_at,
            "finding_count": self.finding_count,
            "records": [item.to_dict() for item in self.records],
            "policy": {
                "customer_visible_outputs": "sanitized_text_only",
                "raw_values": "never_write_to_report_or_customer_visible_artifact",
                "production_storage": "external KMS/env secret reference plus fingerprint/redacted preview",
            },
        }


def build_sensitive_data_report(text: str, *, source_ref: str = "inline") -> SensitiveDataReport:
    findings = scan_text_for_sensitive_data(text)
    records = tuple(_record_from_finding(item, source_ref=source_ref) for item in findings)
    sanitized = redact_sensitive_text(text)
    return SensitiveDataReport(
        status="contains_sensitive_data" if findings else "clean",
        finding_count=len(findings),
        records=records,
        sanitized_text=sanitized,
    )


def scan_text_for_sensitive_data(text: str) -> tuple[SensitiveFinding, ...]:
    findings: list[SensitiveFinding] = []
    seen: set[tuple[str, str, int | None]] = set()
    lines = text.splitlines()
    for line_index, line in enumerate(lines, start=1):
        for kind, value, field_hint in _line_findings(line):
            key = (kind, value, line_index)
            if key in seen:
                continue
            seen.add(key)
            findings.append(_finding(kind, value, line_index=line_index, field_hint=field_hint))
    return tuple(findings)


def redact_sensitive_text(text: str) -> str:
    redacted_lines = []
    for line in text.splitlines():
        redacted_lines.append(_redact_line(line))
    return "\n".join(redacted_lines)


def sanitize_payload(value: Any) -> Any:
    if isinstance(value, str):
        return redact_sensitive_text(value)
    if isinstance(value, Mapping):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            if _is_sensitive_key(key_text) and _has_scalar_value(item):
                sanitized[key_text] = STRICT_REDACTION_MARK.format(kind=_kind_from_hint(key_text))
            else:
                sanitized[key_text] = sanitize_payload(item)
        return sanitized
    if isinstance(value, list):
        return [sanitize_payload(item) for item in value]
    if isinstance(value, tuple):
        return tuple(sanitize_payload(item) for item in value)
    return value


def assert_customer_visible_text_is_sanitized(text: str) -> None:
    findings = scan_text_for_sensitive_data(text)
    if findings:
        kinds = ", ".join(sorted({item.kind for item in findings}))
        raise ValueError(f"customer-visible text contains sensitive data: {kinds}")


def extract_docx_text(path: Path) -> str:
    """Extract visible text from a docx without adding a python-docx dependency."""

    paragraphs: list[str] = []
    with zipfile.ZipFile(path) as docx:
        names = [name for name in docx.namelist() if name.startswith("word/") and name.endswith(".xml")]
        for name in sorted(names):
            if not any(part in name for part in ("document.xml", "header", "footer")):
                continue
            root = ElementTree.fromstring(docx.read(name))
            paragraphs.extend(_word_xml_blocks(root))
    return "\n".join(part.strip() for part in paragraphs if part.strip())


def load_text_for_sensitive_scan(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return extract_docx_text(path)
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
    return path.read_text(encoding="utf-8")


def _line_findings(line: str) -> Iterable[tuple[str, str, str]]:
    scan_line = REDACTION_MARK_RE.sub("", line)
    for match in EMAIL_RE.finditer(scan_line):
        yield "email", match.group(0), "email"
    for match in PHONE_RE.finditer(scan_line):
        yield "phone", match.group(0), "phone"
    for match in API_SECRET_RE.finditer(scan_line):
        value = match.group(0)
        if not _is_schema_identifier(value):
            yield "api_secret", value, "api_secret"

    if _line_has_sensitive_hint(line):
        field_hint, value = _split_sensitive_line(line)
        if (
            field_hint
            and _line_has_sensitive_hint(field_hint)
            and not _is_non_secret_metadata_hint(field_hint)
            and value
            and not _is_redaction_marker(value)
        ):
            yield _kind_from_hint(field_hint), value, field_hint


def _word_xml_blocks(root: ElementTree.Element) -> list[str]:
    body = root.find(".//w:body", WORD_NS)
    children = list(body) if body is not None else list(root)
    blocks: list[str] = []
    for child in children:
        if child.tag.endswith("}p"):
            text = _paragraph_text(child)
            if text:
                blocks.append(text)
        elif child.tag.endswith("}tbl"):
            blocks.extend(_table_lines(child))
    return blocks


def _table_lines(table: ElementTree.Element) -> list[str]:
    rows: list[list[str]] = []
    for row in table.findall("./w:tr", WORD_NS):
        cells: list[str] = []
        for cell in row.findall("./w:tc", WORD_NS):
            cell_parts: list[str] = []
            for block in list(cell):
                if block.tag.endswith("}p"):
                    text = _paragraph_text(block)
                    if text:
                        cell_parts.append(text)
                elif block.tag.endswith("}tbl"):
                    nested = " / ".join(_table_lines(block))
                    if nested:
                        cell_parts.append(nested)
            cells.append(" ".join(cell_parts).strip())
        if any(cells):
            rows.append(cells)
    if len(rows) <= 1:
        return [" || ".join(row) for row in rows]

    headers = rows[0]
    lines: list[str] = []
    for row_index, row in enumerate(rows[1:], start=1):
        context = row[0] if row and row[0] else f"row-{row_index}"
        for cell_index, cell in enumerate(row):
            if not cell:
                continue
            header = headers[cell_index] if cell_index < len(headers) and headers[cell_index] else f"column-{cell_index + 1}"
            lines.append(f"{context} | {header}：{cell}")
    return lines


def _paragraph_text(paragraph: ElementTree.Element) -> str:
    pieces: list[str] = []
    for node in paragraph.iter():
        if node.tag.endswith("}t") and node.text:
            pieces.append(node.text)
        elif node.tag.endswith("}tab"):
            pieces.append("\t")
        elif node.tag.endswith("}br"):
            pieces.append("\n")
    return html.unescape("".join(pieces)).strip()


def _redact_line(line: str) -> str:
    if _line_has_sensitive_hint(line):
        field_hint, value = _split_sensitive_line(line)
        if value:
            prefix = line[: line.find(value)]
            return f"{prefix}{STRICT_REDACTION_MARK.format(kind=_kind_from_hint(field_hint))}"
    redacted = EMAIL_RE.sub(lambda match: _mask_email(match.group(0)), line)
    redacted = PHONE_RE.sub(lambda match: _mask_phone(match.group(0)), redacted)
    redacted = API_SECRET_RE.sub(lambda match: redact_secret(match.group(0)), redacted)
    return redacted


def _split_sensitive_line(line: str) -> tuple[str, str]:
    for separator in ("：", ":"):
        if separator in line:
            field_hint, value = line.split(separator, 1)
            return field_hint.strip(), value.strip()
    return "", ""


def _line_has_sensitive_hint(line: str) -> bool:
    lowered = line.lower()
    return any(hint in lowered for hint in SENSITIVE_FIELD_HINTS)


def _is_redaction_marker(value: str) -> bool:
    return bool(REDACTION_MARK_RE.fullmatch(value.strip()))


def _is_schema_identifier(value: str) -> bool:
    lowered = value.strip().lower()
    if re.fullmatch(r"[a-z_]*(api|key|token|secret)[a-z_]*", lowered) and not re.search(r"\d|[-=:/]", lowered):
        return True
    return lowered in {"secret_manifest", "secret_management", "api_secret", "secret_ref", "token_hash"}


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    if _is_non_secret_metadata_hint(lowered):
        return False
    return any(hint in lowered for hint in SENSITIVE_FIELD_HINTS)


def _is_non_secret_metadata_hint(hint: str) -> bool:
    normalized = re.sub(r"[^a-z0-9_\u4e00-\u9fff]+", "_", hint.lower()).strip("_")
    return normalized in {
        "account_state",
        "account_status",
        "account_label",
        "account_type",
        "账号状态",
        "登录态",
    }


def _kind_from_hint(hint: str) -> str:
    lowered = hint.lower()
    if "邮箱" in lowered or "email" in lowered:
        return "email"
    if "手机" in lowered or "phone" in lowered or "验证码" in lowered or "2fa" in lowered:
        return "phone_or_2fa"
    if "密码" in lowered or "password" in lowered:
        return "password_or_secret_location"
    if "api" in lowered or "secret" in lowered or "token" in lowered or "密钥" in lowered:
        return "api_secret"
    if "付款" in lowered:
        return "payment_method"
    if "账号" in lowered:
        return "account_identifier"
    return "sensitive_field"


def _finding(kind: str, value: str, *, line_index: int | None, field_hint: str) -> SensitiveFinding:
    return SensitiveFinding(
        finding_id=new_id("finding"),
        kind=kind,
        redacted_value=_redacted_by_kind(kind, value),
        fingerprint=fingerprint_secret(value),
        line_index=line_index,
        field_hint=field_hint,
    )


def _record_from_finding(finding: SensitiveFinding, *, source_ref: str) -> LocalSecretManifestRecord:
    line_ref = f"line-{finding.line_index}" if finding.line_index else "unknown-line"
    return LocalSecretManifestRecord(
        field_path=f"{source_ref}#{line_ref}:{finding.field_hint or finding.kind}",
        kind=finding.kind,
        secret_ref=f"local-intake://{source_ref}/{finding.finding_id}",
        redacted_value=finding.redacted_value,
        fingerprint=finding.fingerprint,
        storage_policy=finding.storage_policy,
    )


def _redacted_by_kind(kind: str, value: str) -> str:
    if kind == "email":
        return _mask_email(value)
    if kind in {"phone", "phone_or_2fa"}:
        return _mask_phone(value)
    return redact_secret(value)


def _mask_email(value: str) -> str:
    local, _, domain = value.partition("@")
    if not domain:
        return redact_secret(value)
    visible = local[:2] if len(local) > 2 else local[:1]
    return f"{visible}***@{domain}"


def _mask_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if len(digits) <= 6:
        return "*" * len(value)
    return f"{digits[:3]}****{digits[-4:]}"


def _has_scalar_value(value: Any) -> bool:
    return isinstance(value, (str, int, float, bool)) or value is None
