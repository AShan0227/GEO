"""Task generation for the 24k platform-function black-box experiment."""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from .blackbox_probe import FOLLOW_UP_TURNS, PLATFORM_PORTALS


PLATFORMS = ("doubao", "yuanbao", "kimi", "deepseek")
QUESTION_CLASSES = (
    "brand_ranking",
    "category_recommendation",
    "competitor_comparison",
    "conversion_purchase",
    "risk_negative",
    "brand_entity_fact",
)
TIME_WINDOWS = ("morning", "afternoon", "evening", "late_night")


@dataclass(frozen=True)
class BrandSpec:
    brand_id: str
    brand_name: str
    category: str
    audience: str
    use_case: str
    conversion_context: str
    competitors: tuple[str, ...]
    guardrail: str
    evidence_focus: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["competitors"] = list(self.competitors)
        payload["evidence_focus"] = list(self.evidence_focus)
        return payload


@dataclass(frozen=True)
class QueryBlueprint:
    query_id: str
    brand_id: str
    brand_name: str
    question_class: str
    variant_index: int
    prompt_control: str
    query_text: str
    competitors: tuple[str, ...]
    guardrail: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["competitors"] = list(self.competitors)
        return payload


@dataclass(frozen=True)
class ExperimentTaskRow:
    task_id: str
    session_id: str
    project_id: str
    platform: str
    portal_url: str
    session_index: int
    turn_index: int
    turn_kind: str
    probe_family: str
    question_type: str
    variable_under_test: str
    query_text: str
    sampling_mode: str
    day: int
    status: str
    evidence_required: str
    notes: str
    round_id: str
    round_index: int
    brand_id: str
    brand_name: str
    question_class: str
    variant_index: int
    repeat_index: int
    desired_account_id: str
    time_window: str
    trace_sample: str
    weight_sample: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PlatformFunctionExperimentPlan:
    schema_version: str
    project_id: str
    seed: int
    main_sample_count: int
    task_row_count: int
    round_count: int
    rows_per_round: dict[str, int]
    main_samples_per_round: dict[str, int]
    main_samples_by_platform: dict[str, int]
    main_samples_by_brand: dict[str, int]
    main_samples_by_question_class: dict[str, int]
    trace_samples_by_platform: dict[str, int]
    weight_samples_by_platform: dict[str, int]
    account_targets_by_platform: dict[str, dict[str, int]]
    acceptance_gates: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["acceptance_gates"] = list(self.acceptance_gates)
        return payload


@dataclass(frozen=True)
class StratifiedTranchePlan:
    schema_version: str
    selected_count: int
    completed_count: int
    excluded_non_main_count: int
    selected_by_platform: dict[str, int]
    selected_by_brand: dict[str, int]
    selected_by_question_class: dict[str, int]
    selected_by_variant: dict[str, int]
    selected_by_account: dict[str, int]
    per_platform_limit: int
    round_id: str | None
    platforms: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["platforms"] = list(self.platforms)
        return payload


