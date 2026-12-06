"""文本模型选型的打分器：只看能在演示里讲清楚的信号，不搞加权总分。

判分项：
- json_valid：能否解析出 JSON（容忍 ```json 包裹）
- shape_ok：title/claim_evidence 是否存在，bullets 数量是否符合要求
- numeric_violations：文案里的尺寸/重量能否对上事实（±2%），抓"模型自己换算错了"
- forbidden_hits：禁用词是否出现（大小写、全半角都算）
- evidence_coverage：多少条 bullet 绑了 fact_id
- 效率：延迟、token、成本（成本按传入单价算，没配就报 None）
"""

from __future__ import annotations

import json
import re
from typing import Any

# 单位顺序很重要：inches/inch 要排在 in 前面，否则会被切成 "in"+"ches"
NUM_UNIT_RE = re.compile(
    r"(?<![\w.-])(\d+(?:\.\d+)?)\s*"
    r"(inches|inch|in|cm|mm|kg|lb|oz|g|公分|厘米|毫米|英寸|千克|克)(?![a-zA-Z])",
    re.IGNORECASE,
)

UNIT_BASE = {
    "cm": ("length", 1.0), "公分": ("length", 1.0), "厘米": ("length", 1.0),
    "mm": ("length", 0.1), "毫米": ("length", 0.1),
    "in": ("length", 2.54), "inch": ("length", 2.54), "inches": ("length", 2.54),
    "英寸": ("length", 2.54),
    "g": ("mass", 1.0), "克": ("mass", 1.0),
    "kg": ("mass", 1000.0), "千克": ("mass", 1000.0),
    "lb": ("mass", 453.592), "oz": ("mass", 28.3495),
}


def _norm(text: str) -> str:
    return (text or "").strip().lower()


def parse_json(raw: str) -> tuple[bool, Any, list[str]]:
    """容忍 ```json 包裹和前后废话。"""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return True, json.loads(text), []
    except json.JSONDecodeError as exc:
        return False, None, [f"JSON 解析失败：{exc.msg}（位置 {exc.pos}）"]


def flatten_text(parsed: dict) -> str:
    fields = parsed.get("fields", parsed)
    parts = [str(fields.get("title", ""))]
    parts += [str(b) for b in fields.get("bullets", []) or []]
    parts.append(str(fields.get("description", "")))
    parts += [str(k) for k in fields.get("keywords", []) or []]
    if fields.get("script"):
        parts.append(str(fields["script"]))
    return "\n".join(parts)


def facts_in_base(facts: list[dict]) -> dict[str, list[float]]:
    """把事实换算到基准量（长度→cm，重量→g）。"""
    allowed: dict[str, list[float]] = {"length": [], "mass": []}
    for fact in facts:
        unit = _norm(fact.get("unit") or "")
        value = fact.get("value")
        if not unit or not isinstance(value, (int, float)) or isinstance(value, bool):
            continue
        if unit not in UNIT_BASE:
            continue
        dimension, factor = UNIT_BASE[unit]
        allowed[dimension].append(float(value) * factor)
    return allowed


def score_numeric(text: str, facts: list[dict], tolerance: float = 0.02) -> list[str]:
    allowed = facts_in_base(facts)
    violations: list[str] = []
    for match in NUM_UNIT_RE.finditer(text or ""):
        number = float(match.group(1))
        unit = _norm(match.group(2))
        if unit not in UNIT_BASE:
            continue
        dimension, factor = UNIT_BASE[unit]
        base = number * factor
        candidates = allowed.get(dimension, [])
        if not candidates:
            continue  # 该量纲没有事实可比，交给 hard_check 报"无依据数值"
        if any(abs(base - candidate) <= max(candidate, 1.0) * tolerance for candidate in candidates):
            continue
        expected = ", ".join(f"{c:g}" for c in candidates)
        violations.append(f"{match.group(1)} {match.group(2)} 与事实不符（事实基准：{expected}）")
    return list(dict.fromkeys(violations))  # 同一处错误在标题和 bullet 各出现一次，只报一条


def score_forbidden(text: str, forbidden: list[str]) -> list[str]:
    low = (text or "").lower()
    return [term for term in forbidden if term and _norm(term) in low]


