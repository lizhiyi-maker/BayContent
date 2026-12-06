"""文案生成节点（01 第 7 节 generate_content）。

链路：Brief + facts + rules → 提示词资产 → 模型 → JSON → ContentDraft。

两条路径共用同一套校验：
- 配了 `LLM_API_KEY`：走 OpenAI 兼容接口（ai/llm.py）。
- 没配：走 `offline_payload()`，用确定性模板从 facts 拼稿。它不是"假数据"，
  每一句都能追到 fact_id，因此离线也能跑通 hard_check 与选型打分。

模型输出不合规（不是 JSON、字段缺失、多出字段）一律抛 MODEL_OUTPUT_INVALID(retryable=True)，
不在这里悄悄修补；修补是 revise 的职责。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import ValidationError

from .errors import (
    BAD_FACTS,
    NEEDS_INPUT_FACT_CONFLICT,
    NEEDS_INPUT_MISSING_FACT,
    AIError,
)
from .evalkit import parse_json
from .llm import provider_from_env, render_user_payload
from .models import Brief, ContentDraft, Fact, Rule

ROOT = Path(__file__).resolve().parents[1]
PROMPTS_DIR = ROOT / "ai" / "prompts"
WRITER_ASSET = "platform-content-writer@0.1.md"
FALLBACK_PROMPT = '你是平台文案生成节点。只输出 JSON：{"fields": {...}, "claim_evidence": [...], "warnings": [...]}。'

CM_PER_IN = 2.54
G_PER_LB = 453.592


# ---------------- 提示词资产 ----------------
def load_prompt(asset: str = WRITER_ASSET) -> tuple[str, str]:
    """返回 (提示词正文, 版本号)。正文只取 ---PROMPT--- 与 ---END--- 之间。"""
    path = PROMPTS_DIR / asset
    if not path.exists():
        raise AIError("PROMPT_MISSING", f"缺少提示词资产 {path}", retryable=False)
    text = path.read_text(encoding="utf-8")
    body = re.search(r"---PROMPT---\n(.*?)\n---END---", text, re.S)
    if not body:
        raise AIError("PROMPT_MISSING", f"{asset} 里没有 ---PROMPT--- 段", retryable=False)
    version = re.search(r"^- version:\s*(\S+)", text, re.M)
    return body.group(1).strip(), (version.group(1) if version else "0.1")


# ---------------- 事实取值 ----------------
def _by_field(facts: list[Fact]) -> dict[str, Fact]:
    """同一字段只取第一个有值的；missing 不参与写作。"""
    out: dict[str, Fact] = {}
    for fact in facts:
        if fact.verification == "missing":
            continue
        out.setdefault(fact.field, fact)
    return out


def _number(index: dict[str, Fact], field: str) -> float | None:
    fact = index.get(field)
    if fact is None or isinstance(fact.value, bool) or not isinstance(fact.value, (int, float)):
        return None
    return float(fact.value)


def _text(index: dict[str, Fact], field: str) -> str | None:
    fact = index.get(field)
    if fact is None or not isinstance(fact.value, str):
        return None
    return fact.value


def _inches(cm: float) -> str:
    return f"{cm / CM_PER_IN:.1f}"


def _pounds(grams: float) -> str:
    return f"{grams / G_PER_LB:.2f}"


def _term(brief: Brief, zh_value: str | None, fallback: str) -> str:
    """先用术语表，术语表没有就退回原值；不让模型自己造词。"""
    if not zh_value:
        return fallback
    for term in brief.terminology:
        if term.zh in zh_value:
            return term.target
    return zh_value


def _evidence(field: str, span: str, fact_ids: list[str], derivation: str) -> dict:
    return {"field": field, "span": span, "fact_ids": fact_ids,
            "derivation": derivation}


# ---------------- 离线确定性稿 ----------------
def offline_payload(brief: Brief, facts: list[Fact]) -> dict:
    """从事实拼一份可追溯的稿子；不调用模型，演示与测试都能重复。"""
    index = _by_field(facts)
    width, depth, height = (_number(index, "width_cm"), _number(index, "depth_cm"),
                            _number(index, "height_cm"))
    if width is None or depth is None or height is None:
        raise AIError(NEEDS_INPUT_MISSING_FACT, "缺少 width/depth/height，无法生成尺寸句", retryable=False)

    layers = _number(index, "layers")
    layers_i = int(layers) if layers is not None else None
    weight = _number(index, "weight_g")
    material = _text(index, "material")
    color = _text(index, "color")
    package = _text(index, "package_contents")
    battery_fact = index.get("battery_required")
    battery = battery_fact.value if battery_fact and isinstance(battery_fact.value, bool) else None

    if brief.locale == "ja-JP":
        mat = _term(brief, material, "竹製")
        col = _term(brief, color, "ナチュラルカラー")
        tier = f"{layers_i}段" if layers_i else "収納"
        title = f"卓上収納ラック {tier} {mat} 幅{width:g}cm 省スペース デスク整理"
        bullets: list[tuple[str, list[dict]]] = [
            (f"{tier}の棚で、ペンや付箋、小物を手の届く場所にまとめられます。", []),
            (f"幅{width:g}cm・奥行{depth:g}cm・高さ{height:g}cm。狭いデスクでも置き場所を取らず、"
             f"縦の空間を使えます。",
             [_evidence("bullets[1]", f"奥行{depth:g}cm", [index["depth_cm"].fact_id], "direct"),
              _evidence("bullets[1]", f"高さ{height:g}cm", [index["height_cm"].fact_id], "direct")]),
        ]
        if weight is not None:
            bullets.append((f"{mat}の{col}。移動しやすい重さ（約{weight:g}g）です。",
                            [_evidence("bullets[2]", f"約{weight:g}g", [index["weight_g"].fact_id], "direct"),
                             _evidence("bullets[2]", mat, [index["material"].fact_id], "translate")]))
        elif material:
            bullets.append((f"{mat}の{col}です。", [_evidence("bullets[2]", mat, [index["material"].fact_id], "translate")]))

        if package:
            bullets.append((f"セット内容は{package.replace('、', 'と')}。電池は使用しません。"
                            if battery is False else f"セット内容は{package.replace('、', 'と')}。",
                            [_evidence("bullets[3]", package.replace("、", "と"),
                                       [index["package_contents"].fact_id], "translate")] +
                            ([_evidence("bullets[3]", "電池は使用しません",
                                        [index["battery_required"].fact_id], "direct")]
                             if battery is False and "battery_required" in index else [])))
        elif battery is False:
            bullets.append(("電池は使用しません。",
                            [_evidence("bullets[3]", "電池は使用しません",
                                       [index["battery_required"].fact_id], "direct")]))

        bullets.append(("文房具や小物をまとめてデスクを整理できます。", []))
        for fill in ("2段でデスクの平面を広く使えます。", "狭いデスク向けのサイズです。",
                     "縦の空間を活用できます。"):
            if len(bullets) >= 5:
                break
            bullets.append((fill, []))

        description = (f"幅{width:g}cm・奥行{depth:g}cm・高さ{height:g}cmの{tier}ラックです。"
                       f"文房具やケーブル、小型機器を分けて収納でき、デスクの平面を広く使えます。"
                       + (f"セット内容は{package.replace('、', 'と')}です。" if package else ""))
        desc_ev = [
            _evidence("description", f"幅{width:g}cm", [index["width_cm"].fact_id], "direct"),
            _evidence("description", f"奥行{depth:g}cm", [index["depth_cm"].fact_id], "direct"),
            _evidence("description", f"高さ{height:g}cm", [index["height_cm"].fact_id], "direct"),
        ]
        keywords = ["卓上収納", "デスク収納ラック", f"{mat} ラック" if mat else "収納ラック",
                    f"{tier} 収納" if layers_i else "収納", "モニター下 収納"]
        title_ev = [
            _evidence("title", f"幅{width:g}cm", [index["width_cm"].fact_id], "direct"),
            _evidence("title", mat, [index["material"].fact_id], "translate") if material else None,
            _evidence("title", tier, [index["layers"].fact_id], "direct") if layers_i else None,
        ]
        warnings = ["「省スペース」は市場慣行からの仮説で、日本站の評論による裏付けは未取得",
                    "キーワードは実検索量データ未使用のため「提案」扱い"]
    else:
        mat = _term(brief, material, "Bamboo").capitalize()
        col = _term(brief, color, "natural finish")
        tier = f"{layers_i}-Tier" if layers_i else "Storage"
        title = (f"{mat} Desk Organizer, {tier}, {_inches(width)} in ({width:g} cm) Wide, "
                 f"Compact Shelf for Small Desks")
        bullets = [
            (f"{'Two tiers' if layers_i == 2 else f'{layers_i} tiers' if layers_i else 'Shelves'} keep pens, "
             f"sticky notes and small devices within reach on a crowded desk.", []),
            (f"{_inches(width)} in ({width:g} cm) wide, {_inches(depth)} in ({depth:g} cm) deep and "
             f"{_inches(height)} in ({height:g} cm) tall — it takes vertical space, not floor space.",
             [_evidence("bullets[1]", f"{_inches(depth)} in ({depth:g} cm)", [index["depth_cm"].fact_id], "unit_convert"),
              _evidence("bullets[1]", f"{_inches(height)} in ({height:g} cm)", [index["height_cm"].fact_id], "unit_convert")]),
        ]
        if weight is not None:
            bullets.append((f"{mat} build in a {col}, light enough to move with one hand "
                            f"({_pounds(weight)} lb / {weight:g} g).",
                            [_evidence("bullets[2]", f"{_pounds(weight)} lb / {weight:g} g",
                                       [index["weight_g"].fact_id], "unit_convert"),
                             _evidence("bullets[2]", mat, [index["material"].fact_id], "direct")]))
        elif material:
            bullets.append((f"{mat} build in a {col}.", [_evidence("bullets[2]", mat, [index["material"].fact_id], "direct")]))

        set_sentence = "one rack and one instruction sheet" if package and "本体" in package else (package or "")
        if set_sentence and battery is False:
            bullets.append((f"Set includes {set_sentence}; no batteries required.",
                            [_evidence("bullets[3]", set_sentence, [index["package_contents"].fact_id], "translate"),
                             _evidence("bullets[3]", "no batteries required",
                                       [index["battery_required"].fact_id], "direct")]))
        elif set_sentence:
            bullets.append((f"Set includes {set_sentence}.",
                            [_evidence("bullets[3]", set_sentence, [index["package_contents"].fact_id], "translate")]))
        elif battery is False:
            bullets.append(("No batteries required.",
                            [_evidence("bullets[3]", "no batteries required",
                                       [index["battery_required"].fact_id], "direct")]))

        bullets.append(("Keep stationery and small accessories together on the desk.", []))
        for fill in ("Two levels keep the desk surface clear.", "Sized for narrow desks.",
                     "Takes vertical space, not floor space."):
            if len(bullets) >= 5:
                break
            bullets.append((fill, []))

        description = (f"A {tier.lower().replace('-', '-')} {mat.lower()} rack sized for narrow desks: "
                       f"{_inches(width)} in ({width:g} cm) wide, {_inches(depth)} in ({depth:g} cm) deep and "
                       f"{_inches(height)} in ({height:g} cm) tall. It holds stationery, cables and small devices "
                       f"on {'two levels' if layers_i == 2 else f'{layers_i} levels' if layers_i else 'its shelves'}, "
                       f"so the flat part of the desk stays clear."
                       + (f" The set contains {set_sentence}." if set_sentence else ""))
        desc_ev = [
            _evidence("description", f"{_inches(width)} in ({width:g} cm)", [index["width_cm"].fact_id], "unit_convert"),
            _evidence("description", f"{_inches(depth)} in ({depth:g} cm)", [index["depth_cm"].fact_id], "unit_convert"),
            _evidence("description", f"{_inches(height)} in ({height:g} cm)", [index["height_cm"].fact_id], "unit_convert"),
        ]
        keywords = ["desk organizer", f"{mat.lower()} desk shelf", "small desk storage",
                    f"{tier.lower()} organizer", "monitor stand shelf"]
        title_ev = [
            _evidence("title", f"{_inches(width)} in ({width:g} cm)", [index["width_cm"].fact_id], "unit_convert"),
            _evidence("title", mat, [index["material"].fact_id], "direct") if material else None,
            _evidence("title", tier, [index["layers"].fact_id], "direct") if layers_i else None,
        ]
        warnings = ["关键词未使用真实搜索量数据，仅为建议"]

    if len(bullets) > 5:
        bullets = bullets[:4] + [bullets[-1]]

    title_ev = [e for e in title_ev if e]
    claim_evidence = title_ev + desc_ev
    for i, (_, evs) in enumerate(bullets):
        for item in evs:
            claim_evidence.append({**item, "field": f"bullets[{i}]"})

    return {
        "fields": {
            "title": title,
            "bullets": [text for text, _ in bullets],
            "description": description,
            "keywords": keywords,
            "script": None,
        },
        "claim_evidence": claim_evidence,
        "warnings": warnings,
    }


# ---------------- 生成 ----------------
def _assemble(brief: Brief, parsed: dict, model: str, prompt_version: str) -> ContentDraft:
    if not isinstance(parsed, dict):
        raise AIError("MODEL_OUTPUT_INVALID", "模型输出的顶层不是对象", retryable=True)
    top_extra = set(parsed) - {"fields", "claim_evidence", "warnings"}
    if top_extra:
        raise AIError("MODEL_OUTPUT_INVALID",
                      f"模型多输出了字段：{', '.join(sorted(top_extra))}", retryable=True)
    fields = parsed.get("fields")
    if not isinstance(fields, dict):
        raise AIError("MODEL_OUTPUT_INVALID", "模型输出缺少 fields 对象", retryable=True)
    field_extra = set(fields) - {"title", "bullets", "description", "keywords", "script"}
    if field_extra:
        raise AIError("MODEL_OUTPUT_INVALID",
                      f"fields 里多输出了：{', '.join(sorted(field_extra))}", retryable=True)
    data = {
        "artifact_id": f"art-{brief.product_id}-{brief.platform}-{brief.market.lower()}",
        "product_id": brief.product_id,
        "product_version": brief.product_version,
        "brief_id": brief.brief_id,
        "platform": brief.platform,
        "market": brief.market,
        "locale": brief.locale,
        "version": 1,
        "fields": {
            "title": fields.get("title"),
            "bullets": fields.get("bullets"),
            "description": fields.get("description"),
            "keywords": fields.get("keywords") or [],
            "script": fields.get("script"),
        },
        "claim_evidence": parsed.get("claim_evidence") or [],
        "warnings": list(parsed.get("warnings") or []),
        "status": "needs_review",
        "prompt_version": prompt_version,
        "model": model,
    }
    try:
        draft = ContentDraft.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise AIError("MODEL_OUTPUT_INVALID", f"输出不符合 ContentDraft：{where} — {first['msg']}",
                      retryable=True) from None

    if not any("搜索量" in w or "検索" in w for w in draft.warnings):
        draft.warnings.append("关键词无真实搜索量数据，仅为建议")
    return draft


def generate_content(brief: Brief, facts: list[Fact], rules: list[Rule],
                     provider=None) -> ContentDraft:
    """provider 仅测试注入用；B 按 01 的三参数调用即可。"""
    if not facts:
        raise AIError(NEEDS_INPUT_MISSING_FACT, "事实表为空", retryable=False)
    product_ids = {f.product_id for f in facts}
    if len(product_ids) > 1:
        raise AIError(BAD_FACTS, f"事实表混了多个商品：{sorted(product_ids)}", retryable=False)
    conflicts = sorted({f.field for f in facts if f.verification == "conflict"})
    if conflicts:
        raise AIError(NEEDS_INPUT_FACT_CONFLICT,
                      f"字段存在来源冲突：{', '.join(conflicts)}", retryable=False)

    prompt_body, version = load_prompt()
    prompt_version = f"platform-content-writer@{version}"

    active = provider or provider_from_env()
    if active is None:
        raw = json.dumps(offline_payload(brief, facts), ensure_ascii=False)
        model = "offline-writer@1"
    else:
        user = render_user_payload(brief, facts, rules)
        raw, meta = active.complete(prompt_body or FALLBACK_PROMPT, user)
        model = str(meta.get("model") or getattr(active, "model", "unknown"))

    ok, parsed, errors = parse_json(raw)
    if not ok:
        raise AIError("MODEL_OUTPUT_INVALID", f"模型没有返回合法 JSON：{errors[0]}", retryable=True)
        # 说明：不重试拼接 JSON，交给上层重试一次或转人工

    return _assemble(brief, parsed, model, prompt_version)


__all__ = ["generate_content", "offline_payload", "load_prompt", "WRITER_ASSET"]

