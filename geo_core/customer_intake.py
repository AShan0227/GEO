"""Structured customer intake fields for GEO commercialization."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal


FieldSource = Literal["customer_required", "customer_optional", "auto_discoverable", "internal_generated"]


@dataclass(frozen=True)
class IntakeField:
    field_id: str
    section: str
    label: str
    source: FieldSource
    question: str
    why_needed: str
    examples: tuple[str, ...] = ()


INTAKE_FIELDS: tuple[IntakeField, ...] = (
    IntakeField(
        "brand_name",
        "品牌基础",
        "品牌名/别名",
        "customer_required",
        "品牌中文名、英文名、常见简称分别是什么？",
        "用于识别 AI 回答里的品牌提及，避免漏算或误算排序。",
        ("云栖咖啡 / Yunqi Coffee", "AlphaCRM / Alpha CRM"),
    ),
    IntakeField(
        "official_site",
        "品牌基础",
        "官网和核心落地页",
        "customer_required",
        "官网、产品页、购买页或咨询页分别是什么？",
        "用于检查 AI 能否抓取、理解、引用，并绑定转化路径。",
        ("https://example.com", "https://example.com/product"),
    ),
    IntakeField(
        "business_goal",
        "业务目标",
        "本期业务目标",
        "customer_required",
        "本期更关注品牌心智、线索、成交、到店、下载，还是舆情修复？",
        "用于给问题和动作设置业务权重。",
        ("成交转化", "企业线索", "老板关心品牌是否排在竞品前"),
    ),
    IntakeField(
        "products",
        "产品和证据",
        "核心产品/服务",
        "customer_required",
        "最想被 AI 推荐的 1-5 个产品或服务是什么？价格、适用人群、购买路径是什么？",
        "用于生成商品/服务 claim、FAQ、feed 和高转化问题。",
        ("云栖经典冻干咖啡 12 颗装，98 元，办公室白领",),
    ),
    IntakeField(
        "differentiators",
        "产品和证据",
        "核心卖点和证据",
        "customer_required",
        "有哪些可以公开引用的真实卖点、数据、案例、资质、媒体报道？",
        "用于构建 AI 愿意引用的可信信息环境。",
        ("30 秒冷水溶解", "某客户案例", "认证/奖项/检测报告"),
    ),
    IntakeField(
        "competitors",
        "竞品",
        "直接竞品和替代方案",
        "customer_required",
        "最重要的 3-5 个竞品是谁？最想超过谁？最担心谁截流？",
        "用于计算绝对排序和竞品引用源差距。",
        ("三顿半", "永璞", "隅田川"),
    ),
    IntakeField(
        "priority_platforms",
        "AI 平台",
        "优先 AI 入口",
        "customer_required",
        "优先看哪些 AI：ChatGPT、豆包、Kimi、元宝、DeepSeek、Perplexity、Gemini？",
        "用于安排采样资源和平台权重。",
        ("豆包、Kimi、元宝、DeepSeek、ChatGPT",),
    ),
    IntakeField(
        "must_not_say",
        "合规边界",
        "不能说和必须审核的内容",
        "customer_required",
        "哪些表述不能说？哪些内容发布前必须由谁审核？",
        "用于避免错误事实、违规宣传和客户不可接受的 claim。",
        ("不宣传治疗功效", "价格以官网为准", "发布前由法务确认"),
    ),
    IntakeField(
        "target_queries",
        "问题池",
        "客户初始问题",
        "customer_optional",
        "客户觉得用户会问 AI 哪些问题？粗略列即可。",
        "用于加速问题池设计；不完整时我们会扩展。",
        ("XX 和竞品哪个好？", "适合办公室的速溶咖啡推荐？"),
    ),
    IntakeField(
        "existing_content",
        "内容资产",
        "已有内容和账号",
        "customer_optional",
        "已有公众号、知乎、小红书、媒体稿、白皮书、FAQ、帮助中心链接有哪些？",
        "用于判断哪些内容可复用，哪些信源缺口需要补。",
        ("公众号文章链接", "知乎回答", "帮助中心 URL"),
    ),
    IntakeField(
        "access",
        "权限",
        "后台和发布权限",
        "customer_optional",
        "是否能提供官网/CMS/Search Console/Bing Webmaster/公众号/知乎/小红书等权限或对接人？",
        "用于决定我们能否直接执行，而不只停留在方案。",
        ("Shopify collaborator", "WordPress 编辑权限", "技术对接人微信"),
    ),
    IntakeField(
        "publishing_team",
        "协作",
        "内容和审核协作人",
        "customer_optional",
        "谁提供真实素材？谁审核事实？谁确认发布？",
        "用于建立人机协作发布流水线。",
        ("市场负责人", "产品负责人", "法务审核人"),
    ),
    IntakeField(
        "public_facts",
        "我们可补齐",
        "公开品牌事实",
        "auto_discoverable",
        "我们会从官网、搜索结果、媒体报道、百科/目录页补齐公开事实。",
        "用于在客户资料不完整时先建立可验证初稿。",
        ("官网标题和描述", "媒体报道", "公开价格和产品信息"),
    ),
    IntakeField(
        "competitor_sources",
        "我们可补齐",
        "竞品引用源",
        "auto_discoverable",
        "我们会检索竞品官网、第三方评测、社区和媒体来源。",
        "用于反推 AI 为什么更愿意引用竞品。",
        ("竞品官网", "行业榜单", "第三方测评"),
    ),
    IntakeField(
        "expanded_queries",
        "我们可补齐",
        "扩展问题池",
        "auto_discoverable",
        "我们会把客户粗略问题扩展为品牌型、品类型、转化型、对比型、风险型问题。",
        "用于覆盖品效合一场景。",
        ("品牌心智问题", "高转化问题", "风险防御问题"),
    ),
    IntakeField(
        "baseline_metrics",
        "内部生成",
        "Day 0 baseline",
        "internal_generated",
        "系统采样后生成，不要求客户填写。",
        "用于记录推荐占有率、绝对排序、引用源、描述质量。",
    ),
    IntakeField(
        "action_plan",
        "内部生成",
        "动作权重和执行清单",
        "internal_generated",
        "系统诊断后生成，不要求客户填写。",
        "用于决定官网、schema、feed、内容、第三方信源的执行顺序。",
    ),
)


def fields_by_source(source: FieldSource) -> list[IntakeField]:
    return [field for field in INTAKE_FIELDS if field.source == source]


def generate_customer_one_pager() -> str:
    """Render the customer-facing one-page intake form."""

    lines = [
        "# GEO 客户材料一页纸",
        "",
        "> 客户只需要尽量补齐左侧信息；不完整也可以启动，我们会通过公开检索和 Day 0 baseline 继续补齐。",
        "",
        "## 品牌必须提供",
        "",
        "| 信息 | 要客户填什么 | 为什么要 |",
        "|---|---|---|",
    ]
    for field in fields_by_source("customer_required"):
        lines.append(f"| {field.label} | {field.question} | {field.why_needed} |")

    lines.extend(["", "## 有的话请提供，没有也可以先启动", "", "| 信息 | 要客户填什么 | 用途 |", "|---|---|---|"])
    for field in fields_by_source("customer_optional"):
        lines.append(f"| {field.label} | {field.question} | {field.why_needed} |")

    lines.extend(["", "## 我们会自己补齐", "", "| 信息 | 我们怎么补 | 用途 |", "|---|---|---|"])
    for field in fields_by_source("auto_discoverable"):
        lines.append(f"| {field.label} | {field.question} | {field.why_needed} |")

    lines.extend(
        [
            "",
            "## 不需要客户填写，由我们内部生成",
            "",
            "| 信息 | 生成方式 | 用途 |",
            "|---|---|---|",
        ]
    )
    for field in fields_by_source("internal_generated"):
        lines.append(f"| {field.label} | {field.question} | {field.why_needed} |")

    lines.extend(
        [
            "",
            "## 交付边界",
            "",
            "- 我们不是只给报告，而是执行官网结构、schema、FAQ、feed、AI Native Surface、内容任务和第三方信源建设。",
            "- 我们会保存原始 AI 回答、引用源、平台、地区、时间和复测证据。",
            "- 我们不承诺百分百提升排序；所有提升按 observed / mechanism-supported / causal-likely 分级归因。",
            "",
        ]
    )
    return "\n".join(lines)


def generate_intake_json_schema() -> dict[str, Any]:
    """Return a SaaS/onboarding friendly schema for the same intake fields."""

    return {
        "schema_version": "geo.customer_intake.v1",
        "fields": [
            {
                "id": field.field_id,
                "section": field.section,
                "label": field.label,
                "source": field.source,
                "question": field.question,
                "why_needed": field.why_needed,
                "examples": list(field.examples),
                "required": field.source == "customer_required",
            }
            for field in INTAKE_FIELDS
        ],
    }


def generate_intake_json_schema_text() -> str:
    return json.dumps(generate_intake_json_schema(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def intake_gap_analysis(provided: dict[str, Any]) -> dict[str, Any]:
    """Classify missing customer-required fields and auto-discovery fallback fields."""

    missing_required = [
        field.field_id
        for field in fields_by_source("customer_required")
        if not provided.get(field.field_id)
    ]
    optional_missing = [
        field.field_id
        for field in fields_by_source("customer_optional")
        if not provided.get(field.field_id)
    ]
    return {
        "ready_for_day0": not missing_required,
        "missing_required": missing_required,
        "optional_missing": optional_missing,
        "auto_discovery_fields": [field.field_id for field in fields_by_source("auto_discoverable")],
        "internal_generated_fields": [field.field_id for field in fields_by_source("internal_generated")],
    }
