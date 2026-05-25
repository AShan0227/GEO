"""Internal AI platform account references without plaintext persistence."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Mapping

from .models import new_id, utc_now_iso
from .saas_production import fingerprint_secret, redact_secret
from .sensitive_data import redact_sensitive_text, scan_text_for_sensitive_data


@dataclass(frozen=True)
class AIAccountSecretRef:
    platform_id: str
    account_slot: str
    secret_kind: str
    secret_ref: str
    redacted_value: str
    fingerprint: str
    storage_policy: str = "internal_secret_manifest_only_pending_kms"
    record_id: str = field(default_factory=lambda: new_id("ai_account_secret"))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AIAccountSecretManifest:
    brand_id: str
    records: tuple[AIAccountSecretRef, ...]
    schema_version: str = "hedgehog.ai_account_secret_manifest.v1"
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "created_at": self.created_at,
            "brand_id": self.brand_id,
            "record_count": len(self.records),
            "records": [item.to_dict() for item in self.records],
            "policy": {
                "plaintext": "never_persist",
                "customer_visible_outputs": "forbidden",
                "production_target": "KMS_or_password_manager_reference_only",
            },
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def build_ai_account_secret_manifest(
    *,
    brand_id: str,
    platform_accounts: Mapping[str, Any],
    source_ref: str = "operator_intake",
) -> AIAccountSecretManifest:
    records: list[AIAccountSecretRef] = []
    for platform_id, raw_values in platform_accounts.items():
        for index, raw_value in enumerate(_flatten_account_values(raw_values), start=1):
            if not raw_value:
                continue
            secret_kind = _infer_secret_kind(raw_value)
            account_slot = "primary" if index == 1 else f"backup_{index - 1}"
            records.append(
                AIAccountSecretRef(
                    platform_id=_slug(platform_id),
                    account_slot=account_slot,
                    secret_kind=secret_kind,
                    secret_ref=f"local-intake://{brand_id}/{source_ref}/ai-entry/{_slug(platform_id)}/{account_slot}",
                    redacted_value=_redacted_preview(raw_value),
                    fingerprint=fingerprint_secret(raw_value),
                )
            )
    return AIAccountSecretManifest(brand_id=brand_id, records=tuple(records))


def _flatten_account_values(value: Any) -> Iterable[str]:
    if value is None:
        return ()
    if isinstance(value, str):
        parts = [part.strip() for part in value.replace("，", "/").split("/")]
        return tuple(part for part in parts if part)
    if isinstance(value, Mapping):
        return tuple(str(item).strip() for item in value.values() if str(item).strip())
    if isinstance(value, (list, tuple, set)):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return (str(value).strip(),)


def _infer_secret_kind(value: str) -> str:
    kinds = {item.kind for item in scan_text_for_sensitive_data(value)}
    if "email" in kinds:
        return "login_email"
    if "phone" in kinds or "phone_or_2fa" in kinds:
        return "login_phone"
    if "api_secret" in kinds:
        return "api_secret"
    return "account_identifier"


def _redacted_preview(value: str) -> str:
    redacted = redact_sensitive_text(value)
    return redacted if redacted != value else redact_secret(value)


def _slug(value: str) -> str:
    normalized = value.strip().lower()
    aliases = {
        "perplexity": "perplexity",
        "元宝": "yuanbao",
        "腾讯元宝": "yuanbao",
    }
    return aliases.get(normalized, normalized.replace(" ", "_"))
