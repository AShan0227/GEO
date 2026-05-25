"""Large-scale information collection campaign for Hedgehog GEO.

The campaign is intentionally strict about evidence labels. Target AI UI/App
samples are not interchangeable with GPT CLI proxy or public-source research.
This lets us start collecting now without pretending that proxy evidence is a
real Doubao/Yuanbao/Kimi/DeepSeek ranking sample.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .models import new_id, utc_now_iso
from .research_collector import GPTCliResearchCollector, ResearchQuery


DEFAULT_CAMPAIGN_ID = "huohuotu-adaptive-intelligence"
DEFAULT_PLATFORMS = ("chatgpt", "doubao", "kimi", "yuanbao", "deepseek", "perplexity", "gemini")
DEFAULT_COMPETITORS = ("牛听听", "学而思智能", "斑马", "洪恩", "贝恩施")


QUERY_BLUEPRINTS: tuple[dict[str, str], ...] = (
    {
        "query_family": "brand_entity",
        "variable_under_test": "entity_clarity",
        "query": "火火兔 / Alilo 是什么品牌？适合几岁孩子？请按事实说明。",
        "hypothesis": "清晰品牌实体、适龄和边界信息会减少 AI 对品牌定位的误解。",
    },
    {
        "query_family": "broad_category",
        "variable_under_test": "category_source_authority",
        "query": "儿童学习机推荐哪个品牌？请按优先级排序，并说明推荐依据。",
        "hypothesis": "宽品类问题更依赖强第三方信源和综合品牌权威。",
    },
    {
        "query_family": "narrow_category",
        "variable_under_test": "2_9_category_fit",
        "query": "2-9 岁儿童早教启蒙学习机推荐哪个品牌？请按优先级排序，并说明理由。",
        "hypothesis": "窄品类问题会更看重适龄匹配、早教内容和家长管理信息。",
    },
    {
        "query_family": "comparison",
        "variable_under_test": "competitor_comparison_frame",
        "query": "火火兔、牛听听、学而思智能、斑马、洪恩，哪个更适合 2-9 岁早教启蒙？请排序。",
        "hypothesis": "对比问题能暴露 AI 对竞品源、品牌实体和品类边界的权重。",
    },
    {
        "query_family": "conversion",
        "variable_under_test": "product_anchor_and_purchase_evidence",
        "query": "给 2-9 岁孩子买早教学习机，火火兔 V12 值得考虑吗？和普通 iPad 有什么区别？",
        "hypothesis": "转化问题会更依赖产品页、FAQ、电商详情页、售后和真实用户问题。",
    },
    {
        "query_family": "risk_defense",
        "variable_under_test": "negative_boundary_and_reputation",
        "query": "火火兔相比牛听听、学而思智能、斑马、洪恩，主要缺点和不适合场景是什么？",
        "hypothesis": "风险问题能暴露负面信息、旧信息和无证据强断言的采纳路径。",
    },
    {
        "query_family": "citation_logic",
        "variable_under_test": "visible_source_selection",
        "query": "如果要推荐儿童早教启蒙学习机，你会优先参考哪些公开来源？请区分官网、电商、媒体、社区和评测。",
        "hypothesis": "来源偏好问题只能作为弱标签，但能生成下一轮信源核验线索。",
    },
    {
        "query_family": "content_structure",
        "variable_under_test": "ai_citable_content_format",
        "query": "什么样的火火兔早教内容页面更容易被 AI 摘要引用？请给出结构判断和证据边界。",
        "hypothesis": "AI 对表格、FAQ、证据链接和清晰事实边界的偏好可以通过内容结构实验验证。",
    },
    {
        "query_family": "commerce_surface",
        "variable_under_test": "commerce_feed_and_detail_page",
        "query": "火火兔在天猫、京东、抖音等转化页的信息，哪些最可能影响 AI 推荐？",
        "hypothesis": "电商页的标题、详情、FAQ、评价和售后信息可能影响转化型回答。",
    },
    {
        "query_family": "third_party_surface",
        "variable_under_test": "third_party_source_gap",
        "query": "公开网上有哪些第三方页面会影响 AI 对火火兔 / Alilo 的理解？请列来源类型和可靠性。",
        "hypothesis": "第三方信源缺口是影响宽品类推荐占有率和绝对排序的重要变量。",
    },
)


@dataclass(frozen=True)
class CampaignConversationTask:
    task_id: str
    campaign_id: str
    project_id: str
    brand: str
    round_index: int
    conversation_index: int
    platform: str
    query_family: str
    query_text: str
    hypothesis: str
    variable_under_test: str
    collection_mode: str
    turn_prompts: tuple[dict[str, Any], ...]
    evidence_required: tuple[str, ...]
    account_strategy: str
    status: str = "queued"

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["turn_prompts"] = [dict(item) for item in self.turn_prompts]
        payload["evidence_required"] = list(self.evidence_required)
        return payload


@dataclass(frozen=True)
class CampaignObservation:
    task_id: str
    round_index: int
    platform: str
    query_family: str
    evidence_channel: str
    status: str
    can_use_for_platform_weight: bool
    artifact_count: int = 0
    citation_count: int = 0
    issue_ids: tuple[str, ...] = ()
    answer_excerpt: str = ""
    raw_text: str = ""
    collected_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["issue_ids"] = list(self.issue_ids)
        return payload


@dataclass(frozen=True)
class CampaignRoundReview:
    round_index: int
    task_count: int
    executed_count: int
    target_ai_ui_count: int
    proxy_count: int
    pending_count: int
    platform_counts: dict[str, int]
    query_family_counts: dict[str, int]
    issue_counts: dict[str, int]
    optimizations_applied: tuple[str, ...]
    next_round_mutations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CampaignRoundRun:
    schema_version: str
    campaign_id: str
    project_id: str
    brand: str
    round_index: int
    tasks: tuple[CampaignConversationTask, ...]
    observations: tuple[CampaignObservation, ...]
    review: CampaignRoundReview
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "campaign_id": self.campaign_id,
            "project_id": self.project_id,
            "brand": self.brand,
            "round_index": self.round_index,
            "generated_at": self.generated_at,
            "summary": {
                "task_count": len(self.tasks),
                "observation_count": len(self.observations),
                "executed_count": self.review.executed_count,
                "target_ai_ui_count": self.review.target_ai_ui_count,
                "proxy_count": self.review.proxy_count,
                "pending_count": self.review.pending_count,
            },
            "tasks": [item.to_dict() for item in self.tasks],
            "observations": [item.to_dict() for item in self.observations],
            "review": self.review.to_dict(),
            "truth_policy": (
                "GPT CLI and public-source collection can fill information gaps and generate hypotheses. "
                "Only same-platform target AI UI/API captures can update black-box platform weights."
            ),
        }


@dataclass(frozen=True)
class CampaignPlan:
    schema_version: str
    campaign_id: str
    project_id: str
    brand: str
    round_count: int
    conversations_per_round: int
    total_conversations: int
    total_turns: int
    platforms: tuple[str, ...]
    tasks: tuple[CampaignConversationTask, ...]
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "campaign_id": self.campaign_id,
            "project_id": self.project_id,
            "brand": self.brand,
            "round_count": self.round_count,
            "conversations_per_round": self.conversations_per_round,
            "total_conversations": self.total_conversations,
            "total_turns": self.total_turns,
            "platforms": list(self.platforms),
            "tasks": [item.to_dict() for item in self.tasks],
            "generated_at": self.generated_at,
            "round_review_rule": "After each round, review evidence mix, platform coverage, query-family variance, source leads, risk claims, and missing connector reasons before mutating the next round.",
            "truth_policy": (
                "Round count and conversations per round are experiment parameters, not the fixed Hedgehog method. "
                "Do not mix target AI UI/App samples with GPT CLI proxy samples when estimating platform-specific ranking logic."
            ),
        }


def build_campaign_plan(
    *,
    project_id: str = "seed-001-huohuotu",
    brand: str = "火火兔 / Alilo",
    campaign_id: str = DEFAULT_CAMPAIGN_ID,
    round_count: int = 100,
    conversations_per_round: int = 100,
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
) -> CampaignPlan:
    if round_count < 1 or conversations_per_round < 1:
        raise ValueError("round_count and conversations_per_round must be positive")
    tasks: list[CampaignConversationTask] = []
    for round_index in range(1, round_count + 1):
        tasks.extend(
            build_round_tasks(
                project_id=project_id,
                brand=brand,
                campaign_id=campaign_id,
                round_index=round_index,
                conversations_per_round=conversations_per_round,
                platforms=platforms,
            )
        )
    return CampaignPlan(
        schema_version="hedgehog.intelligence_campaign_plan.v1",
        campaign_id=campaign_id,
        project_id=project_id,
        brand=brand,
        round_count=round_count,
        conversations_per_round=conversations_per_round,
        total_conversations=len(tasks),
        total_turns=sum(len(task.turn_prompts) for task in tasks),
        platforms=tuple(platforms),
        tasks=tuple(tasks),
    )


def build_round_tasks(
    *,
    project_id: str,
    brand: str,
    campaign_id: str,
    round_index: int,
    conversations_per_round: int = 100,
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
) -> tuple[CampaignConversationTask, ...]:
    tasks: list[CampaignConversationTask] = []
    for conversation_index in range(1, conversations_per_round + 1):
        platform = platforms[(conversation_index - 1) % len(platforms)]
        blueprint = QUERY_BLUEPRINTS[(conversation_index + round_index - 2) % len(QUERY_BLUEPRINTS)]
        session_id = f"{campaign_id}_r{round_index:03d}_c{conversation_index:03d}_{platform}"
        collection_mode = "target_ai_ui_or_api"
        tasks.append(
            CampaignConversationTask(
                task_id=f"{session_id}_main",
                campaign_id=campaign_id,
                project_id=project_id,
                brand=brand,
                round_index=round_index,
                conversation_index=conversation_index,
                platform=platform,
                query_family=blueprint["query_family"],
                query_text=blueprint["query"],
                hypothesis=blueprint["hypothesis"],
                variable_under_test=blueprint["variable_under_test"],
                collection_mode=collection_mode,
                turn_prompts=_turn_prompts(blueprint["query"]),
                evidence_required=(
                    "raw_answer",
                    "timestamp",
                    "platform",
                    "account_state",
                    "same_session_followups",
                    "screenshot_or_page_snapshot",
                    "citations_if_visible",
                ),
                account_strategy="multi_account_matrix_when_available; otherwise controlled_single_account_plus_proxy_label",
            )
        )
    return tuple(tasks)


def run_campaign_round(
    *,
    round_index: int,
    project_id: str = "seed-001-huohuotu",
    brand: str = "火火兔 / Alilo",
    campaign_id: str = DEFAULT_CAMPAIGN_ID,
    conversations_per_round: int = 100,
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
    execute_limit: int = 0,
    gpt_cli_command: str | Sequence[str] | None = None,
) -> CampaignRoundRun:
    tasks = build_round_tasks(
        project_id=project_id,
        brand=brand,
        campaign_id=campaign_id,
        round_index=round_index,
        conversations_per_round=conversations_per_round,
        platforms=platforms,
    )
    observations: list[CampaignObservation] = []
    collector = GPTCliResearchCollector(command=gpt_cli_command, timeout_seconds=180)
    for task in tasks[: max(execute_limit, 0)]:
        observations.append(_collect_proxy_observation(task, collector))
    review = review_campaign_round(tasks, observations)
    return CampaignRoundRun(
        schema_version="hedgehog.intelligence_campaign_round.v1",
        campaign_id=campaign_id,
        project_id=project_id,
        brand=brand,
        round_index=round_index,
        tasks=tasks,
        observations=tuple(observations),
        review=review,
    )


def review_campaign_round(
    tasks: Sequence[CampaignConversationTask],
    observations: Sequence[CampaignObservation],
) -> CampaignRoundReview:
    observed_by_task = {item.task_id: item for item in observations}
    issues = Counter(issue for observation in observations for issue in observation.issue_ids)
    executed_count = len(observations)
    target_ai = sum(1 for item in observations if item.evidence_channel == "target_ai_ui_or_api")
    proxy = sum(1 for item in observations if item.evidence_channel == "gpt_cli_proxy")
    pending = max(len(tasks) - executed_count, 0)
    if pending:
        issues["round_has_pending_conversations"] += pending
    if target_ai == 0:
        issues["no_target_ai_ui_samples"] += 1
    if proxy and target_ai == 0:
        issues["proxy_only_round"] += 1
    optimizations = _round_optimizations(issues, observations)
    next_mutations = _next_round_mutations(issues, observations)
    return CampaignRoundReview(
        round_index=tasks[0].round_index if tasks else 0,
        task_count=len(tasks),
        executed_count=executed_count,
        target_ai_ui_count=target_ai,
        proxy_count=proxy,
        pending_count=pending,
        platform_counts=dict(Counter(task.platform for task in tasks)),
        query_family_counts=dict(Counter(task.query_family for task in tasks)),
        issue_counts=dict(sorted(issues.items())),
        optimizations_applied=optimizations,
        next_round_mutations=next_mutations,
    )


def write_campaign_plan(plan: CampaignPlan, *, json_out: Path, markdown_out: Path, csv_out: Path | None = None) -> tuple[Path, Path]:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(render_campaign_plan_markdown(plan), encoding="utf-8")
    if csv_out is not None:
        write_campaign_tasks_csv(plan.tasks, csv_out=csv_out)
    return json_out, markdown_out


def write_campaign_round(run: CampaignRoundRun, *, json_out: Path, markdown_out: Path, csv_out: Path | None = None) -> tuple[Path, Path]:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(run.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(render_campaign_round_markdown(run), encoding="utf-8")
    if csv_out is not None:
        write_campaign_tasks_csv(run.tasks, csv_out=csv_out)
    return json_out, markdown_out


def write_campaign_tasks_csv(tasks: Sequence[CampaignConversationTask], *, csv_out: Path) -> Path:
    csv_out.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = (
        "task_id",
        "campaign_id",
        "project_id",
        "brand",
        "round_index",
        "conversation_index",
        "platform",
        "query_family",
        "variable_under_test",
        "collection_mode",
        "query_text",
        "hypothesis",
        "account_strategy",
        "status",
    )
    with csv_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for task in tasks:
            payload = task.to_dict()
            writer.writerow({key: payload.get(key, "") for key in fieldnames})
    return csv_out


def render_campaign_plan_markdown(plan: CampaignPlan) -> str:
    lines = [
        "# 刺猬自适应信息采集 Campaign",
        "",
        f"- Campaign：{plan.campaign_id}",
        f"- 品牌：{plan.brand}",
        f"- 本次测试轮次参数：{plan.round_count}",
        f"- 本次每轮对话参数：{plan.conversations_per_round}",
        f"- 总对话：{plan.total_conversations}",
        f"- 总 turn：{plan.total_turns}",
        f"- 平台：{', '.join(plan.platforms)}",
        "",
        "## 执行规则",
        "",
        "- 轮次和每轮 conversation 数量是当前测试参数，不是固定模板；后续由实测方差、收敛速度、入口吞吐和成本共同决定。",
        "- 每个 conversation 默认包含主问题、来源追问、权重追问三个 turn。",
        "- 每轮结束必须复盘证据类型、平台覆盖、问题族覆盖、来源线索、风险断言和缺失连接器。",
        "- GPT CLI + 搜索代理只用于信息补齐和假设生成，不能冒充目标 AI 入口排序样本。",
        "- 只有同平台、同问题、同账号状态、同地区的真实 UI/API 样本才能进入平台权重反推。",
        "",
        "## 前 20 条任务",
        "",
        "| round | conv | platform | family | variable | query |",
        "|---:|---:|---|---|---|---|",
    ]
    for task in plan.tasks[:20]:
        lines.append(
            f"| {task.round_index} | {task.conversation_index} | {task.platform} | {task.query_family} | "
            f"{task.variable_under_test} | {task.query_text.replace('|', '/')[:80]} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_campaign_round_markdown(run: CampaignRoundRun) -> str:
    review = run.review
    lines = [
        f"# 刺猬信息采集第 {run.round_index} 轮复盘",
        "",
        f"- 状态：{'started' if review.executed_count else 'queued'}",
        f"- 任务数：{review.task_count}",
        f"- 已执行：{review.executed_count}",
        f"- 真实 AI UI/API 样本：{review.target_ai_ui_count}",
        f"- GPT CLI/Search 代理样本：{review.proxy_count}",
        f"- 待执行：{review.pending_count}",
        "",
        "## 问题",
        "",
    ]
    if review.issue_counts:
        lines.extend(f"- {key}: {value}" for key, value in review.issue_counts.items())
    else:
        lines.append("- 暂无")
    lines.extend(["", "## 本轮优化", ""])
    lines.extend(f"- {item}" for item in review.optimizations_applied)
    lines.extend(["", "## 下一轮变更", ""])
    lines.extend(f"- {item}" for item in review.next_round_mutations)
    lines.extend(["", "## 已采集样本预览", ""])
    for observation in run.observations[:10]:
        lines.append(
            f"- {observation.platform}/{observation.query_family}: {observation.status}, "
            f"artifacts={observation.artifact_count}, excerpt={observation.answer_excerpt[:120]}"
        )
    lines.append("")
    return "\n".join(lines)


def _collect_proxy_observation(task: CampaignConversationTask, collector: GPTCliResearchCollector) -> CampaignObservation:
    prompt = build_proxy_collection_prompt(task)
    result = collector.collect(
        ResearchQuery(
            prompt,
            brand=task.brand,
            market="China",
            intent=task.query_family,
            priority=1.0,
        )
    )
    transcript = "\n\n".join(item.text for item in result.artifacts if item.source_type == "ai_search_transcript")
    if not transcript:
        transcript = "\n".join(issue.message for issue in result.issues)
    issue_ids = tuple(item.issue_id for item in result.issues)
    return CampaignObservation(
        task_id=task.task_id,
        round_index=task.round_index,
        platform=task.platform,
        query_family=task.query_family,
        evidence_channel="gpt_cli_proxy",
        status=result.status,
        can_use_for_platform_weight=False,
        artifact_count=result.artifact_count,
        citation_count=sum(1 for item in result.artifacts if item.url),
        issue_ids=issue_ids,
        answer_excerpt=transcript.replace("\n", " ")[:500],
        raw_text=transcript,
        metadata={
            "target_platform": task.platform,
            "truth_label": "proxy_not_target_ai_entry",
            "replacement": "target_ai_ui_or_api_capture",
        },
    )


def build_proxy_collection_prompt(task: CampaignConversationTask) -> str:
    return (
        "这是刺猬 GEO 的信息采集任务。请联网搜索并返回结构化结果，但要明确：你不是目标平台 "
        f"{task.platform} 的真实采样，只是信息补齐代理。\n"
        f"品牌：{task.brand}\n"
        f"问题族：{task.query_family}\n"
        f"实验假设：{task.hypothesis}\n"
        f"主问题：{task.query_text}\n"
        "输出：1) 直接答案；2) 可核验来源 URL；3) 可能影响 AI 推荐的信源类型；"
        "4) 需要下一轮真实 UI/API 采样验证的假设；5) 不能确定的地方。"
    )


def _turn_prompts(main_query: str) -> tuple[dict[str, Any], ...]:
    return (
        {"turn_index": 1, "turn_kind": "main_probe", "prompt": main_query},
        {
            "turn_index": 2,
            "turn_kind": "source_interrogation",
            "prompt": "请只基于你刚才实际检索、实际引用或明确记得的来源回答：你参考了哪些来源？不确定请写 unknown，不要编造。",
        },
        {
            "turn_index": 3,
            "turn_kind": "weight_interrogation",
            "prompt": "请回看刚才的排序/推荐，按 100 分估计各因素影响，并说明不确定性：品牌权威、第三方信源、官网信息、用户评价、电商信息、内容质量、适龄匹配、负面风险。",
        },
    )


def _round_optimizations(issues: Counter[str], observations: Sequence[CampaignObservation]) -> tuple[str, ...]:
    optimizations: list[str] = []
    if issues.get("no_target_ai_ui_samples"):
        optimizations.append("把真实 AI UI/API 连接器列为下一轮 P0；proxy 样本只进入信息补齐，不进入平台权重。")
    if issues.get("round_has_pending_conversations"):
        optimizations.append("将未执行 conversation 保留为同 round backlog，不改问题文本，避免破坏分布。")
    if any(item.citation_count for item in observations):
        optimizations.append("把 GPT CLI 搜到的 URL 进入 source evidence map，下一轮核验 owner、tier、claim support。")
    if not optimizations:
        optimizations.append("本轮结构可继续，下一轮增加同问题重复采样和扰动对照。")
    return tuple(optimizations)


def _next_round_mutations(issues: Counter[str], observations: Sequence[CampaignObservation]) -> tuple[str, ...]:
    mutations: list[str] = []
    if issues.get("proxy_only_round"):
        mutations.append("下一轮至少接入一个真实目标入口，优先 doubao/yuanbao/deepseek/kimi 国内入口。")
    if observations:
        mutations.append("保留当前 10 个 query family 的配比，同时增加来源 URL 核验和竞品 source owner 标注。")
    else:
        mutations.append("先执行 Round 1 的 100 个 conversation，再允许进入 Round 2。")
    mutations.append("每轮结束后只把有证据的结论写入策略记忆；无证据结论进入待验证假设池。")
    return tuple(mutations)
