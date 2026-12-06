"""语义审查测试：只报有依据的问题、不喊合规、模型层失败要可见。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai import build_brief, extract_facts, load_insights, load_rules
from ai.content import generate_content
from ai.models import Scenario, SourceFile
from ai.review import semantic_review

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "data" / "products" / "supplier-sheet-v1.csv"


@pytest.fixture(scope="module")
def facts():
    return extract_facts([SourceFile(filename=CSV.name, content=CSV.read_bytes(),
                                     media_type="text/csv")])


@pytest.fixture(scope="module")
def us_case(facts):
    rules = load_rules("amazon", "US", "home_storage")
    brief = build_brief(facts, "amazon", "US", load_insights([]), rules)
    return brief, rules, generate_content(brief, facts, rules)


@pytest.fixture(scope="module")
def jp_case(facts):
    rules = load_rules("amazon", "JP", "home_storage")
    brief = build_brief(facts, "amazon", "JP", load_insights([]), rules)
    return brief, rules, generate_content(brief, facts, rules)


class _Provider:
    def __init__(self, text: str):
        self.text = text

    def complete(self, system: str, user: str):
        return self.text, {"model": "reviewer-test"}


def test_clean_draft_has_no_block(facts, us_case):
    brief, rules, draft = us_case
    checks = semantic_review(draft, facts, rules, brief)
    assert not [c for c in checks if c.severity == "block"]
    assert all(c.layer == "semantic" for c in checks)
    assert any(c.rule_id == "semantic-keyword-volume" for c in checks)


def test_no_check_claims_compliance(facts, us_case):
    brief, rules, draft = us_case
    checks = semantic_review(draft, facts, rules, brief)
    assert all("合规" not in c.problem for c in checks)
    assert all(c.severity in ("block", "warn", "info_missing", "pass") for c in checks)


def test_absolute_words_are_flagged(facts, us_case):
    brief, rules, draft = us_case
    bad = draft.model_copy(deep=True)
    bad.fields.bullets[4] = "The best desk organizer, perfect for any setup."
    checks = semantic_review(bad, facts, rules, brief)
    hits = [c for c in checks if c.rule_id == "semantic-absolute"]
    assert hits and hits[0].field == "bullets[4]"
    assert hits[0].quote


def test_unsupported_function_words_are_flagged(facts, us_case):
    brief, rules, draft = us_case
    bad = draft.model_copy(deep=True)
    bad.fields.bullets[0] = "Durable, multi-functional rack for an ergonomic setup."
    checks = semantic_review(bad, facts, rules, brief)
    hits = [c for c in checks if c.rule_id == "semantic-unsupported-function"]
    assert len(hits) == 3
    assert all(c.quote == bad.fields.bullets[0] for c in hits)
    assert {w for c in hits for w in ("Durable", "multi-functional", "ergonomic") if w.lower() in c.problem.lower()}


def test_missing_fact_claim_is_blocked(facts, us_case):
    brief, rules, draft = us_case
    bad = draft.model_copy(deep=True)
    bad.fields.bullets[2] = "Holds up to 5 kg, so it carries a monitor without bending."
    checks = semantic_review(bad, facts, rules, brief)
    blocks = [c for c in checks if c.severity == "block"]
    assert blocks and blocks[0].rule_id == "semantic-missing-fact"
    assert "load_capacity_kg" in (blocks[0].missing_evidence or "")


def test_language_mix_is_flagged(facts, us_case):
    brief, rules, draft = us_case
    mixed = draft.model_copy(deep=True)
    mixed.fields.bullets[1] = "宽24cm，奥行12cm，高さ18cm。"
    checks = semantic_review(mixed, facts, rules, brief)
    assert any(c.rule_id == "semantic-language-mix" for c in checks)


def test_hypothesis_in_body_becomes_info_missing(facts, us_case):
    brief, rules, draft = us_case
    hyp = brief.model_copy(deep=True)
    hyp.scenarios = list(brief.scenarios) + [Scenario(
        text="Compact Shelf for Small Desks", basis="insight", ref="ins-02", status="hypothesis")]
    checks = semantic_review(draft, facts, rules, hyp)
    hits = [c for c in checks if c.severity == "info_missing" and c.rule_id == "ins-02"]
    assert hits and hits[0].field == "title"
    assert hits[0].missing_evidence


def test_model_layer_merges_and_dedupes(facts, us_case):
    brief, rules, draft = us_case
    payload = [
        {"rule_id": "llm-review-1", "field": "bullets[4]", "quote": "Slots fit under most monitors",
         "problem": "显示器下可用未经验证", "missing_evidence": "实拍尺寸", "suggestion": "删除或验证"},
        {"rule_id": "llm-review-1", "field": "bullets[4]", "quote": "Slots fit under most monitors",
         "problem": "显示器下可用未经验证", "missing_evidence": "实拍尺寸", "suggestion": "删除或验证"},
    ]
    checks = semantic_review(draft, facts, rules, brief,
                             provider=_Provider(json.dumps(payload, ensure_ascii=False)))
    llm = [c for c in checks if c.rule_id.startswith("llm-review")]
    assert len(llm) == 1
    assert llm[0].layer == "semantic" and llm[0].severity == "warn"


def test_model_failure_degrades_visibly(facts, us_case):
    brief, rules, draft = us_case
    checks = semantic_review(draft, facts, rules, brief, provider=_Provider("这不是数组"))
    degraded = [c for c in checks if c.rule_id == "semantic-review-error"]
    assert degraded and degraded[0].severity == "warn"
    assert "降级" in degraded[0].problem
