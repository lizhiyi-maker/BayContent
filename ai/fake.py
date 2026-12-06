"""ai.fake —— 与真实实现完全相同的签名，返回 contracts/examples 里的数据。

B 在 H6~H14 之间用它跑通整条链路（USE_FAKE_AI=true）。不含任何模型调用，纯本地、可重复。
"""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

from .errors import AIError, NEEDS_INPUT_FACT_CONFLICT, NEEDS_INPUT_MISSING_FACT
from .models import (
    Brief,
    CheckResult,
    ContentDraft,
    Cutout,
    Fact,
    FidelityResult,
    FidelityThresholds,
    ImageResult,
    Insight,
    Rule,
    SourceFile,
    resolve_locale,
)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "contracts" / "examples"
DATA = ROOT / "data"


def _load(name: str) -> dict:
    path = EXAMPLES / name
    if not path.exists():
        raise AIError("EXAMPLES_MISSING", f"缺少示例文件 {path}，先跑 scripts/build_contracts.py")
    return json.loads(path.read_text(encoding="utf-8"))


def _png(width: int, height: int, rgba: tuple[int, int, int, int]) -> bytes:
    """最小 PNG 编码器：fake 阶段不需要 Pillow。"""
    raw = b"".join(b"\x00" + bytes(rgba) * width for _ in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------- 文案 ----------------
def extract_facts(files: list[SourceFile]) -> list[Fact]:
    if not files:
        raise AIError(NEEDS_INPUT_MISSING_FACT, "没有收到任何资料文件", retryable=False)
    payload = _load("api_product_create.json")
    facts = [Fact.model_validate(f) for f in payload["facts"]]
    if any(f.verification == "conflict" for f in facts):
        raise AIError(NEEDS_INPUT_FACT_CONFLICT, "资料之间存在冲突，请确认后重试", retryable=False)
    return facts


def build_brief(facts: list[Fact], platform: str, market: str,
                insights: list[Insight], rules: list[Rule]) -> Brief:
    resolve_locale(platform, market)
    if not facts:
        raise AIError(NEEDS_INPUT_MISSING_FACT, "事实表为空，无法生成本地化简报", retryable=False)
    name = "brief_jp.json" if market == "JP" else "brief_us.json"
    brief = Brief.model_validate(_load(name))
    if brief.platform != platform:
        raise AIError("UNSUPPORTED_TARGET", f"简报不支持 {platform}/{market} 组合", retryable=False)
    return brief


def generate_content(brief: Brief, facts: list[Fact], rules: list[Rule]) -> ContentDraft:
    name = "content_draft_jp.json" if brief.market == "JP" else "content_draft_us.json"
    return ContentDraft.model_validate(_load(name))


def _check(check_id: str, draft: ContentDraft, layer: str, rule_id: str, severity: str,
           problem: str, field: str | None = None, quote: str | None = None,
           missing_evidence: str | None = None, suggestion: str | None = None) -> CheckResult:
    return CheckResult(check_id=check_id, target_type="artifact", target_id=draft.artifact_id,
                       layer=layer, rule_id=rule_id, severity=severity, field=field, quote=quote,
                       problem=problem, missing_evidence=missing_evidence, suggestion=suggestion)


def hard_check(draft: ContentDraft, facts: list[Fact], rules: list[Rule]) -> list[CheckResult]:
    """纯代码检查：禁用词、证据存在性、长度。真实版本还要做单位反向换算核对。"""
    results: list[CheckResult] = []
    seq = 0
    by_id = {f.fact_id: f for f in facts}

    for rule in rules:
        if rule.severity != "block" or rule.check_type != "forbidden_term" or not rule.params:
            continue
        terms = [str(t).lower() for t in rule.params.get("terms", [])]
        for i, bullet in enumerate(draft.fields.bullets):
            hit = next((t for t in terms if t in bullet.lower()), None)
            if hit:
                seq += 1
                results.append(_check(
                    f"chk-hard-{seq}", draft, "hard", rule.rule_id, "block",
                    "命中禁用词或功效声明，且资料中没有对应证据",
                    field=f"bullets[{i}]", quote=bullet,
                    missing_evidence="对应型号的检测报告或卖家确认的功能说明",
                    suggestion="删除该句，或改为有事实支撑的中性描述",
                ))

    # 功效/性能量化声明：句子里出现百分比或功效词，但该字段没有任何证据绑定
    for rule in rules:
        if rule.severity != "block" or rule.check_type != "claim_requires_evidence":
            continue
        for i, bullet in enumerate(draft.fields.bullets):
            hit = next((t for t in ("%", "antibacterial", "抗菌", "抑菌") if t in bullet.lower()), None)
            if not hit:
                continue
            covered = any(ev.field == f"bullets[{i}]" and hit in ev.span.lower()
                          for ev in draft.claim_evidence)
            if covered:
                continue
            seq += 1
            results.append(_check(
                f"chk-hard-{seq}", draft, "hard", rule.rule_id, "block",
                "出现功效或性能量化声明，但该字段没有绑定任何 claim_evidence",
                field=f"bullets[{i}]", quote=bullet,
                missing_evidence="对应具体型号的检测报告（含数值与适用范围）",
                suggestion="删除该句；若保留，必须有检测报告并绑定 fact_id",
            ))

    for ev in draft.claim_evidence:
        missing = [fid for fid in ev.fact_ids if fid not in by_id]
        if missing:
            seq += 1
            results.append(_check(
                f"chk-hard-{seq}", draft, "hard", "fact-ref-integrity", "block",
                f"引用了不存在的 fact：{', '.join(missing)}",
                field=ev.field, quote=ev.span,
                suggestion="修正 claim_evidence，或补齐事实后重新生成",
            ))

    for rule in rules:
        if rule.check_type != "max_length" or not rule.params:
            continue
        target_field = str(rule.params.get("field", "title"))
        limit = int(rule.params.get("max_chars", 200))
        value = draft.fields.title if target_field == "title" else None
        if value is None:
            continue
        seq += 1
        ok = len(value) <= limit
        results.append(_check(
            f"chk-hard-{seq}", draft, "hard", rule.rule_id,
            "pass" if ok else rule.severity,
            f"长度 {len(value)} 字符，上限 {limit}" if not ok else f"长度 {len(value)} 字符，未超过 {limit}",
            field=target_field, quote=value,
            suggestion=None if ok else f"压缩到 {limit} 字符以内，优先删形容词、保留规格",
        ))

    if not results:
        results.append(_check("chk-hard-0", draft, "hard", "no-rule-matched", "pass",
                              "没有命中任何硬性规则", field=None, quote=None))
    return results


def semantic_review(draft: ContentDraft, facts: list[Fact], rules: list[Rule],
                    brief: Brief) -> list[CheckResult]:
    results: list[CheckResult] = []
    for scenario in brief.scenarios:
        if scenario.status != "hypothesis":
            continue
        if scenario.text and scenario.text in draft.fields.title:
            results.append(_check(
                "chk-sem-1", draft, "semantic", "amz-jp-localize-001", "info_missing",
                "该场景词来自中国社区内容，属假设，目标市场尚无证据",
                field="title", quote=scenario.text,
                missing_evidence="目标市场同类商品的评论或客服记录",
                suggestion="保留但标注为假设；拿到佐证后再升级为已验证",
            ))
    if not results:
        results.append(_check("chk-sem-0", draft, "semantic", "no-issue", "pass",
                              "未发现夸大、误译或证据不足的表述"))
    return results


def revise(draft: ContentDraft, checks: list[CheckResult], facts: list[Fact]) -> ContentDraft:
    """只改失败字段，版本 +1。没有事实支撑的句子直接删，不替换成另一句无依据的话。"""
    new = draft.model_copy(deep=True)
    new.version = draft.version + 1
    for c in checks:
        if c.severity != "block" or not c.field:
            continue
        if c.field.startswith("bullets[") and c.field.endswith("]"):
            idx = int(c.field[len("bullets["):-1])
            has_care_fact = any(f.field.startswith("surface_") for f in facts)
            if has_care_fact:
                new.fields.bullets[idx] = "Easy to wipe clean."
            else:
                new.fields.bullets[idx] = ""
        elif c.field == "title":
            new.fields.title = new.fields.title[:200].rsplit(" ", 1)[0]
    new.fields.bullets = [b for b in new.fields.bullets if b]
    new.status = "needs_review"
    return new


# ---------------- 图片 ----------------
def remove_bg(photo: bytes) -> Cutout:
    if not photo.startswith(b"\x89PNG"):
        raise AIError("BAD_IMAGE", "只接受 PNG 输入；JPEG 请先转 PNG", retryable=False)
    return Cutout(png=_png(64, 64, (200, 150, 100, 255)), mask=_png(64, 64, (255, 255, 255, 255)),
                  width=64, height=64)


def make_white_main(cutout: Cutout, rules: list[Rule]) -> ImageResult:
    return ImageResult(
        png=_png(300, 300, (255, 255, 255, 255)),
        product_id="sku-demo-01", product_version=1, kind="white_main",
        platform="amazon", market="US", source_image_id="photo-01", mask_id="mask-01",
        provider="pillow", model_version="white-main-v1", prompt="pure white background, product centered",
        negative_prompt=None, seed=None, cost_usd=0.0, latency_ms=40,
        fidelity=FidelityResult(ssim=0.995, delta_e=0.4, vlm_findings=[], passed=True,
                                thresholds=FidelityThresholds()),
        depends_on_facts=[],
    )


def generate_scene(cutout: Cutout, brief: Brief, providers: list[str],
                   n: int, seed: int | None = None) -> list[ImageResult]:
    if not providers:
        raise AIError("NO_PROVIDER", "未指定图像模型", retryable=False)
    if n < 1:
        raise AIError("BAD_REQUEST", "n 至少为 1", retryable=False)
    out: list[ImageResult] = []
    for provider in providers:
        for i in range(n):
            out.append(ImageResult(
                png=_png(256, 256, (235, 235, 235, 255)),
                product_id=brief.product_id, product_version=brief.product_version, kind="scene",
                platform=brief.platform, market=brief.market, source_image_id="photo-01",
                mask_id="mask-01", provider=provider, model_version=f"{provider}-v1",
                prompt=brief.image_scene_prompt,
                negative_prompt="no text, no extra objects, no logo",
                seed=(seed if seed is not None else 1234) + i, cost_usd=0.04, latency_ms=18000,
                fidelity=FidelityResult(ssim=0.972, delta_e=2.1, vlm_findings=[], passed=True,
                                        thresholds=FidelityThresholds()),
                depends_on_facts=[],
            ))
    return out


def check_fidelity(result_png: bytes, cutout: Cutout) -> FidelityResult:
    if not result_png:
        raise AIError("BAD_IMAGE", "结果图为空", retryable=True)
    # fake 版只做结构校验；真实版按 04 的 H24 用 SSIM + ΔE + 视觉模型
    return FidelityResult(ssim=0.972, delta_e=1.8, vlm_findings=[], passed=True,
                          thresholds=FidelityThresholds())


def render_infographic(base_png: bytes, facts: list[Fact], locale: str,
                       template: str = "dimension") -> ImageResult:
    if not base_png:
        raise AIError("BAD_IMAGE", "底图为空", retryable=False)
    if locale not in ("en-US", "ja-JP"):
        raise AIError("UNSUPPORTED_TARGET", f"不支持的语言 {locale}", retryable=False)
    depends = [f.fact_id for f in facts if f.unit in ("cm", "g", "kg")]
    market = "JP" if locale == "ja-JP" else "US"
    return ImageResult(
        png=_png(800, 600, (250, 250, 250, 255)),
        product_id="sku-demo-01", product_version=1, kind="infographic",
        platform="amazon", market=market, source_image_id="img-301", mask_id=None,
        provider="pillow", model_version=f"infographic-{template}-v1",
        prompt="dimension lines and labels rendered by code", negative_prompt=None, seed=None,
        cost_usd=0.0, latency_ms=800,
        fidelity=FidelityResult(ssim=0.99, delta_e=0.3, vlm_findings=[], passed=True,
                                thresholds=FidelityThresholds()),
        depends_on_facts=depends,
    )


# ---------------- 数据 ----------------
def load_rules(platform: str, market: str, category: str) -> list[Rule]:
    resolve_locale(platform, market)
    raw = json.loads((DATA / "rules" / "rules.json").read_text(encoding="utf-8"))
    rules = [Rule.model_validate(r) for r in raw]
    return [r for r in rules
            if r.platform == platform and r.marketplace == market and r.category == category]


def load_insights(topic_tags: list[str]) -> list[Insight]:
    raw = json.loads((DATA / "insights" / "insights.json").read_text(encoding="utf-8"))
    insights = [Insight.model_validate(i) for i in raw]
    if not topic_tags:
        return insights
    return [i for i in insights if any(tag in i.topic for tag in topic_tags)]
