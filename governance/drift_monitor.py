#!/usr/bin/env python3
"""Product drift monitor for the GEO final plan."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REGISTRY = REPO_ROOT / "governance" / "registry.json"


CoverageStatus = Literal["implemented", "partial", "missing", "blocked_external"]


@dataclass(frozen=True)
class CapabilitySpec:
    capability_id: str
    name: str
    plan_section: str
    required_features: tuple[str, ...]
    expected_files: tuple[str, ...]
    expected_tests: tuple[str, ...]
    external_dependency: bool = False


@dataclass(frozen=True)
class CapabilityCoverage:
    capability_id: str
    name: str
    plan_section: str
    status: CoverageStatus
    feature_coverage: dict[str, bool]
    file_coverage: dict[str, bool]
    test_coverage: dict[str, bool]
    missing_features: tuple[str, ...] = ()
    missing_files: tuple[str, ...] = ()
    missing_tests: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProductDriftReport:
    status: Literal["pass", "attention_required"]
    coverage_ratio: float
    implemented_count: int
    partial_count: int
    missing_count: int
    blocked_external_count: int
    capabilities: tuple[CapabilityCoverage, ...]
    recommendations: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "coverage_ratio": self.coverage_ratio,
            "implemented_count": self.implemented_count,
            "partial_count": self.partial_count,
            "missing_count": self.missing_count,
            "blocked_external_count": self.blocked_external_count,
            "capabilities": [
                {
                    "capability_id": item.capability_id,
                    "name": item.name,
                    "plan_section": item.plan_section,
                    "status": item.status,
                    "feature_coverage": item.feature_coverage,
                    "file_coverage": item.file_coverage,
                    "test_coverage": item.test_coverage,
                    "missing_features": list(item.missing_features),
                    "missing_files": list(item.missing_files),
                    "missing_tests": list(item.missing_tests),
                }
                for item in self.capabilities
            ],
            "recommendations": list(self.recommendations),
        }


FINAL_PLAN_CAPABILITIES: tuple[CapabilitySpec, ...] = (
    CapabilitySpec(
        "product_identity_hedgehog",
        "产品品牌：刺猬 / Hedgehog",
        "产品命名",
        ("product_identity_hedgehog",),
        ("geo_core/product_identity.py",),
        ("tests/test_sensitive_data.py",),
    ),
    CapabilitySpec(
        "sensitive_data_hygiene",
        "敏感信息脱敏和本地密钥清单",
        "安全与客户可见边界",
        ("sensitive_data_hygiene", "production_saas_infrastructure"),
        ("geo_core/sensitive_data.py", "geo_core/saas_production.py"),
        ("tests/test_sensitive_data.py", "tests/test_saas_production.py"),
    ),
    CapabilitySpec(
        "north_star_measurement",
        "AI 推荐占有率和绝对排序测量",
        "2 / 10.1",
        ("ai_ranking_lab", "brand_score_engine"),
        ("geo_core/ranking_lab.py", "geo_core/brand_score.py"),
        ("tests/test_ranking_lab.py", "tests/test_brand_score.py"),
    ),
    CapabilitySpec(
        "query_priority",
        "品效合一问题优先级",
        "3",
        ("query_strategy",),
        ("geo_core/query_strategy.py",),
        ("tests/test_query_strategy.py",),
    ),
    CapabilitySpec(
        "citation_lab",
        "Citation Lab 引用源反向实验",
        "4",
        ("citation_lab", "source_evidence_map", "platform_preference_learning"),
        ("geo_core/citation_lab.py", "geo_core/source_evidence_map.py", "geo_core/platform_preference.py"),
        ("tests/test_citation_lab.py", "tests/test_source_evidence_map.py", "tests/test_platform_preference.py"),
    ),
    CapabilitySpec(
        "narrative_quality",
        "AI 描述质量和美誉度",
        "5",
        ("narrative_quality_scorer",),
        ("geo_core/narrative_quality.py",),
        ("tests/test_narrative_quality.py",),
    ),
    CapabilitySpec(
        "failure_diagnosis",
        "证据化失败诊断",
        "6",
        ("failure_diagnosis_engine",),
        ("geo_core/failure_diagnosis.py",),
        ("tests/test_failure_diagnosis.py",),
    ),
    CapabilitySpec(
        "action_weighting",
        "细颗粒动作权重引擎",
        "7",
        ("action_weight_engine", "action_catalog"),
        ("geo_core/action_weight_engine.py", "geo_core/action_catalog.py"),
        ("tests/test_action_weight_engine.py", "tests/test_action_catalog.py"),
    ),
    CapabilitySpec(
        "ai_native_surface",
        "AI Native Surface",
        "8",
        ("ai_native_surface_builder",),
        ("geo_core/ai_native_surface.py",),
        ("tests/test_ai_native_surface.py",),
    ),
    CapabilitySpec(
        "content_methodology",
        "AI 引用内容方法论",
        "9",
        ("content_task_system", "content_methodology"),
        ("geo_core/content_task_system.py", "geo_core/content_methodology.py"),
        ("tests/test_content_task_system.py", "tests/test_content_methodology.py"),
    ),
    CapabilitySpec(
        "experiment_memory",
        "复测归因和策略记忆",
        "11 / 14.6",
        ("experiment_memory",),
        ("geo_core/experiment_memory.py",),
        ("tests/test_experiment_memory.py",),
    ),
    CapabilitySpec(
        "systematic_evaluation_loop",
        "系统评估、黑盒反推和提速迭代机制",
        "评估机制 / 真实执行路线",
        ("systematic_evaluation_loop", "brand_score_engine", "query_strategy"),
        ("geo_core/evaluation_system.py", "geo_core/brand_score.py", "geo_core/query_strategy.py"),
        ("tests/test_evaluation_system.py", "tests/test_brand_score.py", "tests/test_query_strategy.py"),
    ),
    CapabilitySpec(
        "execution_service",
        "托管式执行闭环",
        "1 / 12",
        ("saas_repository", "saas_web_console", "execution_planner"),
        ("geo_core/saas_repository.py", "geo_saas_app.py", "geo_core/execution_planner.py"),
        ("tests/test_saas_repository.py", "tests/test_saas_app.py", "tests/test_execution_planner.py"),
    ),
    CapabilitySpec(
        "auto_execution_engine",
        "自动修信息环境执行引擎",
        "执行层能力 / Human-in-the-loop",
        ("auto_execution_engine", "ai_native_surface_builder", "action_catalog"),
        ("geo_core/auto_execution_engine.py", "geo_core/ai_native_surface.py", "geo_core/action_catalog.py"),
        ("tests/test_auto_execution_engine.py", "tests/test_ai_native_surface.py", "tests/test_action_catalog.py"),
    ),
    CapabilitySpec(
        "customer_project_sop",
        "客户项目 SOP 和交付门禁",
        "客户项目 SOP",
        ("customer_project_sop", "customer_intake", "execution_planner"),
        ("geo_core/customer_sop.py", "geo_core/customer_intake.py", "geo_core/execution_planner.py"),
        ("tests/test_customer_sop.py", "tests/test_customer_intake.py", "tests/test_execution_planner.py"),
    ),
    CapabilitySpec(
        "sampling_intelligence_system",
        "稳定采样情报系统",
        "采样情报系统",
        ("sampling_intelligence", "source_reliability", "ai_source_interrogation"),
        ("geo_core/sampling_intelligence.py", "geo_core/source_reliability.py", "geo_core/ai_source_interrogation.py"),
        ("tests/test_sampling_intelligence.py", "tests/test_source_reliability.py", "tests/test_ai_source_interrogation.py"),
    ),
    CapabilitySpec(
        "research_collector_free_first",
        "GPT CLI + 免费搜索 + 网页/App 采样 + 人工兜底",
        "采样情报系统 / 真实 AI 入口采样",
        ("research_collector_free_first", "sampling_intelligence", "ai_entry_access"),
        ("geo_core/research_collector.py", "geo_core/sampling_intelligence.py", "geo_core/ai_entry_access.py"),
        ("tests/test_research_collector.py", "tests/test_sampling_intelligence.py", "tests/test_ai_entry_access.py"),
    ),
    CapabilitySpec(
        "free_public_data_sources",
        "免费/公开数据源策略",
        "搜索和公开数据源",
        ("free_public_data_sources",),
        ("geo_core/free_data_sources.py",),
        ("tests/test_free_data_sources.py",),
    ),
    CapabilitySpec(
        "customer_connector_readiness",
        "客户一方连接器和闭环验证",
        "客户权限闭环",
        ("customer_connectors",),
        ("geo_core/customer_connectors.py",),
        ("tests/test_customer_connectors.py",),
    ),
    CapabilitySpec(
        "ai_entry_access",
        "真实 AI 入口账号/API/人工采样",
        "真实 AI 入口采样",
        ("ai_entry_access",),
        ("geo_core/ai_entry_access.py",),
        ("tests/test_ai_entry_access.py",),
    ),
    CapabilitySpec(
        "production_saas_infrastructure",
        "生产级 SaaS 工程底座",
        "生产级 SaaS",
        ("production_saas_infrastructure", "saas_repository", "saas_web_console"),
        ("geo_core/saas_production.py", "geo_core/saas_repository.py", "geo_saas_app.py"),
        ("tests/test_saas_production.py", "tests/test_saas_repository.py", "tests/test_saas_app.py"),
    ),
    CapabilitySpec(
        "simulation_harness_100_rounds",
        "100 轮模拟用户/监督/评审/复盘机制",
        "仿真验收机制",
        ("simulation_harness_100_rounds",),
        ("geo_core/simulation_harness.py",),
        ("tests/test_simulation_harness.py",),
    ),
    CapabilitySpec(
        "engineering_validation_300_tasks",
        "300 条工程验证、benchmark 对齐和开源源码对比",
        "工程化验收机制",
        ("engineering_validation_300_tasks",),
        ("geo_core/engineering_validation.py",),
        ("tests/test_engineering_validation.py",),
    ),
    CapabilitySpec(
        "iteration_stress_1000_rounds",
        "1000 轮分批迭代压力验收",
        "工程化压力验收机制",
        ("iteration_stress_1000_rounds",),
        ("geo_core/engineering_validation.py",),
        ("tests/test_engineering_validation.py",),
    ),
    CapabilitySpec(
        "pre_real_stress_500_rounds",
        "500 轮预真实验证压力验收",
        "真实验证前工程验收",
        ("pre_real_stress_500_rounds", "iteration_stress_1000_rounds"),
        ("geo_core/engineering_validation.py", "geo_cli.py"),
        ("tests/test_cli.py", "tests/test_engineering_validation.py"),
    ),
    CapabilitySpec(
        "real_validation_readiness",
        "真实品牌信息接入前置校验",
        "真实验证前工程验收",
        ("real_validation_readiness", "customer_intake", "ai_entry_access"),
        ("geo_core/real_validation_readiness.py", "geo_core/customer_intake.py", "geo_core/ai_entry_access.py"),
        ("tests/test_real_validation_readiness.py", "tests/test_customer_intake.py", "tests/test_ai_entry_access.py"),
    ),
    CapabilitySpec(
        "real_provider_sampling",
        "真实 AI 入口采样",
        "10.1 / 14.2",
        ("provider_adapter_layer", "sampling_orchestrator"),
        ("geo_core/provider_adapters.py", "geo_core/sampling_orchestrator.py"),
        ("tests/test_provider_adapters.py", "tests/test_sampling_orchestrator.py"),
        external_dependency=True,
    ),
    CapabilitySpec(
        "governance_harness",
        "开发自检和漂移监控",
        "开发自检机制",
        ("governance_harness", "drift_monitor"),
        ("governance/check_governance.py", "governance/drift_monitor.py"),
        ("tests/test_governance_drift.py",),
    ),
)


def assess_plan_coverage(
    registry: dict[str, Any],
    *,
    repo_root: Path = REPO_ROOT,
    capability_specs: tuple[CapabilitySpec, ...] = FINAL_PLAN_CAPABILITIES,
) -> ProductDriftReport:
    feature_ids = {feature.get("feature_id") for feature in registry.get("feature_contracts", [])}
    implemented_ids = {
        impl.get("feature_id")
        for impl in registry.get("implementation_contracts", [])
        if impl.get("implementation_status") == "implemented"
    }

    coverages: list[CapabilityCoverage] = []
    for spec in capability_specs:
        feature_coverage = {feature_id: feature_id in feature_ids and feature_id in implemented_ids for feature_id in spec.required_features}
        file_coverage = {path: (repo_root / path).exists() for path in spec.expected_files}
        test_coverage = {path: (repo_root / path).exists() for path in spec.expected_tests}
        missing_features = tuple(key for key, exists in feature_coverage.items() if not exists)
        missing_files = tuple(key for key, exists in file_coverage.items() if not exists)
        missing_tests = tuple(key for key, exists in test_coverage.items() if not exists)
        status = _status_for(spec, missing_features, missing_files, missing_tests)
        coverages.append(
            CapabilityCoverage(
                capability_id=spec.capability_id,
                name=spec.name,
                plan_section=spec.plan_section,
                status=status,
                feature_coverage=feature_coverage,
                file_coverage=file_coverage,
                test_coverage=test_coverage,
                missing_features=missing_features,
                missing_files=missing_files,
                missing_tests=missing_tests,
            )
        )

    implemented_count = sum(1 for item in coverages if item.status == "implemented")
    partial_count = sum(1 for item in coverages if item.status == "partial")
    missing_count = sum(1 for item in coverages if item.status == "missing")
    blocked_count = sum(1 for item in coverages if item.status == "blocked_external")
    local_total = max(len(coverages) - blocked_count, 1)
    coverage_ratio = implemented_count / local_total
    recommendations = tuple(_recommendation(item) for item in coverages if item.status in {"partial", "missing"})
    return ProductDriftReport(
        status="pass" if not missing_count and not partial_count else "attention_required",
        coverage_ratio=coverage_ratio,
        implemented_count=implemented_count,
        partial_count=partial_count,
        missing_count=missing_count,
        blocked_external_count=blocked_count,
        capabilities=tuple(coverages),
        recommendations=recommendations,
    )


def _status_for(
    spec: CapabilitySpec,
    missing_features: tuple[str, ...],
    missing_files: tuple[str, ...],
    missing_tests: tuple[str, ...],
) -> CoverageStatus:
    if spec.external_dependency:
        return "blocked_external"
    if not missing_features and not missing_files and not missing_tests:
        return "implemented"
    if len(missing_features) == len(spec.required_features) and len(missing_files) == len(spec.expected_files):
        return "missing"
    return "partial"


def _recommendation(item: CapabilityCoverage) -> str:
    missing = [*item.missing_features, *item.missing_files, *item.missing_tests]
    return f"{item.name}: 补齐 {', '.join(missing)}"


def load_registry(path: Path = DEFAULT_REGISTRY) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a GEO product drift report.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    report = assess_plan_coverage(load_registry(args.registry))
    payload = report.to_dict()
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"GEO Product Drift Report: {payload['status']}")
        print(f"Coverage: {payload['coverage_ratio']:.0%}")
        for recommendation in payload["recommendations"]:
            print(f"- {recommendation}")
    return 0 if report.status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
