"""ai 包对外接口（01 第 7 节的签名）。

这里只有签名与占位实现；真实实现按 H14 / H24 分批替换，B 在替换前一律用 ai.fake。
所有函数都是纯函数：不访问数据库，不读写全局状态；图片以 bytes 传入传出。
"""

from __future__ import annotations

from .errors import AIError
from .models import (  # noqa: F401  供 `from ai import Fact` 使用
    SUPPORT_MATRIX,
    Brief,
    CheckResult,
    ContentDraft,
    Cutout,
    Fact,
    FidelityResult,
    ImageResult,
    Insight,
    Rule,
    SourceFile,
    resolve_locale,
)
from . import brief as _brief  # noqa: E402
from . import checks as _checks  # noqa: E402
from . import content as _content  # noqa: E402
from . import dataset as _dataset  # noqa: E402
from . import facts as _facts  # noqa: E402
from . import images as _images  # noqa: E402
from . import review as _review  # noqa: E402
from . import scene as _scene  # noqa: E402

_NOT_YET = "尚未实现，H6 阶段请使用 ai.fake；按 04 文档的 H14 / H24 分批判替换"


# ---------------- 文案 ----------------
def extract_facts(files: list[SourceFile]) -> list[Fact]:
    """已实现：CSV 抽取，见 ai/facts.py。"""
    return _facts.extract_facts(files)


def build_brief(facts: list[Fact], platform: str, market: str,
                insights: list[Insight], rules: list[Rule]) -> Brief:
    """已实现：规则＋洞察→简报，见 ai/brief.py。"""
    return _brief.build_brief(facts, platform, market, insights, rules)


def generate_content(brief: Brief, facts: list[Fact], rules: list[Rule]) -> ContentDraft:
    """已实现：Brief→提示词资产→模型（无 key 时用确定性模板），见 ai/content.py。"""
    return _content.generate_content(brief, facts, rules)


def hard_check(draft: ContentDraft, facts: list[Fact], rules: list[Rule]) -> list[CheckResult]:
    """已实现：禁用词、证据、数值、长度、单位，见 ai/checks.py。"""
    return _checks.hard_check(draft, facts, rules)


def semantic_review(draft: ContentDraft, facts: list[Fact], rules: list[Rule],
                    brief: Brief) -> list[CheckResult]:
    """已实现：规则层＋可选模型层，见 ai/review.py。"""
    return _review.semantic_review(draft, facts, rules, brief)


def revise(draft: ContentDraft, checks: list[CheckResult], facts: list[Fact]) -> ContentDraft:
    """已实现：删掉 block 指向的句子并重排证据，见 ai/checks.py。"""
    return _checks.revise(draft, checks, facts)


# ---------------- 图片 ----------------
def remove_bg(photo: bytes) -> Cutout:
    """已实现：本地 Pillow flood fill，见 ai/images.py（仅近似纯色背景）。"""
    return _images.remove_bg(photo)


def make_white_main(cutout: Cutout, rules: list[Rule]) -> ImageResult:
    """已实现：纯白底、居中、占比按 image_fill_ratio，见 ai/images.py。"""
    return _images.make_white_main(cutout, rules)


def generate_scene(cutout: Cutout, brief: Brief, providers: list[str],
                   n: int, seed: int | None = None) -> list[ImageResult]:
    """已实现（离线降级）：Pillow 合成桌面场景，见 ai/scene.py。"""
    return _scene.generate_scene(cutout, brief, providers, n, seed)


def check_fidelity(result_png: bytes, cutout: Cutout) -> FidelityResult:
    """已实现：轮廓定位 + SSIM + ΔE76，见 ai/scene.py。"""
    return _scene.check_fidelity(result_png, cutout)


def render_infographic(base_png: bytes, facts: list[Fact], locale: str,
                       template: str = "dimension") -> ImageResult:
    raise NotImplementedError(_NOT_YET)


# ---------------- 数据 ----------------
def load_rules(platform: str, market: str, category: str) -> list[Rule]:
    """已实现：读 data/rules 并按平台×市场×类目过滤。"""
    return _dataset.load_rules(platform, market, category)


def load_insights(topic_tags: list[str]) -> list[Insight]:
    """已实现：读 data/insights 并按主题标签过滤。"""
    return _dataset.load_insights(topic_tags)


__all__ = [
    "AIError",
    "extract_facts", "build_brief", "generate_content", "hard_check", "semantic_review", "revise",
    "remove_bg", "make_white_main", "generate_scene", "check_fidelity", "render_infographic",
    "load_rules", "load_insights",
]