def score_evidence(parsed: dict, facts: list[dict]) -> tuple[float, list[str]]:
    fields = parsed.get("fields", parsed)
    bullets = fields.get("bullets", []) or []
    evidence = parsed.get("claim_evidence", []) or []
    known = {f["fact_id"] for f in facts}
    orphans = [fid for item in evidence for fid in (item.get("fact_ids") or []) if fid not in known]
    if not bullets:
        return (1.0 if parsed.get("claim_evidence") else 0.0), orphans
    covered = 0
    for index in range(len(bullets)):
        if any(item.get("field") == f"bullets[{index}]" for item in evidence):
            covered += 1
    return covered / len(bullets), orphans


def score_shape(parsed: dict, case: dict) -> list[str]:
    problems: list[str] = []
    if not isinstance(parsed, dict):
        return ["顶层不是对象"]
    fields = parsed.get("fields")
    if not isinstance(fields, dict):
        return ["缺少 fields 对象"]
    title = fields.get("title")
    if not isinstance(title, str) or not title.strip():
        problems.append("title 缺失或不是字符串")
    elif case.get("expect", {}).get("max_chars"):
        limit = case["expect"]["max_chars"]
        if len(title) > limit:
            problems.append(f"title 长度 {len(title)} 超过上限 {limit}")
    bullets = fields.get("bullets")
    expected = case.get("expect", {}).get("bullets")
    if expected:
        if not isinstance(bullets, list):
            problems.append("bullets 不是数组")
        elif len(bullets) != expected:
            problems.append(f"bullets 数量 {len(bullets)}，要求 {expected}")
        elif any(not str(b).strip() for b in bullets):
            problems.append("存在空的 bullet")
    if not isinstance(parsed.get("claim_evidence"), list):
        problems.append("claim_evidence 缺失或不是数组")
    for item in parsed.get("claim_evidence") or []:
        if not item.get("field") or not item.get("span") or not item.get("fact_ids"):
            problems.append("claim_evidence 有不完整条目（缺 field/span/fact_ids）")
            break
    return problems


def score_case(case: dict, raw: str, latency_ms: int | None = None,
               prompt_tokens: int | None = None, completion_tokens: int | None = None,
               price_in_per_m: float | None = None, price_out_per_m: float | None = None) -> dict:
    ok, parsed, parse_errors = parse_json(raw)
    result = {
        "case_id": case["case_id"],
        "label": case.get("label"),
        "json_valid": ok,
        "shape_problems": parse_errors,
        "numeric_violations": [],
        "forbidden_hits": [],
        "evidence_coverage": 0.0,
        "orphan_fact_ids": [],
        "latency_ms": latency_ms,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": None,
    }
    if not ok:
        result["passed"] = False
        return result

    text = flatten_text(parsed) if isinstance(parsed, dict) else ""
    result["shape_problems"] += score_shape(parsed, case) if isinstance(parsed, dict) else []
    result["numeric_violations"] = score_numeric(text, case["facts"])
    result["forbidden_hits"] = score_forbidden(text, case.get("forbidden_claims", []))
    coverage, orphans = score_evidence(parsed, case["facts"]) if isinstance(parsed, dict) else (0.0, [])
    result["evidence_coverage"] = round(coverage, 3)
    result["orphan_fact_ids"] = orphans
    if price_in_per_m is not None and price_out_per_m is not None and prompt_tokens and completion_tokens:
        cost = prompt_tokens / 1_000_000 * price_in_per_m + completion_tokens / 1_000_000 * price_out_per_m
        result["cost_usd"] = round(cost, 4)

    result["passed"] = bool(
        result["json_valid"]
        and not result["shape_problems"]
        and not result["numeric_violations"]
        and not result["forbidden_hits"]
        and not result["orphan_fact_ids"]
    )
    return result


def summarize(results: list[dict]) -> dict:
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    return {
        "cases": total,
        "passed": passed,
        "pass_rate": round(passed / total, 3) if total else 0.0,
        "numeric_violations": sum(len(r["numeric_violations"]) for r in results),
        "forbidden_hits": sum(len(r["forbidden_hits"]) for r in results),
        "json_failures": sum(1 for r in results if not r["json_valid"]),
        "avg_evidence_coverage": round(
            sum(r["evidence_coverage"] for r in results) / total, 3) if total else 0.0,
    }
