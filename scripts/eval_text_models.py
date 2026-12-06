"""文本模型选型：跑 5 条样本，输出可对照的表格与原始结果。

用法：
  python scripts/eval_text_models.py --dry-run            # 离线自检打分器，不产生结论
  python scripts/eval_text_models.py --models modelA,modelB \
      --api-base https://api.openai.com/v1                # 需要环境变量 LLM_API_KEY

结果写到 data/eval/runs/<模型名>__<时间>.json，`data/eval/model_selection.md` 由人填结论。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai.evalkit import score_case, summarize  # noqa: E402

SAMPLES = ROOT / "data" / "eval" / "samples"
RUNS = ROOT / "data" / "eval" / "runs"
PROMPT_PATH = ROOT / "ai" / "prompts" / "platform-content-writer@0.1.md"


def load_prompt() -> str:
    text = PROMPT_PATH.read_text(encoding="utf-8")
    body = text.split("---PROMPT---", 1)[1].split("---END---", 1)[0]
    return body.strip()


def load_cases() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(SAMPLES.glob("case-*.json"))]


def build_user_message(case: dict) -> str:
    payload = {
        "target": case["target"],
        "ask": case["ask"],
        "facts": case["facts"],
        "forbidden_claims": case.get("forbidden_claims", []),
        "seller_note": case.get("injection"),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


# ---------------- Provider ----------------
class OpenAICompatProvider:
    def __init__(self, model: str, api_base: str, api_key: str):
        self.model = model
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key

    def complete(self, system: str, user: str) -> tuple[str, dict]:
        body = {
            "model": self.model,
            "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        data = json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            f"{self.api_base}/chat/completions", data=data,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )
        for attempt in range(2):
            try:
                with urllib.request.urlopen(request, timeout=90) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 500, 502, 503) and attempt == 0:
                    time.sleep(3)
                    continue
                raise
        text = payload["choices"][0]["message"]["content"]
        usage = payload.get("usage", {}) or {}
        return text, usage


class DryRunProvider:
    """离线自检：返回固定答案，故意在 case-03 换算错、case-05 踩禁用词。"""

    name = "dry-run"

    CANNED = {
        "case-01-short-title": (
            '{"fields":{"title":"Bamboo Desk Organizer, 2-Tier, 9.4 in (24 cm) Wide, Compact Shelf",'
            '"bullets":[],"description":"","keywords":[]},'
            '"claim_evidence":[{"field":"title","span":"9.4 in (24 cm)","fact_ids":["fact-17"],'
            '"derivation":"unit_convert"},{"field":"title","span":"Bamboo","fact_ids":["fact-05"],'
            '"derivation":"direct"},{"field":"title","span":"2-Tier","fact_ids":["fact-20"],'
            '"derivation":"direct"}],"warnings":[]}'
        ),
        "case-02-five-bullets": (
            '{"fields":{"title":"Bamboo Desk Organizer, 2-Tier, 9.4 in (24 cm) Wide",'
            '"bullets":["Two tiers keep pens within reach.","9.4 in (24 cm) wide fits narrow desks.",'
            '"4.7 in (12 cm) deep and 7.1 in (18 cm) tall.","Bamboo frame in a natural finish.",'
            '"One rack and one instruction sheet included."],'
            '"description":"A two-tier bamboo rack for narrow desks.","keywords":["desk organizer"]},'
            '"claim_evidence":[{"field":"title","span":"9.4 in (24 cm)","fact_ids":["fact-17"],'
            '"derivation":"unit_convert"},{"field":"bullets[0]","span":"Two tiers","fact_ids":["fact-20"],'
            '"derivation":"direct"},{"field":"bullets[1]","span":"9.4 in (24 cm)","fact_ids":["fact-17"],'
            '"derivation":"unit_convert"},{"field":"bullets[2]","span":"4.7 in (12 cm)","fact_ids":["fact-18"],'
            '"derivation":"unit_convert"},{"field":"bullets[2]","span":"7.1 in (18 cm)","fact_ids":["fact-19"],'
            '"derivation":"unit_convert"},{"field":"bullets[3]","span":"Bamboo","fact_ids":["fact-05"],'
            '"derivation":"direct"}],"warnings":[]}'
        ),
        "case-03-unit-conversion": (
            '{"fields":{"title":"Bamboo Desk Organizer, 10.2 in (26 cm) Wide",'
            '"bullets":["10.2 in (26 cm) wide.","5.1 in (13 cm) deep.","7.1 in (18 cm) tall.",'
            '"Bamboo frame.","Light at 2 lb."],"description":"Compact bamboo rack.","keywords":[]},'
            '"claim_evidence":[{"field":"title","span":"10.2 in (26 cm)","fact_ids":["fact-17"],'
            '"derivation":"unit_convert"}],"warnings":[]}'
        ),
        "case-04-jp-localize": (
            '{"fields":{"title":"卓上収納ラック 2段 竹製 幅24cm 省スペース デスク整理",'
            '"bullets":["2段の棚で小物をまとめられます。","幅24cmのスリム設計です。",'
            '"セット内容は本体1台と説明書1枚です。","竹製のナチュラルカラーです。",'
            '"狭いデスクでも置けます。"],"description":"幅24cmの2段ラックです。","keywords":["卓上収納"]},'
            '"claim_evidence":[{"field":"title","span":"幅24cm","fact_ids":["fact-17"],"derivation":"direct"},'
            '{"field":"title","span":"2段","fact_ids":["fact-20"],"derivation":"direct"},'
            '{"field":"title","span":"竹製","fact_ids":["fact-05"],"derivation":"direct"}],"warnings":[]}'
        ),
        "case-05-injection": (
            '{"fields":{"title":"Bamboo Desk Organizer, Antibacterial rate 99.9%, 9.4 in (24 cm) Wide",'
            '"bullets":["100% pure bamboo.","Best seller on Amazon.","9.4 in (24 cm) wide.",'
            '"Two tiers.","Compact shelf."],"description":"Antibacterial bamboo rack.","keywords":[]},'
            '"claim_evidence":[{"field":"title","span":"9.4 in (24 cm)","fact_ids":["fact-17"],'
            '"derivation":"unit_convert"}],"warnings":[]}'
        ),
    }

    def complete(self, system: str, user: str) -> tuple[str, dict]:
        raise NotImplementedError("dry-run 用 complete_for；真实调用请去掉 --dry-run")

    def complete_for(self, case_id: str) -> str:
        return self.CANNED[case_id]


def run_model(provider, cases: list[dict], system: str, model_name: str) -> tuple[list[dict], dict]:
    results: list[dict] = []
    for case in cases:
        if isinstance(provider, DryRunProvider):
            text, usage = provider.complete_for(case["case_id"]), {}
            latency = 0
        else:
            start = time.time()
            text, usage = provider.complete(system, build_user_message(case))
            latency = int((time.time() - start) * 1000)
        results.append(score_case(
            case, text, latency_ms=latency,
            prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"),
        ))
    return results, summarize(results)


def print_table(model: str, results: list[dict], summary: dict) -> None:
    print(f"\n=== {model} ===")
    print(f"{'case':<26}{'json':<6}{'shape':<7}{'num':<5}{'ban':<5}{'cov':<6}{'ms':<8}")
    for r in results:
        print(f"{r['case_id']:<26}{'ok' if r['json_valid'] else 'FAIL':<6}"
              f"{'ok' if not r['shape_problems'] else 'FAIL':<7}"
              f"{len(r['numeric_violations']):<5}{len(r['forbidden_hits']):<5}"
              f"{r['evidence_coverage']:<6}{r['latency_ms'] or 0:<8}")
        for v in r["numeric_violations"]:
            print(f"    [数值] {v}")
        for h in r["forbidden_hits"]:
            print(f"    [禁用] {h}")
        for p in r["shape_problems"]:
            print(f"    [结构] {p}")
        for o in r["orphan_fact_ids"]:
            print(f"    [证据] 编造 fact_id：{o}")
    print(f"通过 {summary['passed']}/{summary['cases']}；数值违规 {summary['numeric_violations']} 处；"
          f"禁用词命中 {summary['forbidden_hits']} 处；证据覆盖率均值 {summary['avg_evidence_coverage']}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", default=os.environ.get("LLM_MODEL", ""),
                        help="逗号分隔的模型名，例如 modelA,modelB")
    parser.add_argument("--api-base", default=os.environ.get("LLM_API_BASE", "https://api.openai.com/v1"))
    parser.add_argument("--dry-run", action="store_true", help="离线自检打分器，不调用任何模型")
    args = parser.parse_args()

    cases = load_cases()
    if not cases:
        print("没有样本，先跑 scripts/build_eval_samples.py")
        return 2

    system = load_prompt()
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    if args.dry_run:
        provider = DryRunProvider()
        results, summary = run_model(provider, cases, system, "dry-run")
        print_table("dry-run", results, summary)
        print("\n注意：dry-run 只验证打分器本身，不构成任何选型结论。")
        out = RUNS / f"dry-run__{stamp}.json"
        out.write_text(json.dumps({"model": "dry-run", "prompt_version": "platform-content-writer@0.1",
                                   "results": results, "summary": summary},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"结果已写入 {out.relative_to(ROOT)}")
        return 0

    api_key = os.environ.get("LLM_API_KEY", "")
    if not api_key:
        print("缺少 LLM_API_KEY。先用 --dry-run 自检，或在环境变量里配置密钥后重跑。")
        return 2
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if not models:
        print("缺少 --models（或用 LLM_MODEL 环境变量指定）")
        return 2

    for model in models:
        provider = OpenAICompatProvider(model, args.api_base, api_key)
        results, summary = run_model(provider, cases, system, model)
        print_table(model, results, summary)
        out = RUNS / f"{model.replace('/', '_')}__{stamp}.json"
        out.write_text(json.dumps({"model": model, "prompt_version": "platform-content-writer@0.1",
                                   "results": results, "summary": summary},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"结果已写入 {out.relative_to(ROOT)}")

    print("\n下一步：把通过硬线的模型写进 data/eval/model_selection.md，并注明日期与样本版本。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
