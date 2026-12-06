"""数据对象定义（对应 docs/01 第 4 节）。唯一出口：api/ 与 web 都用这里的模型。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .errors import UNSUPPORTED_TARGET, AIError


class Base(BaseModel):
    """所有对象共用：禁止未知字段，防止前后端悄悄漂移。"""

    model_config = ConfigDict(extra="forbid")


Verification = Literal["extracted", "seller_confirmed", "conflict", "missing"]
Severity = Literal["block", "warn", "info"]
CheckSeverity = Literal["block", "warn", "info_missing", "pass"]
CheckType = Literal[
    "max_length",
    "forbidden_term",
    "claim_requires_evidence",
    "unit_format",
    "image_bg_white",
    "image_no_text",
    "image_fill_ratio",
    "semantic",
]
Platform = Literal["amazon", "tiktok_shop"]
Market = Literal["US", "JP"]
Locale = Literal["en-US", "ja-JP"]
DataLabel = Literal["real", "anonymized", "simulated"]


# 01 第 3 节支持矩阵。唯一来源，前后端都从这里取。
SUPPORT_MATRIX: dict[tuple[str, str], str] = {
    ("amazon", "US"): "en-US",
    ("amazon", "JP"): "ja-JP",
    ("tiktok_shop", "US"): "en-US",
}
# 各组合支持的产物类型
KINDS_BY_TARGET: dict[tuple[str, str], tuple[str, ...]] = {
    ("amazon", "US"): ("content", "white_main", "scene", "infographic"),
    ("amazon", "JP"): ("content", "white_main", "scene", "infographic"),
    ("tiktok_shop", "US"): ("script", "scene"),
}


def resolve_locale(platform: str, market: str) -> str:
    """不在矩阵里直接报 UNSUPPORTED_TARGET，避免 B 到处写 if/else。"""
    try:
        return SUPPORT_MATRIX[(platform, market)]
    except KeyError:
        raise AIError(
            UNSUPPORTED_TARGET,
            f"暂不支持 {platform}/{market} 组合，只开放 Amazon US、Amazon JP、TikTok US",
            retryable=False,
        ) from None


def supports(platform: str, market: str, kind: str) -> bool:
    return kind in KINDS_BY_TARGET.get((platform, market), ())


class Target(Base):
    platform: Platform
    market: Market

    @model_validator(mode="after")
    def _check(self):
        if (self.platform, self.market) not in SUPPORT_MATRIX:
            raise ValueError(f"UNSUPPORTED_TARGET: {self.platform}/{self.market}")
        return self


# ---------- 数据对象 ----------
class Fact(Base):
    fact_id: str
    product_id: str
    field: str
    # 缺失字段用 None + verification="missing"，不要塞一个假的默认值
    value: bool | int | float | str | None = None
    unit: str | None = None
    source_id: str
    source_location: str
    verification: Verification
    product_version: int = Field(ge=1)

    @model_validator(mode="after")
    def _value_matches_verification(self):
        if self.verification == "missing":
            if self.value is not None:
                raise ValueError("verification=missing 时 value 必须为 null")
        elif self.value is None:
            raise ValueError("有值的字段不能把 value 留空；缺失请标 verification=missing")
        elif isinstance(self.value, str) and not self.value.strip():
            raise ValueError("value 不能是空白字符串")
        return self


class Rule(Base):
    rule_id: str
    platform: Platform
    marketplace: Market
    category: str
    locale: Locale
    source_url: str
    source_excerpt: str = Field(max_length=200)
    effective_at: str  # 不确定时填 "unknown"
    retrieved_at: date
    version: int = Field(ge=1)
    severity: Severity
    check_type: CheckType
    # 01 原稿没有这个字段，但 max_length / image_fill_ratio 不带参数就无法执行。
    # 已在群里提出，H6 冻结前补上；不补的话 hard_check 只能硬编码阈值。
    params: dict[str, float | int | str | bool | list[str]] | None = None


class InsightExcerpt(Base):
    text: str = Field(max_length=100)  # 红线：摘录不超过 100 字
    url: str
    author: str


class Insight(Base):
    insight_id: str
    topic: str
    summary: str
    excerpts: list[InsightExcerpt]
    retrieved_at: date
    region_applicability: dict[str, Literal["direct", "hypothesis", "not_applicable"]]
    confidence: Literal["high", "medium", "low"]
    validated_by: list[str] = Field(default_factory=list)
    data_label: DataLabel


class Scenario(Base):
    text: str
    basis: Literal["insight", "rule", "market_convention", "hypothesis"]
    ref: str | None = None
    status: Literal["validated", "hypothesis"]


class Term(Base):
    zh: str
    target: str
    source: str


class Brief(Base):
    brief_id: str
    product_id: str
    product_version: int = Field(ge=1)
    platform: Platform
    market: Market
    locale: Locale
    audience_hypothesis: str
    scenarios: list[Scenario]
    terminology: list[Term]
    units: Literal["metric", "imperial", "metric_with_imperial"]
    tone: str
    forbidden_claims: list[str]
    uncertainties: list[str]
    image_scene_prompt: str

    @model_validator(mode="after")
    def _locale_matches_target(self):
        if self.locale != SUPPORT_MATRIX.get((self.platform, self.market)):
            raise ValueError("locale 与 platform/market 不匹配")
        return self


class ContentFields(Base):
    title: str
    bullets: list[str]
    description: str
    keywords: list[str]
    script: str | None = None


class ClaimEvidence(Base):
    field: str  # 例如 "title"、"bullets[2]"
    span: str  # 被证据支撑的原文片段
    fact_ids: list[str]
    derivation: Literal["direct", "unit_convert", "translate", "summarize"]


class StrategyNote(Base):
    field: str
    note: str
    basis: Literal["insight", "rule", "market_convention", "hypothesis"]
    ref: str | None = None


class ContentDraft(Base):
    artifact_id: str
    product_id: str
    product_version: int = Field(ge=1)
    brief_id: str
    platform: Platform
    market: Market
    locale: Locale
    version: int = Field(ge=1)
    fields: ContentFields
    claim_evidence: list[ClaimEvidence]
    strategy_notes: list[StrategyNote] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    status: Literal["draft", "needs_review", "approved", "stale", "exported"]
    prompt_version: str
    model: str

    def all_text(self) -> str:
        f = self.fields
        return "\n".join([f.title, *f.bullets, f.description, *f.keywords, f.script or ""])


class CheckResult(Base):
    check_id: str
    target_type: Literal["artifact", "image", "brief"]
    target_id: str
    layer: Literal["hard", "semantic", "fidelity"]
    rule_id: str
    severity: CheckSeverity
    field: str | None = None
    quote: str | None = None
    problem: str
    missing_evidence: str | None = None
    suggestion: str | None = None


class FidelityThresholds(Base):
    ssim_min: float = 0.95
    delta_e_max: float = 3.0


class FidelityResult(Base):
    ssim: float
    delta_e: float
    vlm_findings: list[str] = Field(default_factory=list)
    passed: bool
    thresholds: FidelityThresholds = Field(default_factory=FidelityThresholds)

    @model_validator(mode="after")
    def _pass_consistency(self):
        """passed 必须与阈值一致，防止有人手写 passed=true 蒙混过关。"""
        ok = self.ssim >= self.thresholds.ssim_min and self.delta_e <= self.thresholds.delta_e_max
        if self.passed != ok:
            raise ValueError("passed 与阈值不一致：请由 check_fidelity 计算，不要手填")
        return self


class ImageCandidate(Base):
    image_id: str
    product_id: str
    product_version: int = Field(ge=1)
    kind: Literal["white_main", "scene", "infographic"]
    platform: Platform
    market: Market
    source_image_id: str
    mask_id: str | None = None
    provider: str
    model_version: str
    prompt: str
    negative_prompt: str | None = None
    seed: int | None = None
    cost_usd: float = Field(ge=0)
    latency_ms: int = Field(ge=0)
    storage_path: str
    fidelity: FidelityResult
    depends_on_facts: list[str] = Field(default_factory=list)
    status: Literal["candidate", "selected", "approved", "stale", "blocked"]

    @model_validator(mode="after")
    def _blocked_if_not_faithful(self):
        if not self.fidelity.passed and self.status != "blocked":
            raise ValueError("保真未通过的图，status 必须是 blocked")
        return self


class JobNode(Base):
    name: str
    target: str
    status: Literal["queued", "running", "done", "failed", "skipped"]
    attempts: int = Field(ge=0)
    error: str | None = None


class Job(Base):
    job_id: str
    kind: Literal["content", "image"]
    product_id: str
    product_version: int = Field(ge=1)
    targets: list[Target]
    status: Literal[
        "queued", "running", "needs_input", "needs_review", "approved", "exported", "failed", "cancelled"
    ]
    nodes: list[JobNode] = Field(default_factory=list)
    idempotency_key: str
    created_at: datetime
    heartbeat_at: datetime | None = None


# ---------- 入参 / 中间产物 ----------
class SourceFile(Base):
    filename: str
    content: bytes
    media_type: str | None = None

    @property
    def suffix(self) -> str:
        return "." + self.filename.rsplit(".", 1)[-1].lower() if "." in self.filename else ""


class Cutout(Base):
    png: bytes  # RGBA
    mask: bytes  # 单通道灰度 PNG
    width: int
    height: int


class ImageResult(Base):
    """除 image_id / storage_path / status 之外的元数据，这三个字段由 B 落库时填。"""

    png: bytes
    product_id: str
    product_version: int = Field(ge=1)
    kind: Literal["white_main", "scene", "infographic"]
    platform: Platform
    market: Market
    source_image_id: str
    mask_id: str | None = None
    provider: str
    model_version: str
    prompt: str
    negative_prompt: str | None = None
    seed: int | None = None
    cost_usd: float = Field(ge=0)
    latency_ms: int = Field(ge=0)
    fidelity: FidelityResult | None = None
    depends_on_facts: list[str] = Field(default_factory=list)


# ---------- 产品与 API 响应 ----------
class Product(Base):
    product_id: str
    name: str
    category: str
    product_version: int = Field(ge=1)
    unknown_fields: list[str] = Field(default_factory=list)
    prohibited_claims: list[str] = Field(default_factory=list)
    created_at: datetime


class ProductImage(Base):
    image_id: str
    role: Literal["product_reference", "mask"]
    storage_path: str
    width: int | None = None
    height: int | None = None


class ProductImages(Base):
    originals: list[ProductImage] = Field(default_factory=list)
    candidates: list[ImageCandidate] = Field(default_factory=list)


class ProductCreateResponse(Base):
    product_id: str
    product_version: int
    facts: list[Fact]


class ProductGetResponse(Base):
    product: Product
    facts: list[Fact]
    images: ProductImages
    latest_jobs: list[Job] = Field(default_factory=list)


class PatchFactsResponse(Base):
    product_version: int
    stale_artifacts: list[str] = Field(default_factory=list)
    stale_images: list[str] = Field(default_factory=list)


class JobCreateResponse(Base):
    job_id: str


class JobArtifactsResponse(Base):
    artifacts: list[ContentDraft] = Field(default_factory=list)
    checks: list[CheckResult] = Field(default_factory=list)
    briefs: list[Brief] = Field(default_factory=list)
    insights: list[Insight] = Field(default_factory=list)


class ImagesResponse(Base):
    originals: list[ProductImage] = Field(default_factory=list)
    candidates: list[ImageCandidate] = Field(default_factory=list)


class ErrorBody(Base):
    code: str
    message: str
    action: str


class ErrorResponse(Base):
    error: ErrorBody


# 供导出 JSON Schema 使用
MODELS = [
    Fact, Rule, Insight, Brief, ContentDraft, CheckResult, ImageCandidate, Job,
    Product, ProductImages, ProductImage, ProductCreateResponse, ProductGetResponse,
    PatchFactsResponse, JobCreateResponse, JobArtifactsResponse, ImagesResponse, ErrorResponse,
]
