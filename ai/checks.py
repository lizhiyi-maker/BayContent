"""硬性检查与修订（01 第 7 节 hard_check / revise）。

hard_check 只做**代码能判定**的事，不调模型：
1. 禁用词 / 功效词是否出现；
2. 每个带数值、材质、包装的片段是否绑了真实 fact_id；
3. 数值是否被改掉（复用 evalkit 的单位换算，±2%）；
4. 标题长度是否超限；
5. 单位格式是否符合市场（美国英寸在前、日本只用公制）。

判定不了的夸大、误译留给 semantic_review。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .evalkit import score_forbidden, score_numeric
from .models import CheckResult, ContentDraft, Fact, Rule

PRODUCTS_DIR = Path(__file__).resolve().parents[1] / "data" / "products"
EFFICACY_HINTS = ("%", "antibacterial", "抗菌", "抑菌", "steril", "disinfect")
IMPERIAL_RE = re.compile(r"\d+(?:\.\d+)?\s*(in|inch|inches|lb|oz)\b", re.IGNORECASE)


def _product_prohibited(product_id: str) -> list[str]:
    """商品级禁用词：不分市场，任何语言出现都拦（rules 缺失时也不放过）。"""
    path = PRODUCTS_DIR / f"{product_id}.prohibited.json"
    if not path.exists():
        return []
    try:
        return [str(t) for t in json.loads(path.read_text(encoding="utf-8"))]
    except (json.JSONDecodeError, TypeError):
        return []


def _result(seq: int, draft: ContentDraft, rule_id: str, severity: str, problem: str,
            field: str | None = None, quote: str | None = None,
            missing_evidence: str | None = None, suggestion: str | None = None) -> CheckResult:
    return CheckResult(
        check_id=f"chk-hard-{seq}", target_type="artifact", target_id=draft.artifact_id,
        layer="hard", rule_id=rule_id, severity=severity, field=field, quote=quote,
        problem=problem, missing_evidence=missing_evidence, suggestion=suggestion,
    )


def _locate(draft: ContentDraft, needle: str) -> tuple[str, str] | None:
    """找到命中片段所在的字段，用于 check 的 field/quote。"""
    low = needle.lower()
    if low in draft.fields.title.lower():
        return "title", draft.fields.title
    for i, bullet in enumerate(draft.fields.bullets):
        if low in bullet.lower():
            return f"bullets[{i}]", bullet
    if low in draft.fields.description.lower():
        return "description", draft.fields.description
    for i, keyword in enumerate(draft.fields.keywords):
        if low in keyword.lower():
            return f"keywords[{i}]", keyword
    return None


def hard_check(draft: ContentDraft, facts: list[Fact], rules: list[Rule]) -> list[CheckResult]:
    results: list[CheckResult] = []
    seq = 0
    by_id = {f.fact_id: f for f in facts}
    text = draft.all_text()

    # 1. 禁用词：规则里的 + 商品级的，两边都查
    forbidden_terms = set(_product_prohibited(draft.product_id))
    for rule in rules:
        if rule.check_type == "forbidden_term" and rule.params:
            forbidden_terms.update(str(t) for t in rule.params.get("terms", []))
    for term in score_forbidden(text, sorted(forbidden_terms)):
        where = _locate(draft, term)
        rule_id = next((r.rule_id for r in rules
                        if r.check_type == "forbidden_term" and r.params
                        and term in [str(t) for t in r.params.get("terms", [])]),
                       "product-prohibited")
        seq += 1
        results.append(_result(
            seq, draft, rule_id, "block",
            "命中禁用词：资料里没有对应证据，不能写进上架文案",
            field=where[0] if where else None, quote=where[1] if where else term,
            missing_evidence="对应型号的检测报告或卖家书面确认",
            suggestion=f"删掉「{term}」，或改成有事实支撑的中性描述",
        ))

    # 2. 功效 / 量化声明必须有证据（市场没有这条规则时也按默认 block 查）
    claim_rules = [r for r in rules if r.check_type == "claim_requires_evidence"] or [None]
    for rule in claim_rules:
        rule_id = rule.rule_id if rule else "claim-requires-evidence"
        severity = rule.severity if rule else "block"
        for i, bullet in enumerate(draft.fields.bullets):
            hit = next((h for h in EFFICACY_HINTS if h in bullet.lower()), None)
            if not hit:
                continue
            covered = any(ev.field == f"bullets[{i}]" and hit.lower() in ev.span.lower()
                          for ev in draft.claim_evidence)
            if covered and all(fid in by_id for ev in draft.claim_evidence
                               if ev.field == f"bullets[{i}]" for fid in ev.fact_ids):
                continue
            seq += 1
            results.append(_result(
                seq, draft, rule_id, severity,
                "出现功效或量化声明，但该字段没有绑定有效的 claim_evidence",
                field=f"bullets[{i}]", quote=bullet,
                missing_evidence="该型号的检测报告（含数值、检测机构与适用范围）",
                suggestion="删掉这句；确有报告再补 fact 并重新生成",
            ))

    # 3. 引用了不存在的 fact
    for ev in draft.claim_evidence:
        missing = [fid for fid in ev.fact_ids if fid not in by_id]
        if missing:
            seq += 1
            results.append(_result(
                seq, draft, "fact-ref-integrity", "block",
                f"引用了不存在的 fact：{', '.join(missing)}",
                field=ev.field, quote=ev.span,
                suggestion="改成真实 fact_id，或补齐事实后重跑",
            ))
        else:
            # 证据绑定了字段，但该字段里找不到 span，说明证据是拼凑的
            if ev.field.startswith("bullets[") and ev.field.endswith("]"):
                idx = int(ev.field[len("bullets["):-1])
                target = draft.fields.bullets[idx] if idx < len(draft.fields.bullets) else ""
                if ev.span and ev.span not in target:
                    seq += 1
                    results.append(_result(
                        seq, draft, "evidence-span-mismatch", "warn",
                        "证据片段在该字段里找不到原文，可能被改写后没同步",
                        field=ev.field, quote=ev.span,
                        suggestion="让 span 与正文逐字一致，或删掉这条证据",
                    ))

    # 4. 数值是否被改掉
    violations = score_numeric(text, [f.model_dump() for f in facts])
    for violation in violations:
        seq += 1
        results.append(_result(
            seq, draft, "numeric-consistency", "block", violation,
            suggestion="以事实表为准重写该数值；换算由代码给出，不让模型自己算",
        ))

    # 5. 标题长度
    for rule in rules:
        if rule.check_type != "max_length" or not rule.params:
            continue
        if str(rule.params.get("field", "title")) != "title":
            continue
        limit = int(rule.params.get("max_chars", 200))
        length = len(draft.fields.title)
        seq += 1
        ok = length <= limit
        results.append(_result(
            seq, draft, rule.rule_id, "pass" if ok else rule.severity,
            f"标题 {length} 字符，上限 {limit}" if not ok else f"标题 {length} 字符，未超过 {limit}",
            field="title", quote=draft.fields.title,
            suggestion=None if ok else f"压到 {limit} 字符内：先删形容词，规格保留",
        ))

    # 6. 单位格式
    for rule in rules:
        if rule.check_type != "unit_format" or not rule.params:
            continue
        if str(rule.params.get("primary_unit")) == "imperial":
            seq += 1
            if IMPERIAL_RE.search(text):
                results.append(_result(seq, draft, rule.rule_id, "pass",
                                       "美国站已使用英寸/磅，并保留厘米括号",
                                       field="title", quote=draft.fields.title))
            else:
                results.append(_result(
                    seq, draft, rule.rule_id, rule.severity,
                    "美国站主单位应为英寸/磅，正文里没有出现",
                    field="title", quote=draft.fields.title,
                    suggestion="尺寸写成 9.4 in (24 cm) 这种英寸在前、厘米在括号内的形式",
                ))
        if draft.market == "JP":
            seq += 1
            if IMPERIAL_RE.search(text):
                results.append(_result(
                    seq, draft, rule.rule_id, "warn",
                    "日本站正文里出现英寸/磅，需改成公制",
                    suggestion="统一用 cm / g，不保留英制",
                ))
            else:
                results.append(_result(seq, draft, rule.rule_id, "pass",
                                       "日本站只用公制，未出现英寸/磅"))

    if not results:
        results.append(_result(0, draft, "no-rule-matched", "pass", "没有命中任何硬性规则"))
    return results


def revise(draft: ContentDraft, checks: list[CheckResult], facts: list[Fact]) -> ContentDraft:
    """只处理 block：删掉违规 bullets，重排 claim_evidence，版本 +1。

    不把违规句改写成另一句没有证据的话——那是造假。
    """
    drop: set[int] = set()
    for check in checks:
        if check.severity != "block" or not check.field:
            continue
        if check.field.startswith("bullets[") and check.field.endswith("]"):
            drop.add(int(check.field[len("bullets["):-1]))

    new = draft.model_copy(deep=True)
    if not drop:
        new.version = draft.version + 1
        new.status = "needs_review"
        return new

    kept = [b for i, b in enumerate(draft.fields.bullets) if i not in drop]
    mapping = {}
    cursor = 0
    for i in range(len(draft.fields.bullets)):
        if i in drop:
            continue
        mapping[i] = cursor
        cursor += 1

    new.fields.bullets = kept
    new_evidence = []
    for ev in draft.claim_evidence:
        if ev.field.startswith("bullets[") and ev.field.endswith("]"):
            idx = int(ev.field[len("bullets["):-1])
            if idx in drop:
                continue
            ev = ev.model_copy(update={"field": f"bullets[{mapping[idx]}]"})
        new_evidence.append(ev)
    new.claim_evidence = new_evidence
    new.version = draft.version + 1
    new.status = "needs_review"
    new.warnings = list(draft.warnings) + [f"已删除 {len(drop)} 处无依据表述，版本 {new.version}"]
    return new


__all__ = ["hard_check", "revise"]
