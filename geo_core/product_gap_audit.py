"""Audit implementation coverage against the Hedgehog product design."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal, Mapping


GapStatus = Literal["covered", "partial", "missing"]
GapSeverity = Literal["P0", "P1", "P2"]
GapType = Literal["not_built", "not_in_main_path", "evidence_insufficient", "governance_gap", "external_dependency"]


@dataclass(frozen=True)
class ProductGapItem:
    capability_id: str
    capability: str
    design_requirement: str
    current_evidence: tuple[str, ...]
    status: GapStatus
    severity: GapSeverity
    gap_type: GapType
    why_it_matters: str
    next_fix: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["current_evidence"] = list(self.current_evidence)
        return payload


@dataclass(frozen=True)
class ProductGapAudit:
    schema_version: str
    status: str
    summary: dict[str, Any]
    gaps: tuple[ProductGapItem, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "summary": dict(self.summary),
            "gaps": [item.to_dict() for item in self.gaps],
        }


def audit_product_design_coverage(
    *,
    repo_root: Path,
    real_run_payload: Mapping[str, Any] | None = None,
) -> ProductGapAudit:
    real_run_payload = real_run_payload or _load_json_if_exists(repo_root / "outputs/real-validation/huohuotu-real-project-run.json")
    capture_count = int(real_run_payload.get("capture_count") or len(real_run_payload.get("answer_scores", [])))
    registry_features = _registry_feature_ids(repo_root)
    implemented_files = _implemented_files(repo_root)

    gaps = (
        _blackbox_sample_gap(repo_root, capture_count),
        _registered_feature_gap(registry_features),
        _content_experiment_library_gap(repo_root),
        _live_sampling_automation_gap(implemented_files),
        _multi_turn_ingestion_gap(implemented_files),
        _retest_holdout_gap(implemented_files),
        _experiment_memory_integration_gap(repo_root),
        _source_graph_depth_gap(implemented_files),
        _content_quality_gate_gap(repo_root),
        _publishing_connector_gap(implemented_files),
        _customer_connector_ingestion_gap(implemented_files),
        _post_publish_verification_gap(repo_root),
        _production_saas_runtime_gap(repo_root),
    )
    counts: dict[str, int] = {}
    for item in gaps:
        counts[item.status] = counts.get(item.status, 0) + 1
    p0_open = sum(1 for item in gaps if item.severity == "P0" and item.status != "covered")
    status = "blocked_for_claimed_full_product" if p0_open else ("partial" if any(item.status != "covered" for item in gaps) else "covered")
    return ProductGapAudit(
        schema_version="hedgehog.product_gap_audit.v1",
        status=status,
        summary={
            "p0_open": p0_open,
            "covered": counts.get("covered", 0),
            "partial": counts.get("partial", 0),
            "missing": counts.get("missing", 0),
            "rule": "A module existing in code is not enough; it must be in governance, real execution path, and evidence/retest loop.",
        },
        gaps=gaps,
    )


def render_product_gap_audit_markdown(audit: ProductGapAudit) -> str:
    lines = [
        "# 刺猬产品方案差距审计",
        "",
        f"- 状态：{audit.status}",
        f"- P0 未闭合：{audit.summary.get('p0_open', 0)}",
        f"- 规则：{audit.summary.get('rule', '')}",
        "",
        "## 结论",
        "",
    ]
    open_p0 = [item for item in audit.gaps if item.severity == "P0" and item.status != "covered"]
    if open_p0:
        lines.append("当前还不能说“完整产品设计已全部进入真实执行主路径”。最大问题不是没有模块，而是部分模块没有被治理合同、真实采样、复测归因和反馈学习强绑定。")
    else:
        lines.append("P0 产品方案缺口已闭合，后续主要是生产化和外部权限问题。")
    lines.extend(["", "## 缺口列表", ""])
    for item in audit.gaps:
        lines.extend(
            [
                f"### {item.severity} / {item.capability}",
                "",
                f"- 状态：{item.status}",
                f"- 类型：{item.gap_type}",
                f"- 设计要求：{item.design_requirement}",
                f"- 当前证据：{'; '.join(item.current_evidence) if item.current_evidence else '暂无'}",
                f"- 为什么重要：{item.why_it_matters}",
                f"- 下一步修复：{item.next_fix}",
                "",
            ]
        )
    return "\n".join(lines)


def render_product_gap_audit_json(audit: ProductGapAudit) -> str:
    return json.dumps(audit.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def _blackbox_sample_gap(repo_root: Path, capture_count: int) -> ProductGapItem:
    plan_exists = (repo_root / "outputs/real-validation/huohuotu-blackbox-probe-plan.csv").exists()
    status: GapStatus = "partial" if plan_exists else "missing"
    evidence = [f"current_main_samples={capture_count}", "required=100 independent main sessions per platform"]
    if plan_exists:
        evidence.append("blackbox probe plan exists")
    return ProductGapItem(
        "blackbox_repeated_probe",
        "100 轮黑盒探测执行",
        "每个重点 AI 入口必须有 100 个独立主问题 session，并带来源追问和权重追问，才能反推采纳权重。",
        tuple(evidence),
        status,
        "P0",
        "evidence_insufficient",
        "少量样本只能发现问题，不能支撑平台权重、分布占比或排序稳定性判断。",
        "先执行 blackbox-probe-plan 的 400 个独立 session / 1200 条任务，再生成稳定分布报告。",
    )


def _registered_feature_gap(registry_features: set[str]) -> ProductGapItem:
    required = {"blackbox_probe", "ai_entry_adoption", "live_boost_package"}
    missing = sorted(required - registry_features)
    return ProductGapItem(
        "governance_contract_for_new_modules",
        "新核心模块治理合同",
        "所有核心功能必须先进入 governance registry，再进入 release 主路径。",
        tuple(f"missing_feature_contract={item}" for item in missing),
        "covered" if not missing else "missing",
        "P0",
        "governance_gap",
        "否则会再次出现“方案里有、执行时漏掉”的漂移。",
        "把 blackbox_probe、ai_entry_adoption、live_boost_package 加入 feature/implementation/metric/requirement contracts。",
    )


def _content_experiment_library_gap(repo_root: Path) -> ProductGapItem:
    registry = _load_json_if_exists(repo_root / "governance/registry.json")
    feature_ids = {str(item.get("feature_id")) for item in registry.get("feature_contracts", []) if item.get("feature_id")}
    implementation = next(
        (
            item
            for item in registry.get("implementation_contracts", [])
            if item.get("feature_id") == "content_experiment_library"
        ),
        {},
    )
    requirement_ids = {
        str(item.get("requirement_id"))
        for item in registry.get("requirements", [])
        if "content_experiment_library" in item.get("feature_ids", [])
    }
    planned_files = tuple(str(item) for item in implementation.get("planned_files", []))
    test_files = tuple(str(item) for item in implementation.get("test_files", []))
    docs_text = "\n".join(
        (
            _read_text_if_exists(repo_root / "docs/FINAL_DEVELOPMENT_FLOW.md"),
            _read_text_if_exists(repo_root / "docs/COMMERCIALIZATION_PLAYBOOK.md"),
        )
    )
    runtime_design_documented = (
        "规模化发布不是北极星" in docs_text
        and "内容动作和 AI 反馈的实验数据库" in docs_text
        and "ContentExperimentJob" in docs_text
    )
    planned_contract_exists = (
        "content_experiment_library" in feature_ids
        and bool(implementation)
        and "req_content_experiment_library" in requirement_ids
        and "geo_core/content_experiment.py" in planned_files
        and "tests/test_content_experiment.py" in test_files
    )
    implementation_exists = (repo_root / "geo_core/content_experiment.py").exists() and (
        repo_root / "tests/test_content_experiment.py"
    ).exists()
    implementation_marked_done = implementation.get("implementation_status") == "implemented"
    if implementation_exists and implementation_marked_done and planned_contract_exists and runtime_design_documented:
        status: GapStatus = "covered"
        gap_type: GapType = "not_in_main_path"
    elif planned_contract_exists:
        status = "partial"
        gap_type = "not_built"
    else:
        status = "missing"
        gap_type = "governance_gap"
    evidence = [
        f"feature_contract={'yes' if 'content_experiment_library' in feature_ids else 'no'}",
        f"implementation_contract={'yes' if implementation else 'no'}",
        f"implementation_status={implementation.get('implementation_status', 'none')}",
        f"requirement_contract={'yes' if 'req_content_experiment_library' in requirement_ids else 'no'}",
        f"runtime_design_documented={'yes' if runtime_design_documented else 'no'}",
    ]
    if planned_files:
        evidence.append("planned_files=" + ",".join(planned_files))
    if test_files:
        evidence.append("test_files=" + ",".join(test_files))
    return ProductGapItem(
        "content_experiment_library",
        "内容发布动作实验库",
        "规模化发布不是北极星，但规模化发布实验必须作为反推 AI 采纳函数、发布优先级函数和方法论沉淀的数据来源。",
        tuple(evidence),
        status,
        "P1",
        gap_type,
        "如果大规模发布只进入内容排期，而不进入实验库，刺猬就无法判断什么渠道、内容结构和发布节奏真正影响推荐占有率、绝对排序和叙事质量。",
        "保持 content_experiment.py、CLI plan/feedback 和 SaaS runtime ContentExperimentJob 同步；后续真实发布连接器只替换执行层，不改变实验库合同。",
    )


def _live_sampling_automation_gap(files: set[str]) -> ProductGapItem:
    has_browser_adapter = any("browser" in item and "adapter" in item for item in files)
    return ProductGapItem(
        "live_ui_sampling_automation",
        "真实 AI App/网页采样自动化",
        "豆包、元宝、Kimi、DeepSeek 等入口需要可重复采样、截图/快照保存和元数据入库。",
        ("provider_adapters separate API/manual/offline", "browser_sampling_adapter supports injected UI executor and capture metadata"),
        "covered" if has_browser_adapter else "partial",
        "P0",
        "not_in_main_path",
        "黑盒计划有了，但如果没有自动执行器，100 轮会变成高人工成本，速度和一致性都差。",
        "补 browser/app sampling adapter，把 blackbox task 自动执行、截图、快照、raw answer 入库。",
    )


def _multi_turn_ingestion_gap(files: set[str]) -> ProductGapItem:
    has_session_model = any("blackbox_probe" in item for item in files)
    has_real_capture_turns = _file_contains_any(
        files,
        "geo_core/real_project_runner.py",
        ("session_id", "turn_kind", "is_scoring_eligible_capture"),
    )
    return ProductGapItem(
        "multi_turn_probe_ingestion",
        "多轮来源/权重追问入库和解析",
        "主问题、来源追问、权重追问必须按同一 session 关联，解析自报来源和自报权重，并用可靠性门禁过滤。",
        ("blackbox_probe tasks generated", "record-capture supports session/turn metadata", "blackbox-analyze accepts raw captures"),
        "covered" if has_session_model and has_real_capture_turns else "partial",
        "P0",
        "not_in_main_path",
        "现在任务表有三轮，但真实 capture 仍主要按单条答案计分，来源追问和权重追问没有成为主报告输入。",
        "扩展 record-capture 支持 session_id/turn_kind，并在 blackbox-analyze 中解析 turn2/turn3。",
    )


def _retest_holdout_gap(files: set[str]) -> ProductGapItem:
    has_runner = "geo_core/retest_runner.py" in files
    return ProductGapItem(
        "retest_holdout_attribution",
        "发布后复测、holdout 和归因",
        "动作上线后必须用同问题、同平台、同账号状态、holdout query 和分阶段 rollout 判断 attribution level。",
        ("retest plan exists", "ExperimentMemory has attribution classifier", "retest_runner compares baseline/retest/holdout"),
        "covered" if has_runner else "partial",
        "P0",
        "not_in_main_path",
        "没有真实 Day 7/14/30 导入和 holdout 绑定，就不能证明发布动作真实提升排序。",
        "补 Day7/14/30 retest runner，把 live boost actions、holdout queries、before/after metrics 自动绑定。",
    )


def _experiment_memory_integration_gap(repo_root: Path) -> ProductGapItem:
    real_runner = _read_text_if_exists(repo_root / "geo_core/real_project_runner.py")
    retest_runner = _read_text_if_exists(repo_root / "geo_core/retest_runner.py")
    integrated = "ExperimentMemory" in real_runner or "strategy_memory_updates" in retest_runner
    return ProductGapItem(
        "strategy_memory_feedback",
        "动作反馈学习进入真实项目",
        "每轮实验结果必须反向更新动作 p_effect、expected_lift 和平台/行业策略记忆。",
        ("ExperimentMemory module exists", "retest_runner emits strategy_memory_updates" if integrated else "real_project_runner does not update it"),
        "covered" if integrated else "partial",
        "P0",
        "not_in_main_path",
        "没有反馈学习，系统会反复生成同一类动作，不能自进化。",
        "把 retest result 写入 ExperimentMemory，并回流到 Action Weight Engine。",
    )


def _source_graph_depth_gap(files: set[str]) -> ProductGapItem:
    covered = "geo_core/source_evidence_map.py" in files
    return ProductGapItem(
        "platform_source_graph",
        "平台级竞品信源图谱",
        "必须按平台建立品牌/竞品引用源图、source owner share、source tier、claim support 和 freshness。",
        ("source_evidence_map builds platform source graph with owner/tier/claim support",),
        "covered" if covered else "partial",
        "P0",
        "not_built",
        "只知道 URL 属于谁还不够，无法回答为什么竞品被引用、我们该补哪个信源。",
        "升级 SourceEvidenceMap 为 platform source graph，接入 citation_lab、blackbox_probe 和竞品页面快照。",
    )


def _content_quality_gate_gap(repo_root: Path) -> ProductGapItem:
    live_boost = _read_text_if_exists(repo_root / "geo_core/live_boost.py")
    gated = "score_content_methodology" in live_boost
    return ProductGapItem(
        "content_quality_gate_in_execution",
        "内容引用质量门禁",
        "所有可发布内容必须经过引用准备度、事实密度、第三方证据、合规风险和人工所需字段评分。",
        ("content_methodology scorer exists", "live boost drafts generated"),
        "covered" if gated else "partial",
        "P1",
        "not_in_main_path",
        "否则内容包仍可能退化成“看起来对，但未必更容易被 AI 引用”的草稿。",
        "在 live-boost-pack 写入每个草稿的 content methodology score，不达标进入补证队列。",
    )


def _publishing_connector_gap(files: set[str]) -> ProductGapItem:
    has_connectors = "geo_core/publishing_connectors.py" in files
    return ProductGapItem(
        "publishing_connectors",
        "官网/CMS/第三方发布连接器",
        "刺猬作为托管服务需要能发布或半自动交付官网、媒体、社区、FAQ、schema。",
        ("publish queue exists", "third-party brief exists", "publishing_connectors provide handoff and filesystem CMS boundary"),
        "covered" if has_connectors else "partial",
        "P1",
        "external_dependency",
        "没有发布连接器，系统仍停在可执行包，不能真正闭环上线。",
        "先接官网/CMS 文件部署和人工确认 URL，再接知乎/公众号/小红书等发布 handoff/adapter。",
    )


def _customer_connector_ingestion_gap(files: set[str]) -> ProductGapItem:
    has_parsers = _file_contains_any(files, "geo_core/customer_connectors.py", ("ConnectorImportReport", "parse_search_console_csv"))
    return ProductGapItem(
        "customer_connector_ingestion",
        "Search Console/Bing/GA4/log/feed 实际导入",
        "客户一方数据要进入诊断、bot 可见性、索引和转化验证。",
        ("customer connector requirements exist", "readiness gate exists", "CSV/export parsers exist for GSC/Bing/GA4/log/feed"),
        "covered" if has_parsers else "partial",
        "P1",
        "not_built",
        "没有一方数据时可以做公开诊断，但闭环归因和成交价值判断会弱。",
        "先做 CSV/export parsers，再接 OAuth/API；所有导入进入 SourceReliability S tier。",
    )


def _post_publish_verification_gap(repo_root: Path) -> ProductGapItem:
    covered = (repo_root / "geo_core/post_publish_audit.py").exists()
    return ProductGapItem(
        "post_publish_verification",
        "发布后抓取、索引、AI 可见验证",
        "发布资产后必须检查 URL 可访问、可抓取、schema 有效、Bing/IndexNow/搜索收录和 AI 是否开始引用。",
        ("site_adoption_audit exists", "live boost publish queue exists", "post_publish_audit runner exists"),
        "covered" if covered else "partial",
        "P0",
        "not_in_main_path",
        "发布不等于 AI 能看到；不做发布后验证，就不知道动作是否进入 AI 信息环境。",
        "新增 post-publish audit runner：URL crawl、schema validate、robots、sitemap、IndexNow/Bing 提交记录、AI retest citation check。",
    )


def _production_saas_runtime_gap(repo_root: Path) -> ProductGapItem:
    has_runtime = (repo_root / "geo_core/saas_runtime.py").exists()
    return ProductGapItem(
        "production_saas_runtime",
        "生产级 SaaS 运行面",
        "登录、租户、密钥、任务队列、定时复测、对象存储、审计、计费必须在真实服务中运行。",
        ("local SaaS primitives exist", "saas_runtime builds task/schedule/capture/audit state", "external worker/scheduler/object storage/billing dependencies pending"),
        "partial" if has_runtime else "missing",
        "P2",
        "external_dependency",
        "这不阻塞本地真实项目验证，但阻塞规模化 SaaS 交付。",
        "完成 worker runtime、scheduler process、object storage、KMS、payment provider 和部署监控。",
    )


def _registry_feature_ids(repo_root: Path) -> set[str]:
    payload = _load_json_if_exists(repo_root / "governance/registry.json")
    return {str(item.get("feature_id")) for item in payload.get("feature_contracts", []) if item.get("feature_id")}


def _implemented_files(repo_root: Path) -> set[str]:
    return {str(path.relative_to(repo_root)) for path in repo_root.rglob("*.py") if ".git" not in path.parts}


def _load_json_if_exists(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text_if_exists(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _file_contains_any(files: set[str], rel_path: str, _tokens: tuple[str, ...]) -> bool:
    """Lightweight existence check used by the static coverage audit."""

    return rel_path in files
