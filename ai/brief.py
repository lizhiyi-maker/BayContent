"""本地化简报：把事实、规则、洞察卡拼成一份可解释的写作指令（01 第 7 节 build_brief）。

三条原则：
1. 没有证据的场景不写进简报；模拟洞察卡一律不用（红线）。
2. 每条策略都要带 basis（rule / insight / market_convention / hypothesis）和 ref。
3. 缺失或冲突的事实直接挡在生成之前，不让模型"猜一个值"。
"""

from __future__ import annotations

import json
from pathlib import Path

from .errors import (
    NEEDS_INPUT_FACT_CONFLICT,
    NEEDS_INPUT_MISSING_FACT,
    UNSUPPORTED_TARGET,
    AIError,
)
from .models import (
    Brief,
    Fact,
    Insight,
    Rule,
    Scenario,
    Term,
    resolve_locale,
    supports,
)

ROOT = Path(__file__).resolve().parents[1]
GLOSSARY_PATH = ROOT / "data" / "glossary.json"
PRODUCTS_DIR = ROOT / "data" / "products"

# 生成文案至少需要这些字段；load_capacity 之类的可缺，缺了只是不许写相关表述
REQUIRED_FIELDS = ("material", "width_cm", "depth_cm", "height_cm", "layers")

MARKET_DEFAULTS = {
    "US": {
        "units": "metric_with_imperial",
        "tone": "简洁、讲实用，不堆形容词；不写没有事实支撑的功能词",
        "audience": "待验证：桌面进深有限、在家办公的人",
        "scene": "bright home office desk with a laptop and an external monitor, "
                 "morning daylight, neutral wall, shallow depth of field",
        "convention": "英寸在前、厘米放括号内",
    },
    "JP": {
        "units": "metric",
        "tone": "簡潔・実用重視、断定表現を避ける",
        "audience": "未検証：ワンルームなど狭いデスクで作業する人",
        "scene": "compact apartment desk by a window, low monitor, warm indoor light, "
                 "plain wall, no clutter",
        "convention": "幅・奥行・高さの順で表記し、大詞＋規格＋シーンで区切る",
    },
}

SCENE_CONSTRAINT = "; only the background and environment change, the product itself stays unchanged"


def _optional_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _glossary_terms(facts: list[Fact], locale: str) -> list[Term]:
    """只收事实里真实出现过的词，不给没有依据的词做翻译。"""
    glossary = _optional_json(GLOSSARY_PATH) or {}
    texts = [str(f.value) for f in facts if isinstance(f.value, str)]
    terms: list[Term] = []
    for zh, mapping in glossary.items():
        if not any(zh in text for text in texts):
            continue
        target = mapping.get(locale)
        if target:
            terms.append(Term(zh=zh, target=target, source="team_glossary_v1"))
    return terms


def _prohibited(product_id: str) -> list[str]:
    payload = _optional_json(PRODUCTS_DIR / f"{product_id}.prohibited.json")
    return list(payload or [])


def _scenarios(market: str, insights: list[Insight],
               rules: list[Rule], product_id: str) -> tuple[list[Scenario], list[str]]:
    scenarios: list[Scenario] = []
    uncertainties: list[str] = []

    has_unit_rule = False
    for rule in rules:
        if rule.check_type != "unit_format":
            continue
        has_unit_rule = True
        scenarios.append(Scenario(
            text=MARKET_DEFAULTS[market]["convention"],
            basis="rule", ref=rule.rule_id,
            # 规则原文没核验（effective_at=unknown）就只能标假设，不能冒充已验证
            status="hypothesis" if rule.effective_at == "unknown" else "validated",
        ))
        if rule.effective_at == "unknown":
            uncertainties.append(f"单位与标题惯例依据 {rule.rule_id}，该规则原文尚未核验")

    if not has_unit_rule:
        scenarios.append(Scenario(
            text=MARKET_DEFAULTS[market]["convention"], basis="market_convention",
            ref=None, status="hypothesis",
        ))
        uncertainties.append("没有单位格式规则，单位顺序按市场惯例猜测")

    used_simulated = 0
    for insight in insights:
        if insight.data_label == "simulated":
            used_simulated += 1
            continue
        applicability = insight.region_applicability.get(market)
        if applicability not in ("direct", "hypothesis"):
            continue
        status = "validated" if applicability == "direct" and insight.validated_by else "hypothesis"
        scenarios.append(Scenario(text=insight.summary, basis="insight", ref=insight.insight_id,
                                  status=status))
        if status == "hypothesis":
            uncertainties.append(f"「{insight.summary}」来自 {insight.insight_id}，目标市场尚无证据")

    if used_simulated:
        uncertainties.append(f"有 {used_simulated} 张模拟洞察卡被排除，未进入简报")

    return scenarios, uncertainties


def build_brief(facts: list[Fact], platform: str, market: str,
                insights: list[Insight], rules: list[Rule]) -> Brief:
    locale = resolve_locale(platform, market)
    if not supports(platform, market, "content"):
        raise AIError(UNSUPPORTED_TARGET, f"{platform}/{market} 不支持内容生成", retryable=False)
    if not facts:
        raise AIError(NEEDS_INPUT_MISSING_FACT, "事实表为空", retryable=False)

    product_ids = {f.product_id for f in facts}
    if len(product_ids) > 1:
        raise AIError("BAD_FACTS", f"事实表混了多个商品：{sorted(product_ids)}", retryable=False)
    product_id = product_ids.pop()

    conflicts = sorted({f.field for f in facts if f.verification == "conflict"})
    if conflicts:
        raise AIError(NEEDS_INPUT_FACT_CONFLICT,
                      f"字段存在来源冲突：{', '.join(conflicts)}", retryable=False)

    present = {f.field for f in facts if f.verification != "missing"}
    missing = [field for field in REQUIRED_FIELDS if field not in present]
    if missing:
        raise AIError(NEEDS_INPUT_MISSING_FACT,
                      f"缺少生成所需的事实：{', '.join(missing)}", retryable=False)

    defaults = MARKET_DEFAULTS[market]
    scenarios, uncertainties = _scenarios(market, insights, rules, product_id)

    for fact in facts:
        if fact.verification == "missing":
            uncertainties.append(f"缺少 {fact.field} 的依据，涉及该项的表述一律不得生成")

    forbidden = set(_prohibited(product_id))
    for rule in rules:
        if rule.check_type == "forbidden_term" and rule.params:
            forbidden.update(str(t) for t in rule.params.get("terms", []))

    uncertainties.append("关键词无真实搜索量数据，只能作为建议")

    return Brief(
        brief_id=f"brief-{product_id}-{market.lower()}",
        product_id=product_id,
        product_version=max(f.product_version for f in facts),
        platform=platform,
        market=market,
        locale=locale,
        audience_hypothesis=defaults["audience"],
        scenarios=scenarios,
        terminology=_glossary_terms(facts, locale),
        units=defaults["units"],
        tone=defaults["tone"],
        forbidden_claims=sorted(forbidden),
        uncertainties=uncertainties,
        image_scene_prompt=defaults["scene"] + SCENE_CONSTRAINT,
    )


__all__ = ["build_brief", "REQUIRED_FIELDS"]
