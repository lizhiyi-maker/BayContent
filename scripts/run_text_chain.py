"""跑通文案链路：CSV 事实 → 简报 → 生成 → 硬检 → 修订。

用法：
    python scripts/run_text_chain.py                 # 美国站 + 日本站
    python scripts/run_text_chain.py --market JP     # 只跑日本站
    LLM_API_KEY=... python scripts/run_text_chain.py # 走真模型

产物写到 data/demo/<market>.json（brief / draft / checks / revised），
方便答辩时直接翻"这一步凭什么判它不合格"。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai import (  # noqa: E402
    build_brief,
    extract_facts,
    generate_content,
    hard_check,
    load_insights,
    load_rules,
    revise,
    semantic_review,
)
from ai.models import SourceFile  # noqa: E402

CSV_PATH = ROOT / "data" / "products" / "supplier-sheet-v1.csv"
OUT_DIR = ROOT / "data" / "demo"
CATEGORY = "home_storage"


def load_demo_facts():
    return extract_facts([SourceFile(filename=CSV_PATH.name,
                                    content=CSV_PATH.read_bytes(),
                                    media_type="text/csv")])


def run_market(market: str, tamper: bool = False) -> dict:
    facts = load_demo_facts()
    rules = load_rules("amazon", market, CATEGORY)
    insights = load_insights([])
    brief = build_brief(facts, "amazon", market, insights, rules)
    draft = generate_content(brief, facts, rules)

    if tamper:
        # 模拟"模型自己加了功效词"：用来证明 hard_check 真的抓得住，不是摆设
        draft = draft.model_copy(deep=True)
        draft.fields.bullets[0] = ("Antibacterial surface with 99.9% protection, "
                                   "best seller on Amazon." if market == "US"
                                   else "抗菌加工で99.9%の除菌、ベストセラー商品です。")

    checks = hard_check(draft, facts, rules) + semantic_review(draft, facts, rules, brief)
    revised = revise(draft, checks, facts)

    blocking = [c for c in checks if c.severity == "block"]
    print(f"\n=== {market} / {brief.locale} / model={draft.model} ===")
    print(f"标题（{len(draft.fields.title)} 字符）：{draft.fields.title}")
    for i, bullet in enumerate(draft.fields.bullets):
        print(f"  [{i}] {bullet}")
    print(f"证据 {len(draft.claim_evidence)} 条；检查 {len(checks)} 项，其中 block {len(blocking)} 项")
    for check in checks:
        mark = "✗" if check.severity == "block" else ("!" if check.severity in ("warn", "info_missing") else "✓")
        print(f"  {mark} [{check.layer}/{check.rule_id}] {check.problem}")
    if blocking:
        print(f"修订后：bullets {len(revised.fields.bullets)} 条，版本 {revised.version}")

    return {
        "market": market,
        "brief": brief.model_dump(mode="json"),
        "draft": draft.model_dump(mode="json"),
        "checks": [c.model_dump(mode="json") for c in checks],
        "revised": revised.model_dump(mode="json"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--market", choices=["US", "JP", "both"], default="both")
    parser.add_argument("--tamper", action="store_true",
                        help="故意塞一句无证据的功效声明，验证 hard_check 能抓住")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    markets = ["US", "JP"] if args.market == "both" else [args.market]
    for market in markets:
        payload = run_market(market, tamper=args.tamper)
        suffix = "-tampered" if args.tamper else ""
        path = OUT_DIR / f"{market.lower()}{suffix}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写入 {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