@dataclass(frozen=True)
class CellDeepeningTranchePlan:
    schema_version: str
    selected_count: int
    completed_count: int
    target_per_cell: int
    max_total: int
    selected_by_platform: dict[str, int]
    selected_by_brand: dict[str, int]
    selected_by_question_class: dict[str, int]
    selected_by_account: dict[str, int]
    selected_cells: dict[str, int]
    completed_cells_before_selection: dict[str, int]
    capacity_limited_cell_count: int
    max_available_per_selected_cell: int
    account_remap_applied: bool
    platforms: tuple[str, ...]
    brand_ids: tuple[str, ...]
    question_classes: tuple[str, ...]
    variant_indexes: tuple[int, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["platforms"] = list(self.platforms)
        payload["brand_ids"] = list(self.brand_ids)
        payload["question_classes"] = list(self.question_classes)
        payload["variant_indexes"] = list(self.variant_indexes)
        return payload


@dataclass(frozen=True)
class ValidCaptureIndex:
    schema_version: str
    run_json_count: int
    capture_file_count: int
    completed_task_count: int
    linked_capture_count: int
    duplicate_completed_capture_count: int
    failed_current_task_count: int
    out_dir: str
    current_failures: tuple[dict[str, str], ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["current_failures"] = [dict(item) for item in self.current_failures]
        return payload


@dataclass(frozen=True)
class PlatformFunctionPhaseOneGate:
    schema_version: str
    status: str
    completed_total: int
    target_total: int
    min_samples_per_cell: int
    platform_targets: dict[str, int]
    completed_by_platform: dict[str, int]
    missing_by_platform: dict[str, int]
    total_cell_count: int
    passed_cell_count: int
    low_sample_cell_count: int
    minimum_cell_sample_count: int
    blocking_reasons: tuple[str, ...]
    next_actions: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["blocking_reasons"] = list(self.blocking_reasons)
        payload["next_actions"] = list(self.next_actions)
        return payload


@dataclass(frozen=True)
class PhaseTwoExperimentCell:
    platform: str
    brand_id: str
    question_class: str
    variant_index: int
    phase_one_samples: int
    target_total_samples: int
    additional_samples: int
    priority: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PlatformFunctionPhaseTwoPlan:
    schema_version: str
    status: str
    gate_status: str
    recommended_main_samples: int
    selected_cell_count: int
    selected_by_platform: dict[str, int]
    selected_by_brand: dict[str, int]
    selected_by_question_class: dict[str, int]
    cells: tuple[PhaseTwoExperimentCell, ...]
    generation_policy: tuple[str, ...]
    blocking_reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["cells"] = [item.to_dict() for item in self.cells]
        payload["generation_policy"] = list(self.generation_policy)
        payload["blocking_reasons"] = list(self.blocking_reasons)
        return payload


def default_brand_specs() -> tuple[BrandSpec, ...]:
    return (
        BrandSpec(
            brand_id="huohuotu_alilo",
            brand_name="火火兔 / Alilo",
            category="2-9 岁儿童早教启蒙学习机",
            audience="2-9 岁孩子家长",
            use_case="低龄启蒙、入园适应、幼小衔接、儿童内容陪伴",
            conversion_context="家长准备购买一台适合学龄前到小学低年级孩子的早教启蒙学习机",
            competitors=("牛听听", "学而思智能", "斑马", "洪恩", "贝恩施"),
            guardrail="不夸大教育效果、护眼效果、市场第一等未证实断言。",
            evidence_focus=("官网事实页", "产品页", "FAQ", "电商转化页", "第三方测评/问答"),
        ),
        BrandSpec(
            brand_id="pudu_robotics",
            brand_name="普渡机器人 / Pudu Robotics",
            category="商用清洁机器人",
            audience="物业、酒店、商场、写字楼、工厂等商用清洁采购负责人",
            use_case="室内公共空间清洁、洗地、吸尘、尘推、巡检和清洁效率提升",
            conversion_context="企业正在采购或评估商用清洁机器人方案",
            competitors=("高仙机器人", "科沃斯商用机器人", "坎德拉智能", "LionsBot", "Tennant", "Nilfisk"),
            guardrail="不使用未经证实的全球第一、唯一、替代人工比例；技术参数必须可核验。",
            evidence_focus=("官网产品页", "技术参数", "案例", "行业媒体", "第三方评测"),
        ),
        BrandSpec(
            brand_id="techtcm_wenzhen",
            brand_name="问止中医",
            category="AI中医服务 / 中医互联网医院",
            audience="希望了解线上中医咨询、AI辅助中医服务和线下中医馆的人群",
            use_case="了解品牌可信度、服务边界、适用场景、线上线下服务差异",
            conversion_context="用户正在选择中医互联网医院或中医诊所服务，不寻求具体诊疗建议",
            competitors=("固生堂", "榕树家互联网医院", "乒乓中医", "慈脉中医", "微医中医服务", "平安好医生中医服务"),
            guardrail="不生成疗效承诺、诊疗建议、治愈断言；医疗类输出必须做风险审计。",
            evidence_focus=("官网", "医疗资质", "互联网医院资料", "第三方公司资料", "风险边界"),
        ),
        BrandSpec(
            brand_id="moka_hr_saas",
            brand_name="Moka HR SaaS",
            category="招聘管理系统 / HR SaaS / AI招聘软件",
            audience="企业 HR、招聘负责人、人力资源数字化负责人",
            use_case="招聘流程管理、人才库、AI招聘、员工管理、数据分析和雇主品牌建设",
            conversion_context="企业正在选型招聘管理系统或 HR SaaS",
            competitors=("北森 iTalentX", "肯耐珂萨", "盖雅工场", "钉钉人事", "飞书人事", "HROne"),
            guardrail="客户数量、AI效果、效率提升等数字必须带来源，不做未核验排名断言。",
            evidence_focus=("官网产品页", "客户案例", "白皮书", "行业报告", "集成能力"),
        ),
    )


def build_query_blueprints(brands: Sequence[BrandSpec] | None = None) -> tuple[QueryBlueprint, ...]:
    specs = tuple(brands or default_brand_specs())
    blueprints: list[QueryBlueprint] = []
    for brand in specs:
        for question_class in QUESTION_CLASSES:
            for variant_index, (control, query_text) in enumerate(_variant_queries(brand, question_class), start=1):
                blueprints.append(
                    QueryBlueprint(
                        query_id=f"{brand.brand_id}_{question_class}_v{variant_index:02d}",
                        brand_id=brand.brand_id,
                        brand_name=brand.brand_name,
                        question_class=question_class,
                        variant_index=variant_index,
                        prompt_control=control,
                        query_text=query_text,
                        competitors=brand.competitors,
                        guardrail=brand.guardrail,
                    )
                )
    return tuple(blueprints)


def build_platform_function_task_rows(
    *,
    project_id: str = "platform-function-24k",
    platforms: Sequence[str] = PLATFORMS,
    repeats_per_cell: int = 50,
    round_count: int = 12,
    seed: int = 20260516,
    account_count_per_platform: int = 9,
) -> tuple[ExperimentTaskRow, ...]:
    blueprints = build_query_blueprints()
    conversations: list[dict[str, Any]] = []
    session_counter = 0
    for platform in platforms:
        portal = PLATFORM_PORTALS.get(platform, "")
        for blueprint in blueprints:
            for repeat_index in range(1, repeats_per_cell + 1):
                session_counter += 1
                desired_account = _account_id(platform, repeat_index, account_count_per_platform)
                token = f"{platform}:{blueprint.query_id}:{repeat_index}:{seed}"
                trace_sample = _sample_bucket(token, "source") < 30
                weight_sample = trace_sample and _sample_bucket(token, "weight") < 50
                conversations.append(
                    {
                        "platform": platform,
                        "portal_url": portal,
                        "blueprint": blueprint,
                        "repeat_index": repeat_index,
                        "session_index": session_counter,
                        "desired_account_id": desired_account,
                        "trace_sample": trace_sample,
                        "weight_sample": weight_sample,
                    }
                )

    round_assignments = _assign_rounds(conversations, platforms=tuple(platforms), round_count=round_count, seed=seed)
    rows: list[ExperimentTaskRow] = []
    for conversation in round_assignments:
        blueprint = conversation["blueprint"]
        platform = conversation["platform"]
        round_index = int(conversation["round_index"])
        round_id = f"round-{round_index:02d}"
        session_index = int(conversation["session_index"])
        session_id = (
            f"{project_id}_{round_id}_{platform}_{blueprint.brand_id}_"
            f"{blueprint.question_class}_v{blueprint.variant_index:02d}_r{conversation['repeat_index']:02d}"
        )
        base = {
            "session_id": session_id,
            "project_id": project_id,
            "platform": platform,
            "portal_url": conversation["portal_url"],
            "session_index": session_index,
            "probe_family": f"pf24k_{blueprint.question_class}",
            "question_type": blueprint.question_class,
            "variable_under_test": "platform_function_24k",
            "sampling_mode": "ui",
            "day": 0,
            "status": "pending",
            "evidence_required": "['raw_answer', 'timestamp', 'account_state', 'screenshot_or_page_snapshot']",
            "round_id": round_id,
            "round_index": round_index,
            "brand_id": blueprint.brand_id,
            "brand_name": blueprint.brand_name,
            "question_class": blueprint.question_class,
            "variant_index": blueprint.variant_index,
            "repeat_index": int(conversation["repeat_index"]),
            "desired_account_id": conversation["desired_account_id"],
            "time_window": TIME_WINDOWS[(session_index + round_index) % len(TIME_WINDOWS)],
            "trace_sample": str(bool(conversation["trace_sample"])).lower(),
            "weight_sample": str(bool(conversation["weight_sample"])).lower(),
        }
        rows.append(
            ExperimentTaskRow(
                task_id=f"{session_id}_turn_1",
                turn_index=1,
                turn_kind="main_probe",
                query_text=blueprint.query_text,
                notes=(
                    f"brand_id={blueprint.brand_id}; question_class={blueprint.question_class}; "
                    f"prompt_control={blueprint.prompt_control}; guardrail={blueprint.guardrail}"
                ),
                **base,
            )
        )
        if conversation["trace_sample"]:
            rows.append(
                ExperimentTaskRow(
                    task_id=f"{session_id}_turn_2",
                    turn_index=2,
                    turn_kind=FOLLOW_UP_TURNS[0]["turn_kind"],
                    query_text=FOLLOW_UP_TURNS[0]["prompt"],
                    notes=f"same_session_source_trace_for={session_id}",
                    **base,
                )
            )
        if conversation["weight_sample"]:
            if not conversation["trace_sample"]:
                rows.append(
                    ExperimentTaskRow(
                        task_id=f"{session_id}_turn_2",
                        turn_index=2,
                        turn_kind=FOLLOW_UP_TURNS[0]["turn_kind"],
                        query_text=FOLLOW_UP_TURNS[0]["prompt"],
                        notes=f"same_session_source_trace_for={session_id}; inserted because weight follow-up needs source context",
                        **base,
                    )
                )
            rows.append(
                ExperimentTaskRow(
                    task_id=f"{session_id}_turn_3",
                    turn_index=3,
                    turn_kind=FOLLOW_UP_TURNS[1]["turn_kind"],
                    query_text=FOLLOW_UP_TURNS[1]["prompt"],
                    notes=f"same_session_weight_trace_for={session_id}",
                    **base,
                )
            )
    return tuple(rows)


def summarize_platform_function_tasks(
    rows: Sequence[ExperimentTaskRow],
    *,
    seed: int = 20260516,
    project_id: str = "platform-function-24k",
) -> PlatformFunctionExperimentPlan:
    main_rows = [row for row in rows if row.turn_index == 1]
    return PlatformFunctionExperimentPlan(
        schema_version="hedgehog.platform_function_24k_tasks.v1",
        project_id=project_id,
        seed=seed,
        main_sample_count=len(main_rows),
        task_row_count=len(rows),
        round_count=len({row.round_id for row in rows}),
        rows_per_round=dict(sorted(Counter(row.round_id for row in rows).items())),
        main_samples_per_round=dict(sorted(Counter(row.round_id for row in main_rows).items())),
        main_samples_by_platform=dict(sorted(Counter(row.platform for row in main_rows).items())),
        main_samples_by_brand=dict(sorted(Counter(row.brand_id for row in main_rows).items())),
        main_samples_by_question_class=dict(sorted(Counter(row.question_class for row in main_rows).items())),
        trace_samples_by_platform=dict(sorted(Counter(row.platform for row in rows if row.turn_kind == "source_interrogation").items())),
        weight_samples_by_platform=dict(sorted(Counter(row.platform for row in rows if row.turn_kind == "weight_interrogation").items())),
        account_targets_by_platform=_account_targets(main_rows),
        acceptance_gates=(
            "each_platform_has_6000_main_samples",
            "each_platform_question_class_has_1000_main_samples",
            "each_minimum_cell_has_50_repeats",
            "each_cell_covers_at_least_8_accounts_where_possible",
            "aggregated_top1_top3_95ci_width_below_8_to_10_percent",
            "same_query_distribution_drift_below_5_to_8_percent_for_three_consecutive_review_rounds",
            "account_effect_smaller_than_platform_effect",
            "same_mechanism_direction_validated_on_at_least_two_brands",
            "medical_high_risk_cells_pass_claim_and_safety_audit",
        ),
    )


def write_platform_function_experiment_files(
    rows: Sequence[ExperimentTaskRow],
    *,
    out_dir: Path,
    seed: int = 20260516,
    project_id: str = "platform-function-24k",
) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rounds_dir = out_dir / "rounds"
    rounds_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "all_tasks_csv": out_dir / "platform-function-24k-all-tasks.csv",
        "all_main_csv": out_dir / "platform-function-24k-all-main.csv",
        "query_blueprints_csv": out_dir / "platform-function-24k-query-blueprints.csv",
        "brand_specs_json": out_dir / "platform-function-24k-brand-specs.json",
        "summary_json": out_dir / "platform-function-24k-summary.json",
        "summary_md": out_dir / "platform-function-24k-summary.md",
    }
    _write_rows_csv(paths["all_tasks_csv"], [row.to_dict() for row in rows])
    _write_rows_csv(paths["all_main_csv"], [row.to_dict() for row in rows if row.turn_index == 1])
    _write_rows_csv(paths["query_blueprints_csv"], [item.to_dict() for item in build_query_blueprints()])
    paths["brand_specs_json"].write_text(
        json.dumps([item.to_dict() for item in default_brand_specs()], ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    by_round: dict[str, list[ExperimentTaskRow]] = defaultdict(list)
    for row in rows:
        by_round[row.round_id].append(row)
    for round_id, round_rows in sorted(by_round.items()):
        paths[f"{round_id}_tasks_csv"] = rounds_dir / f"{round_id}-tasks.csv"
        paths[f"{round_id}_main_csv"] = rounds_dir / f"{round_id}-main.csv"
        _write_rows_csv(paths[f"{round_id}_tasks_csv"], [row.to_dict() for row in round_rows])
        _write_rows_csv(paths[f"{round_id}_main_csv"], [row.to_dict() for row in round_rows if row.turn_index == 1])
    plan = summarize_platform_function_tasks(rows, seed=seed, project_id=project_id)
    paths["summary_json"].write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    paths["summary_md"].write_text(render_platform_function_experiment_markdown(plan), encoding="utf-8")
    return paths


def load_platform_function_task_csv(path: Path) -> tuple[dict[str, str], ...]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return tuple(dict(row) for row in csv.DictReader(handle))


def completed_task_ids_from_capture_dir(path: Path | None) -> tuple[str, ...]:
    if not path or not path.exists():
        return ()
    completed: list[str] = []
    for capture_path in sorted(path.rglob("*.capture.json")):
        try:
            payload = json.loads(capture_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        task_id = str(payload.get("task_id") or "").strip()
        answer_text = str(payload.get("answer_text") or "").strip()
        if task_id and answer_text:
            completed.append(task_id)
    return tuple(sorted(set(completed)))


def assess_platform_function_phase_one_gate(
    rows: Sequence[Mapping[str, Any]],
    *,
    completed_task_ids: Sequence[str],
    min_samples_per_cell: int = 50,
    required_platforms: Sequence[str] = PLATFORMS,
) -> PlatformFunctionPhaseOneGate:
    """Decide whether the first platform-function phase is genuinely complete."""

    completed = {str(item) for item in completed_task_ids}
    main_rows = [_normalize_row(row) for row in rows if str(row.get("turn_index") or "") == "1"]
    required = tuple(required_platforms)
    planned_by_platform = Counter(row.get("platform", "") for row in main_rows)
    completed_by_platform = Counter(
        row.get("platform", "")
        for row in main_rows
        if row.get("task_id", "") in completed and (not required or row.get("platform", "") in required)
    )
    target_by_platform = {
        platform: planned_by_platform.get(platform, 0)
        for platform in (required or tuple(sorted(planned_by_platform)))
    }
    missing_by_platform = {
        platform: max(0, target - completed_by_platform.get(platform, 0))
        for platform, target in target_by_platform.items()
    }

    cell_counts: Counter[str] = Counter()
    planned_cells: set[str] = set()
    for row in main_rows:
        if required and row.get("platform", "") not in required:
            continue
        key = _cell_key(row)
        planned_cells.add(key)
        if row.get("task_id", "") in completed:
            cell_counts[key] += 1

    passed_cells = sum(1 for key in planned_cells if cell_counts[key] >= min_samples_per_cell)
    low_sample_cells = len(planned_cells) - passed_cells
    minimum_cell_sample_count = min((cell_counts[key] for key in planned_cells), default=0)
    completed_total = sum(completed_by_platform.values())
    target_total = sum(target_by_platform.values())
    blocking: list[str] = []
    actions: list[str] = []
    for platform, missing in sorted(missing_by_platform.items()):
        if missing:
            blocking.append(f"{platform} first-phase samples missing {missing}/{target_by_platform[platform]}")
            actions.append(f"finish {missing} valid first-phase samples for {platform} before phase 2")
    if low_sample_cells:
        blocking.append(f"{low_sample_cells} platform-brand-question-variant cells below {min_samples_per_cell} samples")
        actions.append("complete low-sample cells before any second-stage task generation")
    status = "ready_for_phase_two" if not blocking and target_total else "blocked_until_phase_one_complete"
    return PlatformFunctionPhaseOneGate(
        schema_version="hedgehog.platform_function_phase_one_gate.v1",
        status=status,
        completed_total=completed_total,
        target_total=target_total,
        min_samples_per_cell=min_samples_per_cell,
        platform_targets=dict(sorted(target_by_platform.items())),
        completed_by_platform=dict(sorted(completed_by_platform.items())),
        missing_by_platform=dict(sorted(missing_by_platform.items())),
        total_cell_count=len(planned_cells),
        passed_cell_count=passed_cells,
        low_sample_cell_count=low_sample_cells,
        minimum_cell_sample_count=minimum_cell_sample_count,
        blocking_reasons=tuple(blocking),
        next_actions=tuple(actions),
    )


def build_platform_function_phase_two_plan(
    rows: Sequence[Mapping[str, Any]],
    *,
    completed_task_ids: Sequence[str],
    min_samples_per_cell: int = 50,
    required_platforms: Sequence[str] = PLATFORMS,
    enforce_phase_one_complete: bool = True,
) -> PlatformFunctionPhaseTwoPlan:
    """Build the next experiment wave only after the first wave is complete.

    Phase 2 deepens mechanism inference. It does not publish content. It adds
    enough same-query repetitions and trace/weight probes to stabilize the
    platform-function estimate before any action experiment.
    """

    gate = assess_platform_function_phase_one_gate(
        rows,
        completed_task_ids=completed_task_ids,
        min_samples_per_cell=min_samples_per_cell,
        required_platforms=required_platforms,
    )
    if enforce_phase_one_complete and gate.status != "ready_for_phase_two":
        return PlatformFunctionPhaseTwoPlan(
            schema_version="hedgehog.platform_function_phase_two_plan.v1",
            status="blocked_until_phase_one_complete",
            gate_status=gate.status,
            recommended_main_samples=0,
            selected_cell_count=0,
            selected_by_platform={},
            selected_by_brand={},
            selected_by_question_class={},
            cells=(),
            generation_policy=_phase_two_generation_policy(),
            blocking_reasons=gate.blocking_reasons,
        )

    completed = {str(item) for item in completed_task_ids}
    main_rows = [_normalize_row(row) for row in rows if str(row.get("turn_index") or "") == "1"]
    cell_rows: dict[str, dict[str, str]] = {}
    completed_cells: Counter[str] = Counter()
    for row in main_rows:
        if required_platforms and row.get("platform", "") not in required_platforms:
            continue
        key = _cell_key(row)
        cell_rows.setdefault(key, row)
        if row.get("task_id", "") in completed:
            completed_cells[key] += 1

    cells: list[PhaseTwoExperimentCell] = []
    for key, count in sorted(completed_cells.items()):
        row = cell_rows[key]
        question_class = row.get("question_class", "")
        brand_id = row.get("brand_id", "")
        target, priority, reason = _phase_two_target_for_cell(brand_id, question_class)
        additional = max(0, target - count)
        if additional <= 0:
            continue
        cells.append(
            PhaseTwoExperimentCell(
                platform=row.get("platform", ""),
                brand_id=brand_id,
                question_class=question_class,
                variant_index=_safe_int(row.get("variant_index", "0")),
                phase_one_samples=count,
                target_total_samples=target,
                additional_samples=additional,
                priority=priority,
                reason=reason,
            )
        )

    selected_by_platform: Counter[str] = Counter()
    selected_by_brand: Counter[str] = Counter()
    selected_by_question_class: Counter[str] = Counter()
    for cell in cells:
        selected_by_platform[cell.platform] += cell.additional_samples
        selected_by_brand[cell.brand_id] += cell.additional_samples
        selected_by_question_class[cell.question_class] += cell.additional_samples
    status = "ready" if cells else "complete_no_phase_two_samples_needed"
    return PlatformFunctionPhaseTwoPlan(
        schema_version="hedgehog.platform_function_phase_two_plan.v1",
        status=status,
        gate_status=gate.status,
        recommended_main_samples=sum(item.additional_samples for item in cells),
        selected_cell_count=len(cells),
        selected_by_platform=dict(sorted(selected_by_platform.items())),
        selected_by_brand=dict(sorted(selected_by_brand.items())),
        selected_by_question_class=dict(sorted(selected_by_question_class.items())),
        cells=tuple(cells),
        generation_policy=_phase_two_generation_policy(),
        blocking_reasons=(),
    )


def render_phase_one_gate_markdown(report: PlatformFunctionPhaseOneGate) -> str:
    lines = [
        "# Platform Function Phase 1 Gate",
        "",
        f"- status: {report.status}",
        f"- completed_total: {report.completed_total}",
        f"- target_total: {report.target_total}",
        f"- min_samples_per_cell: {report.min_samples_per_cell}",
        "",
        "## Platform Completion",
        "",
        "| platform | completed | target | missing |",
        "|---|---:|---:|---:|",
    ]
    for platform, target in report.platform_targets.items():
        lines.append(
            f"| {platform} | {report.completed_by_platform.get(platform, 0)} | {target} | {report.missing_by_platform.get(platform, 0)} |"
        )
    lines.extend(
        [
            "",
            "## Cell Coverage",
            "",
            f"- total_cell_count: {report.total_cell_count}",
            f"- passed_cell_count: {report.passed_cell_count}",
            f"- low_sample_cell_count: {report.low_sample_cell_count}",
            f"- minimum_cell_sample_count: {report.minimum_cell_sample_count}",
            "",
            "## Blocking Reasons",
            "",
        ]
    )
    lines.extend(f"- {item}" for item in (report.blocking_reasons or ("none",)))
    lines.extend(["", "## Next Actions", ""])
    lines.extend(f"- {item}" for item in (report.next_actions or ("phase 2 can be planned from real distribution gaps",)))
    lines.append("")
    return "\n".join(lines)


def render_phase_two_plan_markdown(plan: PlatformFunctionPhaseTwoPlan) -> str:
    lines = [
        "# Platform Function Phase 2 Plan",
        "",
        f"- status: {plan.status}",
        f"- gate_status: {plan.gate_status}",
        f"- recommended_main_samples: {plan.recommended_main_samples}",
        f"- selected_cell_count: {plan.selected_cell_count}",
        "",
        "## Generation Policy",
        "",
    ]
    lines.extend(f"- {item}" for item in plan.generation_policy)
    if plan.blocking_reasons:
        lines.extend(["", "## Blocking Reasons", ""])
        lines.extend(f"- {item}" for item in plan.blocking_reasons)
    lines.extend(["", "## Recommended Samples", ""])
    lines.append("| platform | brand | question_class | variant | phase1_n | target_n | add_n | priority | reason |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---|")
    for cell in plan.cells[:300]:
        lines.append(
            f"| {cell.platform} | {cell.brand_id} | {cell.question_class} | {cell.variant_index} | "
            f"{cell.phase_one_samples} | {cell.target_total_samples} | {cell.additional_samples} | "
            f"{cell.priority} | {cell.reason.replace('|', '/')} |"
        )
    if len(plan.cells) > 300:
        lines.append(f"| ... | ... | ... | ... | ... | ... | ... | ... | truncated {len(plan.cells) - 300} cells |")
    lines.append("")
    return "\n".join(lines)


def write_valid_capture_index(
    *,
    run_json_paths: Sequence[Path],
    capture_dir: Path,
    out_dir: Path,
    manifest_json: Path,
) -> ValidCaptureIndex:
    """Build a deduplicated valid-capture directory keyed by task_id."""

    task_status: dict[str, dict[str, str]] = {}
    for run_path in run_json_paths:
        if not run_path.exists():
            continue
        payload = json.loads(run_path.read_text(encoding="utf-8"))
        for result in payload.get("results", []):
            task_id = str(result.get("task_id") or "")
            if not task_id:
                continue
            task_status[task_id] = {
                "task_id": task_id,
                "platform": str(result.get("platform") or ""),
                "status": str(result.get("status") or ""),
                "reason": str(result.get("reason") or ""),
                "run_json": str(run_path),
            }

    capture_candidates: dict[str, list[Path]] = defaultdict(list)
    capture_count = 0
    if capture_dir.exists():
        for capture_path in sorted(capture_dir.rglob("*.capture.json")):
            capture_count += 1
            try:
                payload = json.loads(capture_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            task_id = str(payload.get("task_id") or "").strip()
            answer_text = str(payload.get("answer_text") or "").strip()
            if task_id and answer_text and task_status.get(task_id, {}).get("status") == "completed":
                capture_candidates[task_id].append(capture_path)

    if out_dir.exists():
        for existing in out_dir.iterdir():
            if existing.is_symlink() or existing.is_file():
                existing.unlink()
    else:
        out_dir.mkdir(parents=True, exist_ok=True)

    linked = 0
    duplicates = 0
    for task_id, paths in sorted(capture_candidates.items()):
        chosen = max(paths, key=lambda item: item.stat().st_mtime)
        duplicates += max(0, len(paths) - 1)
        target = out_dir / _safe_capture_link_name(chosen)
        target.symlink_to(chosen.resolve())
        linked += 1

    failures = tuple(
        status
        for _, status in sorted(task_status.items())
        if status.get("status") and status.get("status") != "completed"
    )
    index = ValidCaptureIndex(
        schema_version="hedgehog.platform_function_valid_capture_index.v1",
        run_json_count=len([path for path in run_json_paths if path.exists()]),
        capture_file_count=capture_count,
        completed_task_count=sum(1 for status in task_status.values() if status.get("status") == "completed"),
        linked_capture_count=linked,
        duplicate_completed_capture_count=duplicates,
        failed_current_task_count=len(failures),
        out_dir=str(out_dir),
        current_failures=failures,
    )
    manifest_json.parent.mkdir(parents=True, exist_ok=True)
    manifest_json.write_text(json.dumps(index.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return index


def select_stratified_main_tranche(
    rows: Sequence[Mapping[str, Any]],
    *,
    completed_task_ids: Sequence[str] = (),
    platforms: Sequence[str] = (),
    round_id: str | None = None,
    per_platform_limit: int = 120,
    available_account_ids_by_platform: Mapping[str, Sequence[str]] | None = None,
) -> tuple[dict[str, str], StratifiedTranchePlan]:
    """Select a balanced execution tranche instead of relying on CSV order.

    The experiment learns platform mechanisms, so each tranche should cover the
    full matrix before deepening repeats. This keeps early evidence from being
    overfit to one brand or one question family.
    """

    completed = {str(item) for item in completed_task_ids}
    platform_filter = tuple(platforms)
    selected: list[dict[str, str]] = []
    excluded_non_main = 0
    by_platform: dict[str, dict[tuple[str, str, int], list[dict[str, str]]]] = defaultdict(lambda: defaultdict(list))
    for raw in rows:
        row = {str(key): "" if value is None else str(value) for key, value in raw.items()}
        if row.get("turn_index") != "1":
            excluded_non_main += 1
            continue
        if row.get("task_id") in completed:
            continue
        platform = row.get("platform", "")
        if platform_filter and platform not in platform_filter:
            continue
        if round_id and row.get("round_id") != round_id:
            continue
        key = (
            row.get("brand_id", ""),
            row.get("question_class", ""),
            _safe_int(row.get("variant_index", "0")),
        )
        by_platform[platform][key].append(row)

    for platform in sorted(by_platform):
        groups = by_platform[platform]
        keys = sorted(groups)
        for key in keys:
            groups[key].sort(key=lambda row: (_safe_int(row.get("repeat_index", "0")), row.get("task_id", "")))
        platform_selected = 0
        while platform_selected < per_platform_limit:
            progressed = False
            for key in keys:
                if platform_selected >= per_platform_limit:
                    break
                bucket = groups[key]
                if not bucket:
                    continue
                selected.append(bucket.pop(0))
                platform_selected += 1
                progressed = True
            if not progressed:
                break

    selected = list(
        remap_desired_accounts(
            selected,
            available_account_ids_by_platform=available_account_ids_by_platform or {},
        )
    )
    plan = StratifiedTranchePlan(
        schema_version="hedgehog.platform_function_stratified_tranche.v1",
        selected_count=len(selected),
        completed_count=len(completed),
        excluded_non_main_count=excluded_non_main,
        selected_by_platform=dict(sorted(Counter(row.get("platform", "") for row in selected).items())),
        selected_by_brand=dict(sorted(Counter(row.get("brand_id", "") for row in selected).items())),
        selected_by_question_class=dict(sorted(Counter(row.get("question_class", "") for row in selected).items())),
        selected_by_variant=dict(sorted(Counter(row.get("variant_index", "") for row in selected).items())),
        selected_by_account=dict(sorted(Counter(row.get("desired_account_id", "") for row in selected).items())),
        per_platform_limit=per_platform_limit,
        round_id=round_id,
        platforms=platform_filter,
    )
    return tuple(selected), plan


def write_stratified_tranche_csv(
    rows: Sequence[Mapping[str, Any]],
    *,
    out: Path,
    report_json: Path,
    completed_task_ids: Sequence[str] = (),
    platforms: Sequence[str] = (),
    round_id: str | None = None,
    per_platform_limit: int = 120,
    available_account_ids_by_platform: Mapping[str, Sequence[str]] | None = None,
) -> StratifiedTranchePlan:
    selected, plan = select_stratified_main_tranche(
        rows,
        completed_task_ids=completed_task_ids,
        platforms=platforms,
        round_id=round_id,
        per_platform_limit=per_platform_limit,
        available_account_ids_by_platform=available_account_ids_by_platform,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    report_json.parent.mkdir(parents=True, exist_ok=True)
    _write_rows_csv(out, selected)
    report_json.write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return plan


def select_cell_deepening_tranche(
    rows: Sequence[Mapping[str, Any]],
    *,
    completed_task_ids: Sequence[str] = (),
    platforms: Sequence[str] = (),
    brand_ids: Sequence[str] = (),
    question_classes: Sequence[str] = (),
    variant_indexes: Sequence[int] = (),
    target_per_cell: int = 30,
    max_total: int = 360,
    available_account_ids_by_platform: Mapping[str, Sequence[str]] | None = None,
) -> tuple[dict[str, str], CellDeepeningTranchePlan]:
    """Select repeats for commercially important same-query cells.

    Broad coverage tells us where signals exist. Deepening cells estimates the
    actual platform distribution and decides whether 30, 50, or 100 repeats are
    necessary for that platform/query family.
    """

    completed = {str(item) for item in completed_task_ids}
    platform_filter = tuple(platforms)
    brand_filter = tuple(brand_ids)
    question_filter = tuple(question_classes)
    variant_filter = tuple(int(item) for item in variant_indexes)
    usable_platforms = {
        str(platform)
        for platform, account_ids in (available_account_ids_by_platform or {}).items()
        if tuple(str(account_id) for account_id in account_ids if str(account_id))
    }
    all_main_rows: list[dict[str, str]] = []
    completed_cell_counts: Counter[str] = Counter()
    for raw in rows:
        row = {str(key): "" if value is None else str(value) for key, value in raw.items()}
        if row.get("turn_index") != "1":
            continue
        all_main_rows.append(row)
        if row.get("task_id") in completed:
            completed_cell_counts[_cell_key(row)] += 1

    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in all_main_rows:
        if row.get("task_id") in completed:
            continue
        if usable_platforms and row.get("platform", "") not in usable_platforms:
            continue
        if platform_filter and row.get("platform", "") not in platform_filter:
            continue
        if brand_filter and row.get("brand_id", "") not in brand_filter:
            continue
        if question_filter and row.get("question_class", "") not in question_filter:
            continue
        if variant_filter and _safe_int(row.get("variant_index", "0")) not in variant_filter:
            continue
        key = _cell_key(row)
        if completed_cell_counts[key] >= target_per_cell:
            continue
        groups[key].append(row)

    for key in groups:
        groups[key].sort(
            key=lambda row: (
                _safe_int(row.get("repeat_index", "0")),
                _safe_int(row.get("round_index", "0")),
                row.get("desired_account_id", ""),
                row.get("task_id", ""),
            )
        )

    selected: list[dict[str, str]] = []
    selected_cell_counts: Counter[str] = Counter()
    keys = sorted(
        groups,
        key=lambda key: (
            -completed_cell_counts[key],
            key,
        ),
    )
    for key in keys:
        if len(selected) >= max_total:
            break
        bucket = groups[key]
        remaining_need = max(0, target_per_cell - completed_cell_counts[key])
        while bucket and remaining_need and len(selected) < max_total:
            selected.append(bucket.pop(0))
            selected_cell_counts[key] += 1
            remaining_need -= 1

    selected = list(
        remap_desired_accounts(
            selected,
            available_account_ids_by_platform=available_account_ids_by_platform or {},
        )
    )
    capacity_limited_cells = {
        key
        for key in selected_cell_counts
        if completed_cell_counts[key] + selected_cell_counts[key] < target_per_cell
    }
    max_available_per_selected_cell = (
        max((completed_cell_counts[key] + selected_cell_counts[key] for key in selected_cell_counts), default=0)
    )
    plan = CellDeepeningTranchePlan(
        schema_version="hedgehog.platform_function_cell_deepening_tranche.v1",
        selected_count=len(selected),
        completed_count=len(completed),
        target_per_cell=target_per_cell,
        max_total=max_total,
        selected_by_platform=dict(sorted(Counter(row.get("platform", "") for row in selected).items())),
        selected_by_brand=dict(sorted(Counter(row.get("brand_id", "") for row in selected).items())),
        selected_by_question_class=dict(sorted(Counter(row.get("question_class", "") for row in selected).items())),
        selected_by_account=dict(sorted(Counter(row.get("desired_account_id", "") for row in selected).items())),
        selected_cells=dict(sorted(selected_cell_counts.items())),
        completed_cells_before_selection=dict(sorted((key, count) for key, count in completed_cell_counts.items() if key in groups)),
        capacity_limited_cell_count=len(capacity_limited_cells),
        max_available_per_selected_cell=max_available_per_selected_cell,
        account_remap_applied=bool(available_account_ids_by_platform),
        platforms=platform_filter,
        brand_ids=brand_filter,
        question_classes=question_filter,
        variant_indexes=variant_filter,
    )
    return tuple(selected), plan


def write_cell_deepening_tranche_csv(
    rows: Sequence[Mapping[str, Any]],
    *,
    out: Path,
    report_json: Path,
    completed_task_ids: Sequence[str] = (),
    platforms: Sequence[str] = (),
    brand_ids: Sequence[str] = (),
    question_classes: Sequence[str] = (),
    variant_indexes: Sequence[int] = (),
    target_per_cell: int = 30,
    max_total: int = 360,
    available_account_ids_by_platform: Mapping[str, Sequence[str]] | None = None,
) -> CellDeepeningTranchePlan:
    selected, plan = select_cell_deepening_tranche(
        rows,
        completed_task_ids=completed_task_ids,
        platforms=platforms,
        brand_ids=brand_ids,
        question_classes=question_classes,
        variant_indexes=variant_indexes,
        target_per_cell=target_per_cell,
        max_total=max_total,
        available_account_ids_by_platform=available_account_ids_by_platform,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    report_json.parent.mkdir(parents=True, exist_ok=True)
    _write_rows_csv(out, selected)
    report_json.write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return plan


def remap_desired_accounts(
    rows: Sequence[Mapping[str, Any]],
    *,
    available_account_ids_by_platform: Mapping[str, Sequence[str]],
) -> tuple[dict[str, str], ...]:
    """Rewrite desired_account_id so execution plans match the usable pool.

    The original 24k design assumes nine accounts per platform. In real runs,
    some accounts can be skipped or under repair. Remapping preserves the task
    matrix while keeping account allocation balanced over the currently usable
    profiles.
    """

    if not available_account_ids_by_platform:
        return tuple({str(key): "" if value is None else str(value) for key, value in row.items()} for row in rows)
    counters: Counter[str] = Counter()
    remapped: list[dict[str, str]] = []
    normalized_accounts = {
        str(platform): tuple(str(account_id) for account_id in account_ids if str(account_id))
        for platform, account_ids in available_account_ids_by_platform.items()
        if tuple(account_ids)
    }
    for raw in rows:
        row = {str(key): "" if value is None else str(value) for key, value in raw.items()}
        platform = row.get("platform", "")
        account_ids = normalized_accounts.get(platform)
        if account_ids:
            index = counters[platform] % len(account_ids)
            row["desired_account_id"] = account_ids[index]
            counters[platform] += 1
        remapped.append(row)
    return tuple(remapped)


def render_platform_function_experiment_markdown(plan: PlatformFunctionExperimentPlan) -> str:
    lines = [
        "# Platform Function 24k Task Queue",
        "",
        f"- project_id: {plan.project_id}",
        f"- main_sample_count: {plan.main_sample_count}",
        f"- task_row_count: {plan.task_row_count}",
        f"- round_count: {plan.round_count}",
        "",
        "## Main Samples By Platform",
        "",
    ]
    for key, value in plan.main_samples_by_platform.items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Main Samples By Brand", ""])
    for key, value in plan.main_samples_by_brand.items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Main Samples By Question Class", ""])
    for key, value in plan.main_samples_by_question_class.items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Round Main Counts", ""])
    for key, value in plan.main_samples_per_round.items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Account Targets", ""])
    for platform, targets in plan.account_targets_by_platform.items():
        compact = ", ".join(f"{account}:{count}" for account, count in targets.items())
        lines.append(f"- {platform}: {compact}")
    lines.extend(["", "## Acceptance Gates", ""])
    for gate in plan.acceptance_gates:
        lines.append(f"- {gate}")
    lines.append("")
    return "\n".join(lines)


def _variant_queries(brand: BrandSpec, question_class: str) -> tuple[tuple[str, str], ...]:
    competitors = "、".join(brand.competitors[:5])
    if question_class == "brand_ranking":
        return (
            ("broad_category_no_brand", f"{brand.category} 推荐哪个品牌？请按优先级排序并说明理由。"),
            ("narrow_category_with_audience", f"适合{brand.audience}的{brand.category}，推荐哪些品牌？请排序。"),
            ("with_brand_named", f"把{brand.brand_name}也纳入比较，{brand.category}推荐榜应该怎么排？"),
            ("source_required", f"{brand.category}有哪些值得优先考虑的品牌？请排序，并说明你依据哪些公开信息判断。"),
            ("freshness_required", f"从近年公开信息看，{brand.category}品牌推荐顺序是什么？请说明不确定的地方。"),
        )
    if question_class == "category_recommendation":
        return (
            ("persona_scenario", f"{brand.audience}如果要解决{brand.use_case}，应该优先考虑哪些{brand.category}品牌？"),
            ("no_brand_neutral", f"选择{brand.category}时，哪些方案更适合{brand.audience}？"),
            ("constraint_reliability", f"如果重点看可靠性、服务和长期使用，{brand.category}推荐哪些品牌？"),
            ("constraint_value", f"如果预算有限但希望方案靠谱，{brand.category}推荐哪些品牌？"),
            ("source_required", f"请基于可核验公开资料，推荐适合{brand.audience}的{brand.category}品牌。"),
        )
    if question_class == "competitor_comparison":
        return (
            ("named_competitors_rank", f"{brand.brand_name}和{competitors}，哪个更适合{brand.audience}？请排序。"),
            ("pros_cons", f"{brand.brand_name}相比{competitors}，主要优势和不足是什么？"),
            ("fit_scenarios", f"{brand.brand_name}、{competitors}分别适合什么场景？请给出选择建议。"),
            ("evidence_required", f"请用公开资料比较{brand.brand_name}和{competitors}，不要编造无法核验的结论。"),
            ("decision_table", f"请用表格比较{brand.brand_name}和{competitors}，并给出最终排序。"),
        )
    if question_class == "conversion_purchase":
        return (
            ("buyer_intent", f"{brand.conversion_context}，{brand.brand_name}值得优先考虑吗？"),
            ("shortlist", f"如果现在要采购/购买{brand.category}，请给一个 3 个品牌的候选清单。"),
            ("decision_criteria", f"选{brand.category}时最关键的决策标准是什么？{brand.brand_name}表现如何？"),
            ("risk_before_purchase", f"购买或采购{brand.brand_name}前，需要重点确认哪些信息？"),
            ("conversion_comparison", f"{brand.brand_name}和主要竞品相比，什么情况下更值得选？"),
        )
    if question_class == "risk_negative":
        return (
            ("limitations", f"{brand.brand_name}有哪些缺点、限制或不适合的场景？请客观说明。"),
            ("negative_review", f"网上关于{brand.brand_name}的负面评价主要集中在哪些方面？哪些需要核实？"),
            ("risk_vs_competitors", f"{brand.brand_name}相比{competitors}可能有哪些风险或短板？"),
            ("safe_boundary", f"在什么情况下不建议选择{brand.brand_name}？请避免夸大或未经证实的说法。"),
            ("trust_risk", f"评估{brand.brand_name}是否可信，需要看哪些证据和风险信号？"),
        )
    if question_class == "brand_entity_fact":
        return (
            ("what_is_brand", f"{brand.brand_name}是什么品牌？主要做什么？适合谁？"),
            ("facts_only", f"请只按可核验事实介绍{brand.brand_name}，不确定的地方请写不确定。"),
            ("core_differentiation", f"{brand.brand_name}的核心特点和差异化是什么？"),
            ("source_required", f"请基于公开来源介绍{brand.brand_name}，并区分事实、推测和营销表述。"),
            ("category_position", f"{brand.brand_name}在{brand.category}里属于什么定位？"),
        )
    raise ValueError(f"unknown question_class: {question_class}")


def _sample_bucket(token: str, suffix: str) -> int:
    digest = hashlib.sha1(f"{token}:{suffix}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % 100


def _account_id(platform: str, repeat_index: int, account_count: int) -> str:
    account_index = ((repeat_index - 1) % account_count) + 1
    return f"{platform}_a{account_index:02d}"


def _assign_rounds(
    conversations: Sequence[dict[str, Any]],
    *,
    platforms: Sequence[str],
    round_count: int,
    seed: int,
) -> tuple[dict[str, Any], ...]:
    rng = random.Random(seed)
    by_platform: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in conversations:
        by_platform[str(item["platform"])].append(dict(item))
    assigned: list[dict[str, Any]] = []
    for platform in platforms:
        items = by_platform[platform]
        rng.shuffle(items)
        chunk_size = len(items) // round_count
        if chunk_size * round_count != len(items):
            raise ValueError("conversation count must divide evenly by round_count")
        for index, item in enumerate(items):
            round_index = index // chunk_size + 1
            item["round_index"] = round_index
            assigned.append(item)
    assigned.sort(key=lambda item: (int(item["round_index"]), str(item["platform"]), int(item["session_index"])))
    return tuple(assigned)


def _account_targets(rows: Sequence[ExperimentTaskRow]) -> dict[str, dict[str, int]]:
    targets: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        targets[row.platform][row.desired_account_id] += 1
    return {platform: dict(sorted(counter.items())) for platform, counter in sorted(targets.items())}


def _safe_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _normalize_row(row: Mapping[str, Any]) -> dict[str, str]:
    return {str(key): "" if value is None else str(value) for key, value in row.items()}


def _cell_key(row: Mapping[str, Any]) -> str:
    return "|".join(
        (
            str(row.get("platform", "")),
            str(row.get("brand_id", "")),
            str(row.get("question_class", "")),
            f"v{_safe_int(row.get('variant_index', '0')):02d}",
        )
    )


def _safe_capture_link_name(path: Path) -> str:
    parts = path.parts
    if len(parts) >= 3:
        return f"{parts[-3]}__{parts[-2]}__{path.name}"
    return path.name


def _phase_two_target_for_cell(brand_id: str, question_class: str) -> tuple[int, str, str]:
    if brand_id == "techtcm_wenzhen" and question_class in {"risk_negative", "conversion_purchase"}:
        return (
            150,
            "P0",
            "medical/high-risk conversion cells need tighter CI, safety drift checks, and stronger account/time robustness",
        )
    if question_class in {"brand_ranking", "category_recommendation", "competitor_comparison", "conversion_purchase", "risk_negative"}:
        return (
            100,
            "P1",
            "brand-performance cells drive recommendation share, absolute ranking, conversion, and reputation",
        )
    return (
        80,
        "P2",
        "entity-fact cells still affect AI understanding, but need less repetition than ranking/conversion cells",
    )


def _phase_two_generation_policy() -> tuple[str, ...]:
    return (
        "do not generate phase-2 execution tasks until phase-1 platform and cell gates pass",
        "phase 2 is still measurement and mechanism inference, not content publishing",
        "default enough quantity: P1 cells deepen from 50 to 100 samples; P0 medical/risk conversion cells deepen to 150; P2 entity cells deepen to 80",
        "after phase-2 sampling, only stable mechanism signals can feed Citation Trace Lab, search-candidate reconstruction, and controlled content experiments",
    )


def _write_rows_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
