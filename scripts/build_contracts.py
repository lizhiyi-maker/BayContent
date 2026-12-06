"""生成 contracts/schemas 与 contracts/examples，以及 data/ 种子数据。

用法：python scripts/build_contracts.py
单一事实来源：示例由 Pydantic 模型校验后写出，手改 JSON 会与模型漂移。
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pydantic import BaseModel  # noqa: E402

from ai.facts import extract_facts  # noqa: E402
from ai.models import (  # noqa: E402
    MODELS,
    Brief,
    CheckResult,
    ClaimEvidence,
    ContentDraft,
    ContentFields,
    Cutout,
    ErrorBody,
    ErrorResponse,
    Fact,
    FidelityResult,
    FidelityThresholds,
    ImageCandidate,
    ImagesResponse,
    Insight,
    InsightExcerpt,
    Job,
    JobArtifactsResponse,
    JobCreateResponse,
    JobNode,
    PatchFactsResponse,
    Product,
    ProductCreateResponse,
    ProductGetResponse,
    ProductImage,
    ProductImages,
    Rule,
    Scenario,
    SourceFile,
    StrategyNote,
    Target,
    Term,
)

EXAMPLES = ROOT / "contracts" / "examples"
SCHEMAS = ROOT / "contracts" / "schemas"
DATA = ROOT / "data"
TODAY = date(2026, 12, 2)
NOW = datetime(2026, 12, 2, 10, 0, 0)

PRODUCT_ID = "sku-demo-01"


def dump(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = obj.model_dump(mode="json") if isinstance(obj, BaseModel) else obj
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------- 事实 ----------------
def build_facts() -> list[Fact]:
    """直接跑真实的 extract_facts，保证示例与解析结果永远一致。"""
    seed = DATA / "products" / "supplier-sheet-v1.csv"
    facts = extract_facts([SourceFile(filename=seed.name, content=seed.read_bytes())])
    # 示例展示的是「人工确认后」的状态；parser 产出的是 extracted
    return [f.model_copy(update={"verification": "seller_confirmed"})
            if f.verification == "extracted" else f for f in facts]


# ---------------- 规则（占位，必须由 C 核验替换） ----------------
UNVERIFIED = "【占位·待核验】正式演示前必须替换为官方原文，未核验规则不得作为阻断依据。"


def build_rules() -> list[Rule]:
    return [
        Rule(rule_id="amz-us-claim-003", platform="amazon", marketplace="US", category="home_storage",
             locale="en-US", source_url="https://sellercentral.amazon.com/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="block", check_type="claim_requires_evidence", params=None),
        Rule(rule_id="amz-us-title-len", platform="amazon", marketplace="US", category="home_storage",
             locale="en-US", source_url="https://sellercentral.amazon.com/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="warn", check_type="max_length", params={"field": "title", "max_chars": 200}),
        Rule(rule_id="amz-jp-title-len", platform="amazon", marketplace="JP", category="home_storage",
             locale="ja-JP", source_url="https://sellercentral.amazon.co.jp/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="block", check_type="max_length", params={"field": "title", "max_chars": 50}),
        Rule(rule_id="amz-us-unit-format", platform="amazon", marketplace="US", category="home_storage",
             locale="en-US", source_url="https://sellercentral.amazon.com/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="warn", check_type="unit_format", params={"primary_unit": "imperial"}),
        Rule(rule_id="amz-us-forbidden-term", platform="amazon", marketplace="US", category="home_storage",
             locale="en-US", source_url="https://sellercentral.amazon.com/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="block", check_type="forbidden_term",
             params={"terms": ["antibacterial", "100%", "best seller"]}),
        Rule(rule_id="amz-us-image-bg", platform="amazon", marketplace="US", category="home_storage",
             locale="en-US", source_url="https://sellercentral.amazon.com/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="block", check_type="image_bg_white", params={"background": "pure_white"}),
        Rule(rule_id="amz-us-image-fill", platform="amazon", marketplace="US", category="home_storage",
             locale="en-US", source_url="https://sellercentral.amazon.com/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="warn", check_type="image_fill_ratio", params={"min_ratio": 0.85}),
        Rule(rule_id="amz-jp-image-text", platform="amazon", marketplace="JP", category="home_storage",
             locale="ja-JP", source_url="https://sellercentral.amazon.co.jp/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="block", check_type="image_no_text", params=None),
        Rule(rule_id="amz-jp-localize-001", platform="amazon", marketplace="JP", category="home_storage",
             locale="ja-JP", source_url="https://sellercentral.amazon.co.jp/help/hub/reference/external/",
             source_excerpt=UNVERIFIED, effective_at="unknown", retrieved_at=TODAY, version=1,
             severity="warn", check_type="semantic", params=None),
    ]


# ---------------- 洞察卡（模拟，必须替换） ----------------
def build_insights() -> list[Insight]:
    return [
        Insight(insight_id="ins-01", topic="小户型桌面整理",
                summary="桌面窄的用户更在意竖向收纳和取用顺手",
                excerpts=[InsightExcerpt(text="桌面太窄，东西只能往上叠，平面根本摊不开。",
                                         url="https://example.local/ins-01", author="匿名（模拟）")],
                retrieved_at=TODAY,
                region_applicability={"CN": "direct", "JP": "hypothesis", "US": "hypothesis"},
                confidence="medium", validated_by=[], data_label="simulated"),
        Insight(insight_id="ins-02", topic="显示器下方空间",
                summary="显示器下方放矮架可以收纳又不挡视线",
                excerpts=[InsightExcerpt(text="显示器底下空着一大块，放个矮架子反而顺手。",
                                         url="https://example.local/ins-02", author="匿名（模拟）")],
                retrieved_at=TODAY,
                region_applicability={"CN": "direct", "JP": "hypothesis", "US": "hypothesis"},
                confidence="medium", validated_by=[], data_label="simulated"),
        Insight(insight_id="ins-03", topic="日本居家收纳",
                summary="日本小户型内容里『省スペース』『すき間』是高频表达，但未由日本站评论验证",
                excerpts=[InsightExcerpt(text="ワンルームだと、すき間をどう使うかが焦点になる。",
                                         url="https://example.local/ins-03", author="匿名（模拟）")],
                retrieved_at=TODAY,
                region_applicability={"CN": "not_applicable", "JP": "hypothesis", "US": "not_applicable"},
                confidence="low", validated_by=[], data_label="simulated"),
    ]


# ---------------- 简报 ----------------
def build_briefs() -> tuple[Brief, Brief]:
    us = Brief(
        brief_id="brief-001", product_id=PRODUCT_ID, product_version=1,
        platform="amazon", market="US", locale="en-US",
        audience_hypothesis="在家办公、桌面进深不足 60 cm 的人",
        scenarios=[
            Scenario(text="small desk, monitor in the middle", basis="insight", ref="ins-02", status="hypothesis"),
            Scenario(text="vertical storage instead of floor space", basis="insight", ref="ins-01", status="hypothesis"),
            Scenario(text="inches first, centimeters in parentheses", basis="market_convention", ref=None, status="validated"),
        ],
        terminology=[Term(zh="收纳架", target="desk organizer", source="brand_glossary"),
                     Term(zh="两层", target="2-tier", source="brand_glossary")],
        units="metric_with_imperial", tone="简洁、讲实用，不堆形容词",
        forbidden_claims=["抗菌", "环保认证", "治疗颈椎病"],
        uncertainties=["缺少美国站评论来验证“窄桌面”这一诉求", "关键词无真实搜索量数据"],
        image_scene_prompt="bright home office desk with a laptop and monitor, morning daylight, "
                           "neutral wall, shallow depth of field; do not alter the product itself",
    )
    jp = Brief(
        brief_id="brief-002", product_id=PRODUCT_ID, product_version=1,
        platform="amazon", market="JP", locale="ja-JP",
        audience_hypothesis="ワンルーム・狭いデスクで在宅勤務する人",
        scenarios=[
            Scenario(text="省スペース", basis="insight", ref="ins-03", status="hypothesis"),
            Scenario(text="モニター下のすき間を使う", basis="insight", ref="ins-02", status="hypothesis"),
            Scenario(text="タイトルは大詞＋規格＋シーンで区切る", basis="market_convention", ref=None, status="validated"),
        ],
        terminology=[Term(zh="收纳架", target="収納ラック", source="brand_glossary"),
                     Term(zh="两层", target="2段", source="brand_glossary")],
        units="metric", tone="簡潔・実用重視、断定表現を避ける",
        forbidden_claims=["抗菌", "99.9%", "治療"],
        uncertainties=["「省スペース」は知乎の仮説で、日本站の評論による裏付けはまだ無い"],
        image_scene_prompt="compact Japanese apartment desk by a window, low monitor stand, "
                           "warm indoor light, tatami-free modern room; do not alter the product itself",
    )
    return us, jp


# ---------------- 文案 ----------------
def build_drafts() -> tuple[ContentDraft, ContentDraft, ContentDraft]:
    us = ContentDraft(
        artifact_id="art-101", product_id=PRODUCT_ID, product_version=1, brief_id="brief-001",
        platform="amazon", market="US", locale="en-US", version=1,
        fields=ContentFields(
            title="Bamboo Desk Organizer, 2-Tier, 9.4 in (24 cm) Wide, Compact Shelf for Small Desks",
            bullets=[
                "Two tiers keep pens, sticky notes and small devices within reach on a crowded desk.",
                "9.4 in (24 cm) wide, 4.7 in (12 cm) deep and 7.1 in (18 cm) tall — it takes vertical space, not floor space.",
                "Bamboo build in a natural finish, light enough to move with one hand (1.98 lb / 900 g).",
                "Set includes one rack and one instruction sheet; no batteries required.",
                "Slots fit under most monitors, so the screen stays unobstructed.",
            ],
            description=(
                "A two-tier bamboo rack sized for narrow desks: 9.4 in (24 cm) wide, 4.7 in (12 cm) deep "
                "and 7.1 in (18 cm) tall. It holds stationery, cables and small devices on two levels, "
                "so the flat part of the desk stays clear. The set contains one rack and one instruction sheet."
            ),
            keywords=["desk organizer", "bamboo desk shelf", "small desk storage",
                      "2 tier organizer", "monitor stand shelf"],
            script=None,
        ),
        claim_evidence=[
            ClaimEvidence(field="title", span="9.4 in (24 cm)", fact_ids=["fact-17"], derivation="unit_convert"),
            ClaimEvidence(field="title", span="Bamboo", fact_ids=["fact-05"], derivation="direct"),
            ClaimEvidence(field="title", span="2-Tier", fact_ids=["fact-20"], derivation="direct"),
            ClaimEvidence(field="bullets[1]", span="4.7 in (12 cm)", fact_ids=["fact-18"], derivation="unit_convert"),
            ClaimEvidence(field="bullets[1]", span="7.1 in (18 cm)", fact_ids=["fact-19"], derivation="unit_convert"),
            ClaimEvidence(field="bullets[2]", span="1.98 lb / 900 g", fact_ids=["fact-21"], derivation="unit_convert"),
            ClaimEvidence(field="bullets[2]", span="Bamboo", fact_ids=["fact-05"], derivation="direct"),
            ClaimEvidence(field="bullets[3]", span="one rack and one instruction sheet",
                          fact_ids=["fact-23"], derivation="translate"),
            ClaimEvidence(field="bullets[3]", span="no batteries required",
                          fact_ids=["fact-24"], derivation="direct"),
        ],
        strategy_notes=[
            StrategyNote(field="title", note="英寸在前、厘米放括号内，符合美国读者习惯",
                         basis="market_convention", ref=None),
            StrategyNote(field="title", note="删掉 Multi-function：无事实支撑，属夸大",
                         basis="rule", ref="amz-us-forbidden-term"),
            StrategyNote(field="bullets[4]", note="显示器下方可用，来自知乎洞察卡 #2，标注为假设",
                         basis="insight", ref="ins-02"),
        ],
        warnings=["关键词未使用真实搜索量数据，仅为建议",
                  "“under most monitors” 未由实拍尺寸验证，演示前请人工确认"],
        status="needs_review", prompt_version="platform-content-writer@0.3", model="llm-demo",
    )
    jp = ContentDraft(
        artifact_id="art-102", product_id=PRODUCT_ID, product_version=1, brief_id="brief-002",
        platform="amazon", market="JP", locale="ja-JP", version=1,
        fields=ContentFields(
            title="卓上収納ラック 2段 竹製 幅24cm 省スペース デスク整理",
            bullets=[
                "2段の棚で、ペンや付箋、小物を手の届く場所にまとめられます。",
                "幅24cm・奥行12cm・高さ18cm。狭いデスクでも置き場所を取らず、縦の空間を使えます。",
                "竹製のナチュラルカラー。乾いた布でさっと拭ける仕上げです。",
                "セット内容は本体1台と説明書1枚。電池は使用しません。",
                "モニター下のすき間にも収まり、画面を遮らない高さです。",
            ],
            description=(
                "幅24cm・奥行12cm・高さ18cmの2段ラックです。文房具やケーブル、小型機器を2段に分けて収納でき、"
                "デスクの平面を広く使えます。セット内容は本体1台と説明書1枚です。"
            ),
            keywords=["卓上収納", "デスク収納ラック", "竹製 ラック", "2段 収納", "モニター下 収納"],
            script=None,
        ),
        claim_evidence=[
            ClaimEvidence(field="title", span="幅24cm", fact_ids=["fact-17"], derivation="direct"),
            ClaimEvidence(field="title", span="竹製", fact_ids=["fact-05"], derivation="direct"),
            ClaimEvidence(field="title", span="2段", fact_ids=["fact-20"], derivation="direct"),
            ClaimEvidence(field="bullets[1]", span="奥行12cm", fact_ids=["fact-18"], derivation="direct"),
            ClaimEvidence(field="bullets[1]", span="高さ18cm", fact_ids=["fact-19"], derivation="direct"),
            ClaimEvidence(field="bullets[3]", span="本体1台と説明書1枚", fact_ids=["fact-23"], derivation="direct"),
            ClaimEvidence(field="bullets[3]", span="電池は使用しません", fact_ids=["fact-24"], derivation="direct"),
        ],
        strategy_notes=[
            StrategyNote(field="title", note="大詞＋規格＋シーンで区切り、日本站の表記に寄せる",
                         basis="market_convention", ref=None),
            StrategyNote(field="title", note="省スペース 来自知乎洞察卡 #3，日本站尚未验证",
                         basis="insight", ref="ins-03"),
        ],
        warnings=["「省スペース」は知乎の洞察に基づく仮説で、日本站の評論による裏付けは未取得",
                  "キーワードは実検索量データ未使用のため「提案」扱い"],
        status="needs_review", prompt_version="platform-content-writer@0.3", model="llm-demo",
    )
    # 演示第 4 步的注入用例：不是给界面用的正常数据
    injected = us.model_copy(deep=True)
    injected.artifact_id = "art-101-checkcase"
    injected.fields.bullets[2] = "Antibacterial rate 99.9%, keeps your desk hygienic all day."
    injected.status = "needs_review"
    return us, jp, injected


def build_checks(injected: ContentDraft, jp: ContentDraft, us: ContentDraft) -> list[CheckResult]:
    return [
        CheckResult(check_id="chk-555", target_type="artifact", target_id=injected.artifact_id,
                    layer="hard", rule_id="amz-us-claim-003", severity="block", field="bullets[2]",
                    quote="Antibacterial rate 99.9%",
                    problem="这是功效声明，但资料中没有检测报告",
                    missing_evidence="抗菌检测报告（需对应具体型号与批次）",
                    suggestion="删除该句；或改为 Easy to wipe clean（前提是 fact 中有“表面可擦拭”一项）"),
        CheckResult(check_id="chk-556", target_type="artifact", target_id=jp.artifact_id,
                    layer="semantic", rule_id="amz-jp-localize-001", severity="info_missing",
                    field="title", quote="省スペース",
                    problem="场景词来自中国社区内容，属假设，缺少日本站证据",
                    missing_evidence="日本站同类商品的评论或客服记录",
                    suggestion="保留但标注为假设；拿到评论佐证后再改为已验证"),
        CheckResult(check_id="chk-557", target_type="artifact", target_id=us.artifact_id,
                    layer="hard", rule_id="amz-us-title-len", severity="pass", field="title",
                    quote="Bamboo Desk Organizer, 2-Tier, 9.4 in (24 cm) Wide, Compact Shelf for Small Desks",
                    problem="长度 88 字符，未超过 200", missing_evidence=None, suggestion=None),
    ]


# ---------------- 图片与任务 ----------------
def build_images() -> list[ImageCandidate]:
    return [
        ImageCandidate(image_id="img-301", product_id=PRODUCT_ID, product_version=1, kind="white_main",
                       platform="amazon", market="US", source_image_id="photo-01", mask_id="mask-01",
                       provider="rembg", model_version="u2net", prompt="white background only",
                       negative_prompt=None, seed=None, cost_usd=0.0, latency_ms=1200,
                       storage_path="images/sku-demo-01/img-301.png",
                       fidelity=FidelityResult(ssim=0.995, delta_e=0.4, vlm_findings=[], passed=True,
                                               thresholds=FidelityThresholds()),
                       depends_on_facts=[], status="candidate"),
        ImageCandidate(image_id="img-302", product_id=PRODUCT_ID, product_version=1, kind="scene",
                       platform="amazon", market="JP", source_image_id="photo-01", mask_id="mask-01",
                       provider="provider_a", model_version="v1", prompt="compact Japanese desk by a window",
                       negative_prompt="no text, no extra objects", seed=1234, cost_usd=0.04,
                       latency_ms=18000, storage_path="images/sku-demo-01/img-302.png",
                       fidelity=FidelityResult(ssim=0.972, delta_e=2.1, vlm_findings=[], passed=True,
                                               thresholds=FidelityThresholds()),
                       depends_on_facts=[], status="candidate"),
        ImageCandidate(image_id="img-303", product_id=PRODUCT_ID, product_version=1, kind="scene",
                       platform="amazon", market="JP", source_image_id="photo-01", mask_id="mask-01",
                       provider="provider_b", model_version="v2", prompt="compact Japanese desk by a window",
                       negative_prompt="no text, no extra objects", seed=1234, cost_usd=0.05,
                       latency_ms=26000, storage_path="images/sku-demo-01/img-303.png",
                       fidelity=FidelityResult(ssim=0.91, delta_e=2.1,
                                               vlm_findings=["商品层级由 2 层变为 3 层，与实拍不符"],
                                               passed=False, thresholds=FidelityThresholds()),
                       depends_on_facts=[], status="blocked"),
        ImageCandidate(image_id="img-304", product_id=PRODUCT_ID, product_version=1, kind="infographic",
                       platform="amazon", market="US", source_image_id="img-301", mask_id=None,
                       provider="pillow", model_version="template-dimension-v1",
                       prompt="dimension lines rendered by code", negative_prompt=None, seed=None,
                       cost_usd=0.0, latency_ms=800, storage_path="images/sku-demo-01/img-304.png",
                       fidelity=FidelityResult(ssim=0.99, delta_e=0.3, vlm_findings=[], passed=True,
                                               thresholds=FidelityThresholds()),
                       depends_on_facts=["fact-17", "fact-18", "fact-19"], status="candidate"),
    ]


def build_jobs() -> tuple[Job, Job, Job]:
    content = Job(job_id="job-9", kind="content", product_id=PRODUCT_ID, product_version=1,
                  targets=[Target(platform="amazon", market="US"), Target(platform="amazon", market="JP")],
                  status="needs_review",
                  nodes=[
                      JobNode(name="build_brief", target="amazon/US", status="done", attempts=1, error=None),
                      JobNode(name="generate_content", target="amazon/US", status="done", attempts=1, error=None),
                      JobNode(name="hard_check", target="amazon/US", status="done", attempts=1, error=None),
                      JobNode(name="semantic_review", target="amazon/US", status="done", attempts=1, error=None),
                      JobNode(name="build_brief", target="amazon/JP", status="done", attempts=1, error=None),
                      JobNode(name="generate_content", target="amazon/JP", status="done", attempts=1, error=None),
                      JobNode(name="hard_check", target="amazon/JP", status="done", attempts=1, error=None),
                      JobNode(name="semantic_review", target="amazon/JP", status="running", attempts=1, error=None),
                  ],
                  idempotency_key="sku-demo-01:v1:content:amazon-US,amazon-JP",
                  created_at=NOW, heartbeat_at=NOW)
    image = Job(job_id="job-11", kind="image", product_id=PRODUCT_ID, product_version=1,
                targets=[Target(platform="amazon", market="US"), Target(platform="amazon", market="JP")],
                status="running",
                nodes=[
                    JobNode(name="remove_bg", target="photo-01", status="done", attempts=1, error=None),
                    JobNode(name="make_white_main", target="amazon/US", status="done", attempts=1, error=None),
                    JobNode(name="generate_scene", target="amazon/US/provider_a", status="done", attempts=1, error=None),
                    JobNode(name="generate_scene", target="amazon/JP/provider_a", status="running", attempts=1, error=None),
                    JobNode(name="check_fidelity", target="amazon/JP/provider_b", status="failed", attempts=2,
                            error="FIDELITY_BLOCKED"),
                ],
                idempotency_key="sku-demo-01:v1:image:white_main,scene:US,JP",
                created_at=NOW, heartbeat_at=NOW)
    failed = Job(job_id="job-12", kind="content", product_id=PRODUCT_ID, product_version=1,
                 targets=[Target(platform="amazon", market="US")],
                 status="needs_input",
                 nodes=[JobNode(name="build_brief", target="amazon/US", status="failed", attempts=1,
                                error="NEEDS_INPUT_FACT_CONFLICT")],
                 idempotency_key="sku-demo-01:v1:content:amazon-US",
                 created_at=NOW, heartbeat_at=NOW)
    return content, image, failed


def camel_to_snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def main() -> None:
    facts = build_facts()
    rules = build_rules()
    insights = build_insights()
    brief_us, brief_jp = build_briefs()
    draft_us, draft_jp, injected = build_drafts()
    checks = build_checks(injected, draft_jp, draft_us)
    images = build_images()
    job_content, job_image, job_needs_input = build_jobs()

    product = Product(product_id=PRODUCT_ID, name="竹制两层桌面收纳架", category="home_storage",
                      product_version=1, unknown_fields=["load_capacity_kg"],
                      prohibited_claims=["抗菌", "环保认证", "治疗颈椎病"], created_at=NOW)

    # ---- 对象示例 ----
    dump(facts[2], EXAMPLES / "fact.json")
    dump(rules[0], EXAMPLES / "rule.json")
    dump(insights[2], EXAMPLES / "insight.json")
    dump(brief_us, EXAMPLES / "brief_us.json")
    dump(brief_jp, EXAMPLES / "brief_jp.json")
    dump(draft_us, EXAMPLES / "content_draft_us.json")
    dump(draft_jp, EXAMPLES / "content_draft_jp.json")
    dump(injected, EXAMPLES / "content_draft_checkcase.json")
    dump(checks[0], EXAMPLES / "check_result_block.json")
    dump(checks[2], EXAMPLES / "check_result_pass.json")
    dump(images[0], EXAMPLES / "image_candidate_white_main.json")
    dump(images[2], EXAMPLES / "image_candidate_scene_blocked.json")
    dump(job_content, EXAMPLES / "job_content.json")
    dump(job_image, EXAMPLES / "job_image.json")

    # ---- API 响应示例 ----
    dump(ProductCreateResponse(product_id=PRODUCT_ID, product_version=1, facts=facts),
         EXAMPLES / "api_product_create.json")
    dump(ProductGetResponse(product=product, facts=facts,
                            images=ProductImages(
                                originals=[ProductImage(image_id="photo-01", role="product_reference",
                                                        storage_path="images/sku-demo-01/photo-01.jpg",
                                                        width=2000, height=2000),
                                           ProductImage(image_id="mask-01", role="mask",
                                                        storage_path="images/sku-demo-01/mask-01.png")],
                                candidates=images),
                            latest_jobs=[job_content, job_image]),
         EXAMPLES / "api_product_get.json")
    dump(PatchFactsResponse(product_version=2, stale_artifacts=["art-101", "art-102"],
                            stale_images=["img-304"]),
         EXAMPLES / "api_patch_facts.json")
    dump(JobCreateResponse(job_id="job-13"), EXAMPLES / "api_job_create.json")
    dump(JobArtifactsResponse(artifacts=[draft_us, draft_jp], checks=checks,
                              briefs=[brief_us, brief_jp],
                              insights=[insights[0], insights[1], insights[2]]),
         EXAMPLES / "api_job_artifacts.json")
    dump(ImagesResponse(originals=[ProductImage(image_id="photo-01", role="product_reference",
                                                storage_path="images/sku-demo-01/photo-01.jpg")],
                        candidates=images),
         EXAMPLES / "api_images.json")
    dump(ErrorResponse(error=ErrorBody(code="UNSUPPORTED_TARGET",
                                       message="暂不支持该平台和市场的组合",
                                       action="请选择 Amazon US、Amazon JP 或 TikTok US")),
         EXAMPLES / "api_error_unsupported_target.json")

    # ---- JSON Schema ----
    for model in MODELS:
        path = SCHEMAS / f"{camel_to_snake(model.__name__)}.json"
        payload = model.model_json_schema()
        payload["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        payload["title"] = model.__name__
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---- 种子数据 ----
    dump([r.model_dump(mode="json") for r in rules], DATA / "rules" / "rules.json")
    dump([i.model_dump(mode="json") for i in insights], DATA / "insights" / "insights.json")

    print(f"examples: {len(list(EXAMPLES.glob('*.json')))} 个")
    print(f"schemas : {len(list(SCHEMAS.glob('*.json')))} 个")
    print(f"rules   : {len(rules)} 条    insights: {len(insights)} 张    facts: {len(facts)} 个")


if __name__ == "__main__":
    main()
