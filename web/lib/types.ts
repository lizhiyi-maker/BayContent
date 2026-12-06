/**
 * 类型严格对应 01-协作约定与接口契约.md 第 4、5、6 节。openapi 就绪后改为生成。
 * 不自创字段：01 没有定义、但界面又必须有的，集中放在文件末尾的「GAP」段，
 * 并已登记到 03 第 7 节，等 B / C 确认后并入或删除。
 */

/* ------------------------------------------------------------------ */
/* 支持矩阵相关（01 第 3 节）                                             */
/* ------------------------------------------------------------------ */
export type Platform = "amazon" | "tiktok_shop";
export type Market = "US" | "JP";
export type Locale = "en-US" | "ja-JP";

export interface Target {
  platform: Platform;
  market: Market;
}

/* ------------------------------------------------------------------ */
/* Fact（产品事实）                                                      */
/* ------------------------------------------------------------------ */
export type FactVerification =
  | "extracted" // 抽取得到，尚未确认
  | "seller_confirmed"
  | "conflict" // 来源之间冲突
  | "missing";

export interface Fact {
  fact_id: string;
  product_id: string;
  field: string;
  /** 01 示例里是数字；material 等文本事实是字符串；missing 时为 null */
  value: string | number | boolean | null;
  unit: string | null;
  source_id: string;
  source_location: string;
  verification: FactVerification;
  product_version: number;
}

/* ------------------------------------------------------------------ */
/* Rule（规则）                                                         */
/* ------------------------------------------------------------------ */
export type CheckType =
  | "max_length"
  | "forbidden_term"
  | "claim_requires_evidence"
  | "unit_format"
  | "image_bg_white"
  | "image_no_text"
  | "image_fill_ratio"
  | "semantic";

export type RuleSeverity = "block" | "warn" | "info";

export interface Rule {
  rule_id: string;
  platform: Platform;
  marketplace: Market;
  category: string;
  locale: Locale;
  source_url: string;
  source_excerpt: string;
  effective_at: string;
  retrieved_at: string;
  version: number;
  severity: RuleSeverity;
  check_type: CheckType;
}

/* ------------------------------------------------------------------ */
/* Insight（知乎洞察卡）                                                  */
/* ------------------------------------------------------------------ */
export type DataLabel = "real" | "anonymized" | "simulated";
export type RegionApplicability = "direct" | "hypothesis";
export type Confidence = "low" | "medium" | "high";

export interface Insight {
  insight_id: string;
  topic: string;
  summary: string;
  excerpts: { text: string; url: string; author: string }[];
  retrieved_at: string;
  /** 键为地域代码（CN / JP / US …） */
  region_applicability: Record<string, RegionApplicability>;
  confidence: Confidence;
  validated_by: string[];
  data_label: DataLabel;
}

/* ------------------------------------------------------------------ */
/* Brief（本地化简报）                                                    */
/* ------------------------------------------------------------------ */
export interface Brief {
  brief_id: string;
  product_id: string;
  product_version: number;
  platform: Platform;
  market: Market;
  locale: Locale;
  audience_hypothesis: string;
  scenarios: { text: string; basis: string; ref: string | null; status: string }[];
  terminology: { zh: string; target: string; source: string }[];
  units: string;
  tone: string;
  forbidden_claims: string[];
  uncertainties: string[];
  image_scene_prompt: string;
}

/* ------------------------------------------------------------------ */
/* ContentDraft（文案产物）                                               */
/* ------------------------------------------------------------------ */
export type ArtifactStatus =
  | "draft"
  | "needs_review"
  | "approved"
  | "stale"
  | "exported";

export type Derivation = "direct" | "unit_convert" | "translate" | "summarize";

export interface ContentFields {
  title: string;
  bullets: string[];
  description: string;
  keywords: string[];
  /** 仅 TikTok Shop 的短视频脚本使用，其余为 null */
  script: string | null;
}

export interface ClaimEvidence {
  field: string;
  span: string;
  fact_ids: string[];
  derivation: Derivation;
}

export interface StrategyNote {
  field: string;
  note: string;
  /** 已知取值 market_convention / insight；其余字符串原样显示 */
  basis: "market_convention" | "insight" | (string & {});
  ref: string | null;
}

export interface ContentDraft {
  artifact_id: string;
  product_id: string;
  product_version: number;
  brief_id: string;
  platform: Platform;
  market: Market;
  locale: Locale;
  version: number;
  fields: ContentFields;
  claim_evidence: ClaimEvidence[];
  strategy_notes: StrategyNote[];
  warnings: string[];
  status: ArtifactStatus;
  prompt_version: string;
  model: string;
}

/* ------------------------------------------------------------------ */
/* CheckResult（检查结果）                                               */
/* ------------------------------------------------------------------ */
export type CheckLayer = "hard" | "semantic" | "fidelity";
export type CheckSeverity = "block" | "warn" | "info_missing" | "pass";

