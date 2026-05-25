#!/usr/bin/env python3
"""
GEO Product Governance Harness.

Validates that product requirements, feature contracts, metric contracts,
evidence rules, and review gates are traceable and complete.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    from governance.semantic_rules import check_semantic_rules
except ImportError:  # pragma: no cover - allows direct script execution from unusual cwd.
    from semantic_rules import check_semantic_rules


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REGISTRY = REPO_ROOT / "governance" / "registry.json"

REQUIRED_MODULES = {
    "ai_ranking_lab",
    "citation_lab",
    "narrative_quality_scorer",
    "source_evidence_map",
    "site_adoption_audit",
    "failure_diagnosis_engine",
    "action_weight_engine",
    "ai_native_surface_builder",
    "content_task_system",
    "experiment_memory",
}
DEFAULT_REQUIRED_RELEASE_MODULES = set(REQUIRED_MODULES)

REQUIRED_ATTRIBUTION_LEVELS = {"observed", "mechanism_supported", "causal_likely"}
ALLOWED_IMPLEMENTATION_STATUS = {"planned", "in_progress", "implemented", "blocked"}


class GovernanceChecker:
    def __init__(self, registry: dict[str, Any], enforce_implemented: bool = False) -> None:
        self.registry = registry
        self.enforce_implemented = enforce_implemented
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def require(self, condition: bool, message: str) -> None:
        if not condition:
            self.errors.append(message)

    def warn(self, condition: bool, message: str) -> None:
        if not condition:
            self.warnings.append(message)

    def check(self) -> None:
        self.check_top_level()
        self.check_north_star()
        self.check_metrics()
        self.check_evidence_contract()
        self.check_review_gates()
        self.check_features()
        self.check_implementation_contracts()
        self.check_requirements()
        self.check_coverage()
        self.check_drift_rules()
        self.check_semantic_gates()

    def check_top_level(self) -> None:
        required = {
            "north_star_metrics",
            "requirements",
            "feature_contracts",
            "implementation_contracts",
            "metric_contracts",
            "evidence_contract",
            "review_gates",
            "drift_rules",
        }
        for key in required:
            self.require(key in self.registry, f"missing top-level key: {key}")

    def check_north_star(self) -> None:
        metrics = self.registry.get("north_star_metrics", [])
        ids = {m.get("id") for m in metrics}
        expected = {
            "ai_recommendation_share_lift",
            "absolute_ai_rank_lift",
            "ai_narrative_quality_guardrail",
        }
        self.require(expected.issubset(ids), "north-star metrics must include recommendation, rank, and narrative guardrail")
        for metric in metrics:
            self.require(metric.get("definition"), f"north-star metric {metric.get('id')} missing definition")
            self.require(metric.get("owner"), f"north-star metric {metric.get('id')} missing owner")

    def check_metrics(self) -> None:
        metric_contracts = self.registry.get("metric_contracts", [])
        metric_ids = set()
        for metric in metric_contracts:
            metric_id = metric.get("metric_id")
            metric_ids.add(metric_id)
            self.require(metric_id, "metric contract missing metric_id")
            self.require(metric.get("definition"), f"metric {metric_id} missing definition")
            self.require(metric.get("formula"), f"metric {metric_id} missing formula")
            self.require(metric.get("input_data"), f"metric {metric_id} missing input_data")
            self.require(metric.get("confidence_method"), f"metric {metric_id} missing confidence_method")
            self.require(metric.get("exclusions") is not None, f"metric {metric_id} missing exclusions")
            self.require(metric.get("version"), f"metric {metric_id} missing version")

        required_metrics = {
            "recommendation_share",
            "absolute_rank",
            "narrative_quality",
            "citation_score",
            "action_priority",
            "diagnosis_confidence",
        }
        self.require(required_metrics.issubset(metric_ids), "missing required metric contracts")

    def check_evidence_contract(self) -> None:
        contract = self.registry.get("evidence_contract", {})
        types = set(contract.get("allowed_evidence_types", []))
        required_types = {
            "raw_answer",
            "citation",
            "crawl_result",
            "schema_check",
            "bot_log",
            "claim_match",
            "competitor_comparison",
            "sampling_run",
            "surface_asset",
            "content_artifact",
            "retest_result",
        }
        self.require(required_types.issubset(types), "evidence contract missing required evidence types")
        self.require(contract.get("must_have_for_deterministic_output"), "evidence contract missing deterministic-output rules")
        self.require(set(contract.get("attribution_levels", [])) == REQUIRED_ATTRIBUTION_LEVELS, "evidence contract attribution levels are incomplete")

    def check_review_gates(self) -> None:
        gates = self.registry.get("review_gates", [])
        gate_ids = {g.get("gate_id") for g in gates}
        required = {
            "north_star_alignment",
            "plan_traceability",
            "evidence_integrity",
            "metric_explainability",
            "test_coverage",
            "customer_language_safety",
        }
        self.require(required.issubset(gate_ids), "missing required review gates")
        for gate in gates:
            self.require(gate.get("questions"), f"gate {gate.get('gate_id')} missing questions")
            self.require(gate.get("failure_rule"), f"gate {gate.get('gate_id')} missing failure_rule")

    def check_features(self) -> None:
        metric_ids = {m.get("metric_id") for m in self.registry.get("metric_contracts", [])}
        evidence_types = set(self.registry.get("evidence_contract", {}).get("allowed_evidence_types", []))
        gate_ids = {g.get("gate_id") for g in self.registry.get("review_gates", [])}
        north_star_ids = {m.get("id") for m in self.registry.get("north_star_metrics", [])}

        for feature in self.registry.get("feature_contracts", []):
            feature_id = feature.get("feature_id")
            self.require(feature_id, "feature missing feature_id")
            self.require(feature.get("feature_name"), f"feature {feature_id} missing feature_name")
            self.require(feature.get("north_star_link"), f"feature {feature_id} missing north_star_link")
            self.require(set(feature.get("north_star_link", [])).issubset(north_star_ids), f"feature {feature_id} links unknown north-star metric")
            self.require(feature.get("problem"), f"feature {feature_id} missing problem")
            self.require(feature.get("inputs"), f"feature {feature_id} missing inputs")
            self.require(feature.get("outputs"), f"feature {feature_id} missing outputs")
            self.require(feature.get("evidence_required"), f"feature {feature_id} missing evidence_required")
            self.require(set(feature.get("evidence_required", [])).issubset(evidence_types), f"feature {feature_id} requires unknown evidence type")
            self.require(feature.get("metrics"), f"feature {feature_id} missing metrics")
            self.require(set(feature.get("metrics", [])).issubset(metric_ids), f"feature {feature_id} references unknown metric")
            self.require(feature.get("acceptance_criteria"), f"feature {feature_id} missing acceptance_criteria")
            self.require(feature.get("review_gates"), f"feature {feature_id} missing review_gates")
            self.require(set(feature.get("review_gates", [])).issubset(gate_ids), f"feature {feature_id} references unknown gate")

    def check_implementation_contracts(self) -> None:
        feature_ids = {f.get("feature_id") for f in self.registry.get("feature_contracts", [])}
        implementation_contracts = self.registry.get("implementation_contracts", [])
        implemented_feature_ids = {impl.get("feature_id") for impl in implementation_contracts}
        required_modules = set(self.registry.get("required_release_modules", DEFAULT_REQUIRED_RELEASE_MODULES))

        self.require(required_modules.issubset(implemented_feature_ids), "not all required release modules have implementation contracts")

        for impl in implementation_contracts:
            feature_id = impl.get("feature_id")
            status = impl.get("implementation_status")

            self.require(feature_id, "implementation contract missing feature_id")
            self.require(feature_id in feature_ids, f"implementation contract references unknown feature: {feature_id}")
            self.require(status in ALLOWED_IMPLEMENTATION_STATUS, f"implementation contract {feature_id} has invalid status: {status}")
            self.require(impl.get("release_phase"), f"implementation contract {feature_id} missing release_phase")
            release_required = impl.get("required_for_release")
            self.require(release_required is not None, f"implementation contract {feature_id} missing required_for_release")
            self.require(impl.get("planned_files"), f"implementation contract {feature_id} missing planned_files")
            self.require(impl.get("test_files"), f"implementation contract {feature_id} missing test_files")
            self.require(impl.get("test_plan"), f"implementation contract {feature_id} missing test_plan")
            self.require(impl.get("acceptance_gate"), f"implementation contract {feature_id} missing acceptance_gate")

            if status == "implemented":
                for rel_path in impl.get("planned_files", []):
                    self.require((REPO_ROOT / rel_path).exists(), f"implemented feature {feature_id} missing planned file: {rel_path}")
                for rel_path in impl.get("test_files", []):
                    self.require((REPO_ROOT / rel_path).exists(), f"implemented feature {feature_id} missing test file: {rel_path}")

            if self.enforce_implemented and release_required:
                self.require(status == "implemented", f"release feature {feature_id} must be implemented before release")

    def check_requirements(self) -> None:
        feature_ids = {f.get("feature_id") for f in self.registry.get("feature_contracts", [])}
        implementation_ids = {impl.get("feature_id") for impl in self.registry.get("implementation_contracts", [])}
        metric_ids = {m.get("metric_id") for m in self.registry.get("metric_contracts", [])}
        north_star_ids = {m.get("id") for m in self.registry.get("north_star_metrics", [])}

        for req in self.registry.get("requirements", []):
            req_id = req.get("requirement_id")
            self.require(req_id, "requirement missing requirement_id")
            self.require(req.get("name"), f"requirement {req_id} missing name")
            self.require(req.get("north_star_link"), f"requirement {req_id} missing north_star_link")
            self.require(set(req.get("north_star_link", [])).issubset(north_star_ids), f"requirement {req_id} links unknown north-star metric")
            self.require(req.get("feature_ids"), f"requirement {req_id} missing feature_ids")
            self.require(set(req.get("feature_ids", [])).issubset(feature_ids), f"requirement {req_id} references unknown feature")
            self.require(set(req.get("feature_ids", [])).issubset(implementation_ids), f"requirement {req_id} references feature without implementation contract")
            self.require(req.get("metric_ids"), f"requirement {req_id} missing metric_ids")
            self.require(set(req.get("metric_ids", [])).issubset(metric_ids), f"requirement {req_id} references unknown metric")
            self.require(req.get("evidence_required"), f"requirement {req_id} missing evidence_required")
            self.require(req.get("acceptance_criteria"), f"requirement {req_id} missing acceptance_criteria")
            self.require(req.get("status"), f"requirement {req_id} missing status")

    def check_coverage(self) -> None:
        feature_ids = {f.get("feature_id") for f in self.registry.get("feature_contracts", [])}
        required_modules = set(self.registry.get("required_release_modules", DEFAULT_REQUIRED_RELEASE_MODULES))
        self.require(required_modules.issubset(feature_ids), "not all required release modules have feature contracts")

        requirements = self.registry.get("requirements", [])
        feature_refs = {fid for req in requirements for fid in req.get("feature_ids", [])}
        untraced = feature_ids - feature_refs
        self.warn(not untraced, f"feature contracts not referenced by any requirement: {sorted(untraced)}")

    def check_drift_rules(self) -> None:
        rules = self.registry.get("drift_rules", [])
        rule_ids = {r.get("rule_id") for r in rules}
        required = {
            "no_content_volume_metric",
            "no_unbacked_diagnosis",
            "no_unversioned_metric",
            "no_causal_language_without_attribution",
            "no_feature_without_north_star",
        }
        self.require(required.issubset(rule_ids), "missing required drift rules")
        for rule in rules:
            self.require(rule.get("failure_message"), f"drift rule {rule.get('rule_id')} missing failure_message")

    def check_semantic_gates(self) -> None:
        for error in check_semantic_rules(self.registry, REPO_ROOT):
            self.errors.append(error)

    def summary(self) -> dict[str, Any]:
        return {
            "passed": not self.errors,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": self.errors,
            "warnings": self.warnings,
        }


def load_registry(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def print_human(summary: dict[str, Any]) -> None:
    print("GEO Product Governance Harness")
    print("=" * 60)
    if summary["errors"]:
        print("FAILED")
        for error in summary["errors"]:
            print(f"- ERROR: {error}")
    else:
        print("PASSED")

    if summary["warnings"]:
        for warning in summary["warnings"]:
            print(f"- WARNING: {warning}")

    print("=" * 60)
    print(f"Errors: {summary['error_count']}")
    print(f"Warnings: {summary['warning_count']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate GEO product governance contracts.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output.")
    parser.add_argument(
        "--enforce-implemented",
        action="store_true",
        help="Fail if release-required features are not marked implemented with files and tests present.",
    )
    args = parser.parse_args()

    try:
        registry = load_registry(args.registry)
    except FileNotFoundError:
        print(f"registry not found: {args.registry}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"registry is not valid JSON: {exc}", file=sys.stderr)
        return 1

    checker = GovernanceChecker(registry, enforce_implemented=args.enforce_implemented)
    checker.check()
    summary = checker.summary()

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print_human(summary)

    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
