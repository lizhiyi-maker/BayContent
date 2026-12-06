"""文案链路测试：生成 → 硬检 → 修订，重点验证"抓错"和"不造假"。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai import build_brief, extract_facts, load_insights, load_rules
from ai.checks import hard_check, revise
from ai.content import generate_content, load_prompt, offline_payload
from ai.errors import AIError
from ai.models import SourceFile

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "data" / "products" / "supplier-sheet-v1.csv"


@pytest.fixture(scope="module")
def facts():
    return extract_facts([SourceFile(filename=CSV.name, content=CSV.read_bytes(),
                                     media_type="text/csv")])


def make_case(facts, market: str):
    rules = load_rules("amazon", market, "home_storage")
    brief = build_brief(facts, "amazon", market, load_insights([]), rules)
    return brief, rules, generate_content(brief, facts, rules)


@pytest.fixture(scope="module")
def us_case(facts):
    return make_case(facts, "US")


@pytest.fixture(scope="module")
def jp_case(facts):
    return make_case(facts, "JP")


class _Provider:
    def __init__(self, text: str, model: str = "fake-llm@test"):
        self.text = text
        self.model = model

    def complete(self, system: str, user: str):
        return self.text, {"model": self.model, "latency_ms": 12,
                           "prompt_tokens": 800, "completion_tokens": 300}


def test_prompt_asset_has_body_and_version():
    body, version = load_prompt()
    assert version == "0.1"
    assert "claim_evidence" in body and "---PROMPT---" not in body


def test_us_draft_uses_facts_and_example_units(facts, us_case):
    _, _, draft = us_case
    assert draft.locale == "en-US" and draft.market == "US"
    assert draft.model == "offline-writer@1"
    assert draft.prompt_version == "platform-content-writer@0.1"
    assert "9.4 in (24 cm)" in draft.fields.title
    assert len(draft.fields.title) <= 200
    assert len(draft.fields.bullets) == 5
    known = {f.fact_id for f in facts}
    assert all(fid in known for ev in draft.claim_evidence for fid in ev.fact_ids)
    assert draft.claim_evidence


def test_jp_draft_is_short_and_metric(jp_case):
    _, _, draft = jp_case
    assert draft.locale == "ja-JP"
    assert len(draft.fields.title) <= 50
    assert "幅24cm" in draft.fields.title
    assert " in (" not in draft.fields.title and " lb" not in draft.all_text()


def test_clean_draft_passes_hard_check(facts, us_case):
    _, rules, draft = us_case
    checks = hard_check(draft, facts, rules)
    assert not [c for c in checks if c.severity == "block"]
    assert any(c.rule_id == "amz-us-unit-format" and c.severity == "pass" for c in checks)


def test_hard_check_catches_number_tampering(facts, us_case):
    _, rules, draft = us_case
    bad = draft.model_copy(deep=True)
    bad.fields.title = bad.fields.title.replace("9.4 in (24 cm)", "9 in (24 cm)")
    checks = hard_check(bad, facts, rules)
    blocks = [c for c in checks if c.severity == "block"]
    assert blocks and blocks[0].rule_id == "numeric-consistency"


def test_hard_check_catches_forbidden_claim(facts, us_case):
    _, rules, draft = us_case
    bad = draft.model_copy(deep=True)
    bad.fields.bullets[0] = "Antibacterial surface with 99.9% protection, best seller on Amazon."
    checks = hard_check(bad, facts, rules)
    rules_hit = {c.rule_id for c in checks if c.severity == "block"}
    # 抗菌类措辞归杀虫剂/农药页（EPA 口径），best seller 归 Amazon 徽章条
    assert "amz-us-claim-pesticide" in rules_hit
    assert "amz-us-claim-badge" in rules_hit
    assert "claim-requires-evidence" in rules_hit


def test_hard_check_flags_invented_fact_id(facts, us_case):
    _, rules, draft = us_case
    bad = draft.model_copy(deep=True)
    bad.claim_evidence[0] = bad.claim_evidence[0].model_copy(update={"fact_ids": ["fact-999"]})
    checks = hard_check(bad, facts, rules)
    assert any(c.rule_id == "fact-ref-integrity" and c.severity == "block" for c in checks)


def test_jp_forbidden_claim_caught_without_jp_rule(facts, jp_case):
    """日本站 rules 里没有 forbidden_term，商品级禁用词也必须拦住。"""
    _, rules, draft = jp_case
    bad = draft.model_copy(deep=True)
    bad.fields.bullets[0] = "抗菌加工で99.9%の除菌、ベストセラー商品です。"
    checks = hard_check(bad, facts, rules)
    blocked = [c for c in checks if c.severity == "block"]
    assert blocked
    assert any(c.rule_id == "product-prohibited" for c in blocked)
    assert any("99.9%" in (c.quote or "") or "抗菌" in (c.quote or "") for c in blocked)


def test_revise_deletes_blocked_bullet_and_reindexes(facts, us_case):
    _, rules, draft = us_case
    bad = draft.model_copy(deep=True)
    bad.fields.bullets[2] = "Antibacterial bamboo, 100% clean."
    checks = hard_check(bad, facts, rules)
    fixed = revise(bad, checks, facts)
    assert len(fixed.fields.bullets) == 4
    assert "Antibacterial" not in fixed.all_text()
    assert fixed.version == bad.version + 1
    for ev in fixed.claim_evidence:
        if ev.field.startswith("bullets["):
            idx = int(ev.field[len("bullets["):-1])
            assert idx < len(fixed.fields.bullets)
            assert ev.span in fixed.fields.bullets[idx]
    assert any("删除" in w for w in fixed.warnings)


def test_model_output_must_be_json(facts, us_case):
    brief, rules, _ = us_case
    with pytest.raises(AIError) as exc:
        generate_content(brief, facts, rules, provider=_Provider("这是标题，不是 JSON"))
    assert exc.value.code == "MODEL_OUTPUT_INVALID" and exc.value.retryable


def test_model_output_extra_field_is_rejected(facts, us_case):
    brief, rules, _ = us_case
    payload = offline_payload(brief, facts)
    payload["fields"]["extra"] = "不该出现的字段"
    with pytest.raises(AIError) as exc:
        generate_content(brief, facts, rules,
                         provider=_Provider(json.dumps(payload, ensure_ascii=False)))
    assert exc.value.code == "MODEL_OUTPUT_INVALID"


def test_injected_provider_is_recorded(facts, us_case):
    brief, rules, _ = us_case
    payload = offline_payload(brief, facts)
    payload["fields"]["title"] = "Bamboo Desk Organizer, 9.4 in (24 cm) Wide"
    out = generate_content(brief, facts, rules,
                           provider=_Provider(json.dumps(payload, ensure_ascii=False), "gpt-test"))
    assert out.model == "gpt-test"
    assert out.status == "needs_review"
