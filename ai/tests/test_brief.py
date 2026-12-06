"""build_brief 的真实实现测试：假设标注、红线过滤、缺失与冲突阻断。"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

import ai
from ai.facts import extract_facts
from ai.models import Insight, InsightExcerpt, SourceFile

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "data" / "products" / "supplier-sheet-v1.csv"


def seed_facts():
    return extract_facts([SourceFile(filename=SEED.name, content=SEED.read_bytes())])


def real_insight(market_applicability: str, validated: bool = False) -> Insight:
    return Insight(
        insight_id="ins-test-1", topic="小户型桌面整理", summary="窄桌面更在意竖向收纳",
        excerpts=[InsightExcerpt(text="桌面窄，只能往上叠。", url="https://www.zhihu.com/question/1",
                                 author="某用户")],
        retrieved_at=date(2026, 12, 2),
        region_applicability={"CN": "direct", "JP": market_applicability, "US": "not_applicable"},
        confidence="medium", validated_by=["jp_review"] if validated else [],
        data_label="real",
    )


def test_us_brief_units_and_forbidden_claims():
    facts = seed_facts()
    rules = ai.load_rules("amazon", "US", "home_storage")
    brief = ai.build_brief(facts, "amazon", "US", ai.load_insights([]), rules)
    assert brief.locale == "en-US"
    assert brief.units == "metric_with_imperial"
    assert "antibacterial" in brief.forbidden_claims
    assert any(s.basis == "rule" for s in brief.scenarios)  # 单位惯例挂到具体规则
    assert any("inch" in s.text or "英寸" in s.text for s in brief.scenarios)
    assert "unchanged" in brief.image_scene_prompt
    assert "24" not in brief.image_scene_prompt  # 场景提示词不许描述商品本身
    assert brief.terminology  # 竹/原木色 能在词表里命中
    assert brief.product_version == 1


def test_jp_brief_marks_scene_as_hypothesis_and_keeps_prohibited():
    facts = seed_facts()
    rules = ai.load_rules("amazon", "JP", "home_storage")
    brief = ai.build_brief(facts, "amazon", "JP", [real_insight("hypothesis")], rules)
    assert brief.locale == "ja-JP"
    assert brief.units == "metric"
    insight_scenarios = [s for s in brief.scenarios if s.basis == "insight"]
    assert insight_scenarios and insight_scenarios[0].status == "hypothesis"
    assert insight_scenarios[0].ref == "ins-test-1"
    assert any("尚无证据" in u for u in brief.uncertainties)
    assert "抗菌" in brief.forbidden_claims  # 来自产品级禁用清单


def test_validated_insight_becomes_validated_scenario():
    facts = seed_facts()
    rules = ai.load_rules("amazon", "JP", "home_storage")
    brief = ai.build_brief(facts, "amazon", "JP", [real_insight("direct", validated=True)], rules)
    scenario = [s for s in brief.scenarios if s.basis == "insight"][0]
    assert scenario.status == "validated"


def test_simulated_insights_are_excluded():
    """数据集里的卡片已换成真实来源，这里用一张手搓的 simulated 卡验证排除逻辑仍然有效。"""
    facts = seed_facts()
    rules = ai.load_rules("amazon", "JP", "home_storage")
    fake = Insight(
        insight_id="ins-test-sim",
        topic="模拟卡",
        summary="不该进简报",
        excerpts=[InsightExcerpt(text="这是模拟的。", url="https://example.local/x", author="测试")],
        retrieved_at=date(2026, 12, 2),
        region_applicability={"CN": "not_applicable", "JP": "direct", "US": "not_applicable"},
        confidence="medium", validated_by=[], data_label="simulated",
    )
    brief = ai.build_brief(facts, "amazon", "JP", [fake], rules)
    assert not [s for s in brief.scenarios if s.basis == "insight"]
    assert any("模拟洞察卡被排除" in u for u in brief.uncertainties)


def test_real_insight_card_reaches_brief_as_hypothesis():
    """真实来源卡（未用户验证）可以进简报，但只能是 hypothesis，不能假装 validated。"""
    facts = seed_facts()
    rules = ai.load_rules("amazon", "JP", "home_storage")
    brief = ai.build_brief(facts, "amazon", "JP", ai.load_insights(["日本"]), rules)
    scenarios = [s for s in brief.scenarios if s.basis == "insight"]
    assert scenarios and scenarios[0].ref == "ins-03"
    assert all(s.status == "hypothesis" for s in scenarios)


def test_not_applicable_insight_is_ignored():
    facts = seed_facts()
    rules = ai.load_rules("amazon", "US", "home_storage")
    brief = ai.build_brief(facts, "amazon", "US", [real_insight("not_applicable")], rules)
    assert not [s for s in brief.scenarios if s.basis == "insight"]


def test_missing_required_fact_blocks_generation():
    facts = [f for f in seed_facts() if f.field != "material"]
    with pytest.raises(ai.AIError) as exc:
        ai.build_brief(facts, "amazon", "US", ai.load_insights([]), [])
    assert exc.value.code == "NEEDS_INPUT_MISSING_FACT"
    assert "material" in exc.value.message


def test_conflict_blocks_generation():
    facts = seed_facts()
    facts[0] = facts[0].model_copy(update={"verification": "conflict"})
    with pytest.raises(ai.AIError) as exc:
        ai.build_brief(facts, "amazon", "US", [], [])
    assert exc.value.code == "NEEDS_INPUT_FACT_CONFLICT"


def test_optional_missing_fact_becomes_uncertainty_not_error():
    facts = seed_facts()  # load_capacity 是 missing，但不在必需集合里
    brief = ai.build_brief(facts, "amazon", "US", [], [])
    assert any("load_capacity_kg" in u for u in brief.uncertainties)


def test_unsupported_target_and_no_facts():
    facts = seed_facts()
    with pytest.raises(ai.AIError) as exc:
        ai.build_brief(facts, "amazon", "DE", [], [])
    assert exc.value.code == "UNSUPPORTED_TARGET"

    with pytest.raises(ai.AIError) as exc:
        ai.build_brief([], "amazon", "US", [], [])
    assert exc.value.code == "NEEDS_INPUT_MISSING_FACT"


def test_two_products_in_one_batch_is_rejected():
    facts = seed_facts()
    facts[0] = facts[0].model_copy(update={"product_id": "sku-other-02"})
    with pytest.raises(ai.AIError) as exc:
        ai.build_brief(facts, "amazon", "US", [], [])
    assert exc.value.code == "BAD_FACTS"
