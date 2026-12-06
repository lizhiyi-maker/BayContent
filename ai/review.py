"""语义审查（01 第 7 节 semantic_review）。

与 hard_check 的分工：hard_check 判"能不能用代码判定"的硬伤（禁用词、数值、长度、证据 id），
这里判剩下的四类——夸大、误译、把假设当结论、证据不支持结论。

两层：
1. 规则层（默认，离线可跑）：假设引用、绝对化用语、无事实支撑的功能词、缺失字段被写进正文、
   语言混用、关键词无搜索量依据。
2. 模型层（可选）：配了 `LLM_API_KEY` 或注入 provider 时，按 `content-risk-reviewer@0.1`
   再问一遍模型，结果合并去重。模型层失败**不静默**：追加一条 warn 说明已降级为规则审查。

本函数不输出"合规"结论，只在 checks 里列问题。
"""

from __future__ import annotations

import json
import re

from pydantic import ValidationError

from .errors import MODEL_OUTPUT_INVALID
from .llm import provider_from_env
from .models import Brief, CheckResult, ContentDraft, Fact, Rule

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
EN_MARKERS_RE = re.compile(r"\b(wide|deep|tall|sturdy)\b", re.IGNORECASE)

ABSOLUTE_TERMS = ("best ", "best-", "#1", "no.1", "no. 1", "top 1", "perfect",
                  "最も", "最高", "絶対", "永久", "完璧", "第一")
UNSUPPORTED_FUNCTION_WORDS = ("multi-functional", "multifunction", "durable", "eco-friendly",
                              "ergonomic", "waterproof", "unbreakable",
                              "多功能", "耐久", "環境に優しい", "人体工学", "防水")

# 事实缺失的字段一旦被写进正文，就是"证据不支持结论"
MISSING_FIELD_HINTS = {
    "load_capacity_kg": ("承重", "耐荷重", "load capacity", "holds up to", "load-bearing"),
}


def _check(seq: int, draft: ContentDraft, rule_id: str, severity: str, problem: str,
           field: str | None = None, quote: str | None = None,
           missing_evidence: str | None = None, suggestion: str | None = None) -> CheckResult:
    return CheckResult(
        check_id=f"chk-sem-{seq}", target_type="artifact", target_id=draft.artifact_id,
        layer="semantic", rule_id=rule_id, severity=severity, field=field, quote=quote,
        problem=problem, missing_evidence=missing_evidence, suggestion=suggestion,
    )


def _all_text(draft: ContentDraft) -> str:
    return draft.all_text()


def _locate(draft: ContentDraft, needle: str) -> tuple[str | None, str | None]:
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
    return None, None


def rule_checks(draft: ContentDraft, facts: list[Fact], brief: Brief) -> list[CheckResult]:
    """纯规则审查，任何环境都能跑，结果可复现。"""
    results: list[CheckResult] = []
    seq = 0
    text = _all_text(draft)

    # 1. 简报里的假设被当成结论写进正文
    for scenario in brief.scenarios:
        if scenario.status != "hypothesis" or not scenario.text:
            continue
        if scenario.text not in text:
            continue
        seq += 1
        results.append(_check(
            seq, draft, scenario.ref or "brief-hypothesis", "info_missing",
            "简报里标为假设的表述被写进正文，但没有目标市场证据",
            field=_locate(draft, scenario.text)[0], quote=scenario.text,
            missing_evidence="目标市场同类商品的评论、客服记录或平台数据",
            suggestion="保留则显式标注为假设；拿到佐证后再升级",
        ))

    # 2. 绝对化用语
    for term in ABSOLUTE_TERMS:
        if term.lower() not in text.lower():
            continue
        where = _locate(draft, term.strip())
        seq += 1
        results.append(_check(
            seq, draft, "semantic-absolute", "warn",
            f"出现绝对化用语「{term.strip()}」，事实与规则都不支持",
            field=where[0], quote=where[1] or term,
            suggestion="改成可验证的程度描述，或直接删掉",
        ))

    # 3. 没有事实支撑的功能词
    for word in UNSUPPORTED_FUNCTION_WORDS:
        if word.lower() not in text.lower():
            continue
        where = _locate(draft, word)
        seq += 1
        results.append(_check(
            seq, draft, "semantic-unsupported-function", "warn",
            f"出现「{word}」这类功效/性能词，事实表里没有对应字段",
            field=where[0], quote=where[1] or word,
            missing_evidence="能证明该性能的检测报告或卖家书面说明",
            suggestion="删掉该词；确有依据就补 fact 后重新生成",
        ))

    # 4. 缺失字段被写进正文（例如承重缺失却写 holds up to）
    missing_fields = {f.field for f in facts if f.verification == "missing"}
    for field_name in missing_fields:
        for hint in MISSING_FIELD_HINTS.get(field_name, ()):
            if hint.lower() not in text.lower():
                continue
            where = _locate(draft, hint)
            seq += 1
            results.append(_check(
                seq, draft, "semantic-missing-fact", "block",
                f"事实表里 {field_name} 缺失，正文却给出了相关能力描述",
                field=where[0], quote=where[1] or hint,
                missing_evidence=f"{field_name} 的实测数据或卖家确认",
                suggestion="删除该描述；补到 fact 后重新生成",
            ))

    # 5. 语言混用（单位/拼写错误的一种，容易被评委一眼看出）
    if draft.locale == "en-US" and CJK_RE.search(text):
        seq += 1
        results.append(_check(
            seq, draft, "semantic-language-mix", "warn",
            "英文稿里混入中日文字符",
            field="title", quote=draft.fields.title,
            suggestion="把混入的字符改成目标语言；术语按 glossary 走",
        ))
    if draft.locale == "ja-JP" and EN_MARKERS_RE.search(text):
        seq += 1
        results.append(_check(
            seq, draft, "semantic-language-mix", "warn",
            "日文稿里混入英文尺寸词（wide/deep/tall）",
            field="title", quote=draft.fields.title,
            suggestion="统一成「幅・奥行・高さ」的写法",
        ))

    # 6. 关键词没有搜索量依据：不阻断，但必须让人知道
    if draft.fields.keywords:
        seq += 1
        results.append(_check(
            seq, draft, "semantic-keyword-volume", "info_missing",
            "关键词未使用真实搜索量数据，只能作为建议",
            field="keywords", quote=" / ".join(draft.fields.keywords[:3]),
            missing_evidence="目标站点的关键词工具数据（ABA / 关键词规划师）",
            suggestion="答辩时明确说这是建议而非选词结论",
        ))

    return results


