"""种子数据读取：规则库与洞察卡（01 第 7 节的 load_rules / load_insights）。

只是把 JSON 读成模型并按平台×市场×类目过滤；不连数据库，也不做缓存。
"""

from __future__ import annotations

import json
from pathlib import Path

from .errors import AIError
from .models import Insight, Rule, resolve_locale

ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "data" / "rules" / "rules.json"
INSIGHTS_PATH = ROOT / "data" / "insights" / "insights.json"


def _read(path: Path) -> list[dict]:
    if not path.exists():
        raise AIError("DATA_MISSING", f"缺少 {path.relative_to(ROOT)}，先跑 scripts/build_contracts.py")
    return json.loads(path.read_text(encoding="utf-8"))


def load_rules(platform: str, market: str, category: str) -> list[Rule]:
    """按 平台×市场×类目 过滤。category 传 "*" 表示不限类目。"""
    resolve_locale(platform, market)
    rules = [Rule.model_validate(r) for r in _read(RULES_PATH)]
    return [r for r in rules
            if r.platform == platform and r.marketplace == market
            and (category == "*" or r.category == category)]


def load_insights(topic_tags: list[str]) -> list[Insight]:
    """按主题标签筛选；空列表返回全部。标签命中 topic 或 summary 都算。"""
    insights = [Insight.model_validate(i) for i in _read(INSIGHTS_PATH)]
    if not topic_tags:
        return insights
    tags = [t.strip() for t in topic_tags if t.strip()]
    return [i for i in insights if any(t in i.topic or t in i.summary for t in tags)]