export interface CheckResult {
  check_id: string;
  target_type: "artifact" | "image";
  target_id: string;
  layer: CheckLayer;
  rule_id: string;
  severity: CheckSeverity;
  /** 字段路径，如 `title`、`bullets[2]` */
  field: string;
  quote: string;
  problem: string;
  missing_evidence: string;
  suggestion: string;
}

/* ------------------------------------------------------------------ */
/* ImageCandidate（候选图）                                              */
/* ------------------------------------------------------------------ */
export type ImageKind = "white_main" | "scene" | "infographic";
export type ImageStatus =
  | "candidate"
  | "selected"
  | "approved"
  | "stale"
  | "blocked";

export interface Fidelity {
  ssim: number;
  delta_e: number;
  vlm_findings: string[];
  passed: boolean;
  thresholds: { ssim_min: number; delta_e_max: number };
}

export interface ImageCandidate {
  image_id: string;
  product_id: string;
  product_version: number;
  kind: ImageKind;
  platform: Platform;
  market: Market;
  source_image_id: string;
  mask_id: string;
  provider: string;
  model_version: string;
  prompt: string;
  negative_prompt: string;
  seed: number;
  cost_usd: number;
  latency_ms: number;
  storage_path: string;
  fidelity: Fidelity;
  /** 信息图必须列出图上所有数字对应的 fact_id */
  depends_on_facts: string[];
  status: ImageStatus;
}

/* ------------------------------------------------------------------ */
/* Job（任务）                                                          */
/* ------------------------------------------------------------------ */
export type JobKind = "content" | "image";

/** 01 §5：queued → running → needs_input / needs_review → approved → exported；任意状态 → failed / cancelled */
export type JobStatus =
  | "queued"
  | "running"
  | "needs_input"
  | "needs_review"
  | "approved"
  | "exported"
  | "failed"
  | "cancelled";

/** 节点状态：01 示例只出现 done / running；其余取值见 GAP-15 */
export type NodeStatus =
  | "pending"
  | "running"
  | "done"
  | "failed"
  | "needs_input";

export interface JobNode {
  name: string;
  /** 形如 `amazon/US`（见 matrix.ts 的 nodeTarget 互转） */
  target: string;
  status: NodeStatus;
  attempts: number;
  error: { code: string; message: string; action?: string } | null;
}

export interface Job {
  job_id: string;
  kind: JobKind;
  product_id: string;
  product_version: number;
  targets: Target[];
  status: JobStatus;
  nodes: JobNode[];
  idempotency_key: string;
  created_at: string;
  heartbeat_at: string;
}

/* ------------------------------------------------------------------ */
/* API 请求 / 响应（01 第 6 节）                                          */
/* ------------------------------------------------------------------ */
export interface ApiErrorBody {
  error: { code: string; message: string; action?: string };
}

/** 01 第 8 节的错误码；未知 code 也要能显示，所以保留 string */
export type ErrorCode =
  | "NEEDS_INPUT_MISSING_FACT"
  | "NEEDS_INPUT_FACT_CONFLICT"
  | "UNSUPPORTED_TARGET"
  | "MODEL_TIMEOUT"
  | "PROVIDER_POLICY_REJECTED"
  | "FIDELITY_BLOCKED"
  | "STALE_VERSION"
  | "BLOCKING_ISSUES_UNRESOLVED"
  | (string & {});

export interface CreateProductResponse {
  product_id: string;
  product_version: number;
  facts: Fact[];
}

export interface PatchFactsRequest {
  facts: { fact_id: string; value: Fact["value"]; verification: FactVerification }[];
}

export interface PatchFactsResponse {
  product_version: number;
  stale_artifacts: string[];
  stale_images: string[];
}

export interface CreateJobRequest {
  product_id: string;
  product_version: number;
  kind: "content";
  targets: Target[];
  idempotency_key: string;
}

export interface CreateImageJobRequest {
  product_version: number;
  kinds: ImageKind[];
  markets: Market[];
  providers: string[];
  n: number;
  idempotency_key: string;
}

export interface ArtifactsResponse {
  artifacts: ContentDraft[];
  checks: CheckResult[];
  briefs: Brief[];
  insights: Insight[];
}

export type ExportFormat = "json" | "csv" | "md";

/* ------------------------------------------------------------------ */
/* GAP —— 01 未定义，界面必须有。已登记 03 第 7 节，待 B / C 确认。            */
/* ------------------------------------------------------------------ */

/** GAP-10：`GET /products/{id}` 的 `product` 对象 01 没有定义 */
export interface Product {
  product_id: string;
  name: string;
  category: string;
  product_version: number;
}

/** GAP-11：原图 / 候选图的签名 URL。01 的 ImageCandidate 只有 storage_path，而前端不能拼存储路径 */
export interface OriginalImage {
  source_image_id: string;
  url: string;
}
export type ImageCandidateView = ImageCandidate & { url: string };

export interface GetProductResponse {
  product: Product;
  facts: Fact[];
  /** GAP-10：01 写的是 `images`，没说明是原图还是候选图；这里按原图处理 */
  images: OriginalImage[];
  latest_jobs: Job[];
}

export interface GetImagesResponse {
  originals: OriginalImage[];
  candidates: ImageCandidateView[];
}