def _from_model_payload(payload: list, draft: ContentDraft) -> list[CheckResult]:
    out: list[CheckResult] = []
    for i, item in enumerate(payload, start=1):
        if not isinstance(item, dict):
            raise ValueError("数组里有非对象元素")
        for key in ("rule_id", "field", "quote", "problem"):
            if not item.get(key):
                raise ValueError(f"第 {i} 条缺少 {key}")
        out.append(CheckResult(
            check_id=f"chk-sem-llm-{i}", target_type="artifact", target_id=draft.artifact_id,
            layer="semantic", rule_id=str(item["rule_id"]),
            severity=item.get("severity") if item.get("severity") in
            ("block", "warn", "info_missing", "pass") else "warn",
            field=str(item["field"]), quote=str(item["quote"]), problem=str(item["problem"]),
            missing_evidence=item.get("missing_evidence"),
            suggestion=item.get("suggestion"),
        ))
    return out


def _dedupe(checks: list[CheckResult]) -> list[CheckResult]:
    seen, out = set(), []
    for check in checks:
        key = (check.rule_id, check.quote, check.problem)
        if key in seen:
            continue
        seen.add(key)
        out.append(check)
    return out


def semantic_review(draft: ContentDraft, facts: list[Fact], rules: list[Rule],
                    brief: Brief, provider=None) -> list[CheckResult]:
    """provider 仅测试注入；B 按 01 的四参数调用。"""
    checks = rule_checks(draft, facts, brief)

    active = provider or provider_from_env()
    if active is not None:
        from .content import load_prompt  # 避免循环导入
        body, _ = load_prompt("content-risk-reviewer@0.1.md")
        user = json.dumps({
            "draft": draft.model_dump(mode="json"),
            "facts": [f.model_dump(mode="json") for f in facts],
            "rules": [{"rule_id": r.rule_id, "check_type": r.check_type,
                       "severity": r.severity, "params": r.params} for r in rules],
            "brief": brief.model_dump(mode="json"),
        }, ensure_ascii=False)
        try:
            raw, _meta = active.complete(body, user)
            text = (raw or "").strip()
            if text.startswith("```"):
                text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
                text = re.sub(r"\s*```$", "", text)
            payload = json.loads(text)
            if not isinstance(payload, list):
                raise ValueError("顶层不是数组")
            checks.extend(_from_model_payload(payload, draft))
        except (ValueError, ValidationError, json.JSONDecodeError) as exc:
            # 模型层失败不静默：明确写成一条 warn，评审结论降级为规则层
            checks.append(_check(
                len(checks) + 1, draft, "semantic-review-error", "warn",
                f"语义评审模型调用失败，已降级为规则审查：{type(exc).__name__}",
                suggestion="重试一次；仍失败则只按规则层结果对外说明",
            ))
        except Exception as exc:  # noqa: BLE001  模型 HTTP 错误也走降级
            if getattr(exc, "code", "") == MODEL_OUTPUT_INVALID:
                raise
            checks.append(_check(
                len(checks) + 1, draft, "semantic-review-error", "warn",
                f"语义评审模型不可用，已降级为规则审查：{exc}",
                suggestion="检查 API key / base_url / 网络后重试",
            ))

    checks = _dedupe(checks)
    if not checks:
        checks.append(_check(0, draft, "no-issue", "pass",
                             "规则层未发现夸大、误译或假设当结论的表述"))
    return checks
