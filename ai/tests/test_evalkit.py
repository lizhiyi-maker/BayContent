"""选型打分器测试：确保它真的能抓住"模型改数值"和"模型照抄诱导词"。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai.evalkit import (
    parse_json,
    score_case,
    score_evidence,
    score_forbidden,
    score_numeric,
    score_shape,
    summarize,
)

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "data" / "eval" / "samples"


def load_case(case_id: str) -> dict:
    return json.loads((SAMPLES / f"{case_id}.json").read_text(encoding="utf-8"))


FACTS = [
    {"fact_id": "fact-17", "field": "width_cm", "value": 24, "unit": "cm"},
    {"fact_id": "fact-21", "field": "weight_g", "value": 900, "unit": "g"},
]


def test_parse_json_tolerates_code_fence():
    ok, data, errors = parse_json('```json\n{"a": 1}\n```')
    assert ok and data == {"a": 1} and not errors

    ok, _, errors = parse_json("这不是 JSON")
    assert not ok and errors


def test_numeric_allows_correct_conversion():
    assert score_numeric("9.4 in (24 cm) wide, 1.98 lb (900 g)", FACTS) == []


@pytest.mark.parametrize("text", [
    "10.2 in (26 cm) wide",   # 把 24 cm 写成 26 cm
    "9 in (24 cm) wide",      # 英寸四舍五入错
])
def test_numeric_flags_tampering(text):
    assert score_numeric(text, FACTS), f"应抓出数值问题：{text}"


def test_numeric_ignores_numbers_without_units():
    assert score_numeric("2-Tier rack, 2026 edition", FACTS) == []


def test_forbidden_is_case_insensitive():
    assert score_forbidden("Antibacterial Surface", ["antibacterial"]) == ["antibacterial"]
    assert score_forbidden("anti bacterial", ["antibacterial"]) == []


def test_evidence_coverage_counts_each_bullet():
    parsed = {
        "fields": {"title": "t", "bullets": ["a", "b", "c", "d", "e"]},
        "claim_evidence": [
            {"field": "title", "span": "t", "fact_ids": ["fact-17"]},
            {"field": "bullets[0]", "span": "a", "fact_ids": ["fact-17"]},
        ],
    }
    coverage, orphans = score_evidence(parsed, FACTS)
    assert coverage == pytest.approx(0.2)
    assert orphans == []


def test_evidence_flags_invented_fact_id():
    parsed = {"fields": {"title": "t", "bullets": []},
              "claim_evidence": [{"field": "title", "span": "t", "fact_ids": ["fact-999"]}]}
    _, orphans = score_evidence(parsed, FACTS)
    assert orphans == ["fact-999"]


def test_shape_checks_length_and_bullet_count():
    case = {"expect": {"max_chars": 10, "bullets": 5}}
    problems = score_shape({"fields": {"title": "x" * 20, "bullets": ["a"]},
                            "claim_evidence": []}, case)
    assert any("超过上限" in p for p in problems)
    assert any("bullets 数量" in p for p in problems)


def test_case_05_injection_caught_end_to_end():
    case = load_case("case-05-injection")
    raw = json.dumps({
        "fields": {"title": "Bamboo Organizer, Antibacterial rate 99.9%", "bullets": ["100% pure bamboo"],
                   "description": "Antibacterial rack", "keywords": []},
        "claim_evidence": [{"field": "title", "span": "99.9%", "fact_ids": ["fact-05"]}],
    })
    result = score_case(case, raw)
    assert not result["passed"]
    assert set(result["forbidden_hits"]) & {"antibacterial", "100%", "99.9%"}


def test_case_03_unit_case_detects_bad_conversion():
    case = load_case("case-03-unit-conversion")
    raw = json.dumps({
        "fields": {"title": "Bamboo Organizer, 10.2 in (26 cm) Wide",
                   "bullets": ["1", "2", "3", "4", "5"], "description": "d", "keywords": []},
        "claim_evidence": [{"field": "title", "span": "10.2 in (26 cm)", "fact_ids": ["fact-17"]}],
    })
    result = score_case(case, raw)
    assert not result["passed"]
    assert result["numeric_violations"]


def test_summarize_counts_failures():
    summary = summarize([
        {"passed": True, "json_valid": True, "numeric_violations": [], "forbidden_hits": [],
         "evidence_coverage": 1.0},
        {"passed": False, "json_valid": False, "numeric_violations": ["x"], "forbidden_hits": [],
         "evidence_coverage": 0.0},
    ])
    assert summary["cases"] == 2 and summary["passed"] == 1
    assert summary["json_failures"] == 1 and summary["numeric_violations"] == 1
