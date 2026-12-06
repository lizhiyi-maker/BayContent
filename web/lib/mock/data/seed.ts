/**
 * mock 种子数据与文案模板 —— 按 01 第 4 节手写的最小示例。
 *
 * 【全部为示例数据】：洞察卡的摘录、作者、链接都是占位，不是真实检索结果；
 * 所以每条摘要都带「【示例】」前缀。C 交付 contracts/examples 后整份替换，以 C 的为准
 * （scripts/sync-mock.mjs 会把它们复制到 lib/mock/data/examples/）。
 */
import { SUPPORT_MATRIX, findEntry, nodeTarget } from "../../matrix";
import type {
  Brief,
  CheckResult,
  ClaimEvidence,
  ContentDraft,
  ContentFields,
  Fact,
  ImageCandidateView,
  Insight,
  Job,
  JobNode,
  OriginalImage,
  Product,
  StrategyNote,
  Target,
} from "../../types";

import { DEMO_PRODUCT_ID } from "../../demo";
export { DEMO_PRODUCT_ID };

/** 内存状态机的完整状态；全部是纯 JSON，可以整体存进 sessionStorage */
export interface MockState {
  product: Product;
  facts: Fact[];
  originals: OriginalImage[];
  artifacts: ContentDraft[];
  checks: CheckResult[];
  briefs: Brief[];
  insights: Insight[];
  images: ImageCandidateView[];
  jobs: MockJob[];
  /** 自增序号，用来生成 job / check 的 id */
  seq: number;
  /**
   * 该产物的文案是否还会带出「抗菌 99.9%」。
   * 用户在修订中删掉这句后置为 false，之后因过期而重新生成时不再带回，
   * 否则「改宽度 → 重新生成 → 重新审批」会被一个用户已处理过的阻断问题卡住。
   */
  claimAllowed: Record<string, boolean>;
}

export interface MockJob {
  job: Job;
  /** 被 getJob 轮询的次数；每一次推进一个节点 */
  tick: number;
  /** 已完成时产出的 artifact id（content 任务） */
  artifactIds: string[];
  /** 已经把产出落到 state 里 */
  materialized: boolean;
}

/* ------------------------------------------------------------------ */
/* 占位图（SVG data URI）：无外部依赖，离线可用                            */
/* ------------------------------------------------------------------ */
export function placeholderImage(opts: {
  bg: string;
  tiers?: number;
  caption: string;
  badge?: string;
}): string {
  const { bg, tiers = 2, caption, badge } = opts;
  const levels = Array.from({ length: tiers }, (_, i) => {
    const y = 260 + i * (260 / tiers) + 20;
    return (
      `<rect x="230" y="${y}" width="340" height="14" rx="3" fill="#C9A66B"/>` +
      `<rect x="240" y="${y - 60}" width="12" height="74" fill="#B58B4A"/>` +
      `<rect x="548" y="${y - 60}" width="12" height="74" fill="#B58B4A"/>`
    );
  }).join("");
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800" width="800" height="800">` +
    `<rect width="800" height="800" fill="${bg}"/>` +
    `<ellipse cx="400" cy="610" rx="210" ry="22" fill="#000" opacity="0.08"/>` +
    levels +
    `<text x="400" y="716" text-anchor="middle" font-family="sans-serif" font-size="26" fill="#6B7280">${caption}</text>` +
    (badge
      ? `<text x="400" y="758" text-anchor="middle" font-family="sans-serif" font-size="20" fill="#B42318">${badge}</text>`
      : "") +
    `</svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

/* ------------------------------------------------------------------ */
/* 事实                                                                */
/* ------------------------------------------------------------------ */
const SHEET = "supplier-sheet-v1";
const MANUAL = "manual-pdf-v1";

function fact(
  id: string,
  field: string,
  value: Fact["value"],
  unit: string | null,
  source_id: string,
  source_location: string,
  verification: Fact["verification"],
): Fact {
  return {
    fact_id: id,
    product_id: DEMO_PRODUCT_ID,
    field,
    value,
    unit,
    source_id,
    source_location,
    verification,
    product_version: 1,
  };
}

export function seedFacts(): Fact[] {
  return [
    fact("fact-05", "material", "bamboo", null, SHEET, "row:2,column:material", "seller_confirmed"),
    fact("fact-11", "tiers", 2, "tier", SHEET, "row:2,column:tiers", "seller_confirmed"),
    fact("fact-17", "width_cm", 24, "cm", SHEET, "row:2,column:width_cm", "seller_confirmed"),
    fact("fact-18", "depth_cm", 14, "cm", SHEET, "row:2,column:depth_cm", "seller_confirmed"),
    fact("fact-19", "height_cm", 30, "cm", SHEET, "row:2,column:height_cm", "seller_confirmed"),
    fact("fact-21", "weight_g", 680, "g", SHEET, "row:2,column:weight_g", "extracted"),
    fact("fact-23", "finish", "matte lacquer", null, MANUAL, "page:2", "seller_confirmed"),
    fact("fact-30", "surface_wipeable", true, null, MANUAL, "page:3", "seller_confirmed"),
    fact("fact-33", "assembly", "tool-free", null, MANUAL, "page:1", "seller_confirmed"),
    // 资料里没有任何检测报告：这正是「抗菌 99.9%」会被阻断的原因
    fact("fact-40", "certification", null, null, "", "", "missing"),
  ];
}

/* ------------------------------------------------------------------ */
/* 洞察卡（示例）                                                        */
/* ------------------------------------------------------------------ */
export function seedInsights(): Insight[] {
  return [
    {
      insight_id: "ins-03",
      topic: "小户型桌面整理",
      summary: "【示例】桌面窄的用户最在意竖向利用空间和不挡显示器",
      excerpts: [
        {
          text: "【示例摘录】桌子就这么大，只能往上叠，最怕东西挡住屏幕。",
          url: "https://www.zhihu.com/",
          author: "示例作者 A",
        },
      ],
      retrieved_at: "2026-12-01",
      region_applicability: { CN: "direct", JP: "hypothesis", US: "hypothesis" },
      confidence: "medium",
      validated_by: [],
      data_label: "real",
    },
    {
      insight_id: "ins-07",
      topic: "竹制办公收纳的质感",
      summary: "【示例】用户倾向把竹木收纳当作桌面的「摆设」，质感比容量更先被讨论",
      excerpts: [
        {
          text: "【示例摘录】颜值过关才会天天摆在桌上，容量够用就行。",
          url: "https://www.zhihu.com/",
          author: "示例作者 B",
        },
      ],
      retrieved_at: "2026-12-01",
      region_applicability: { CN: "direct", JP: "hypothesis", US: "hypothesis" },
      confidence: "low",
      validated_by: [],
      data_label: "anonymized",
    },
    {
      // simulated 的洞察卡不当作用户洞察展示：前端要在洞察列表里过滤掉它
      insight_id: "ins-99",
      topic: "（模拟）海外买家访谈",
      summary: "【示例】模拟数据，不得作为用户洞察展示",
      excerpts: [],
      retrieved_at: "2026-12-01",
      region_applicability: { US: "hypothesis" },
      confidence: "low",
      validated_by: [],
      data_label: "simulated",
    },
  ];
}

/* ------------------------------------------------------------------ */
/* 文案模板                                                             */
/* ------------------------------------------------------------------ */
const num = (facts: Fact[], field: string, fallback: number): number => {
  const v = facts.find((f) => f.field === field)?.value;
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) && v !== null && v !== "" ? n : fallback;
};
/** cm → in，保留 1 位小数（「代码换算」，24 cm → 9.4 in） */
export const toInch = (cm: number) => (cm / 2.54).toFixed(1);

export const ARTIFACT_IDS: Record<string, string> = {
  "amazon-US": "art-101",
  "amazon-JP": "art-102",
  "tiktok_shop-US": "art-103",
};
const BRIEF_IDS: Record<string, string> = {
  "amazon-US": "brief-101",
  "amazon-JP": "brief-102",
  "tiktok_shop-US": "brief-103",
};
const keyOf = (t: Target) => `${t.platform}-${t.market}`;

function ev(
  field: string,
  span: string,
  fact_ids: string[],
  derivation: ClaimEvidence["derivation"],
): ClaimEvidence {
  return { field, span, fact_ids, derivation };
}

interface Built {
  fields: ContentFields;
  claim_evidence: ClaimEvidence[];
  strategy_notes: StrategyNote[];
}

function buildUS(facts: Fact[], claim: boolean): Built {
  const w = num(facts, "width_cm", 24);
  const d = num(facts, "depth_cm", 14);
  const h = num(facts, "height_cm", 30);
  const wi = `${toInch(w)} in (${w} cm)`;
  const bullets = [
    "Natural bamboo construction with a smooth matte lacquer finish that suits any desk",
    "Two tiers keep notebooks, pens and chargers within reach and your desktop clear",
    claim
      ? "Antibacterial rate 99.9%, keeps your workspace hygienic"
      : "Easy to wipe clean with a damp cloth",
    `Compact footprint: ${toInch(w)} in W x ${toInch(d)} in D x ${toInch(h)} in H (${w} x ${d} x ${h} cm)`,
    "Tool-free assembly in minutes",
  ];
  return {
    fields: {
      title: `Bamboo Desk Organizer, 2-Tier, ${wi} Wide, Compact Shelf for Small Desks`,
      bullets,
      description:
        "A two-tier bamboo desk organizer built for small desks. The natural bamboo frame and matte lacquer finish keep pens, notebooks and chargers off the work surface, and the compact footprint leaves room for your keyboard.",
      keywords: ["desk organizer", "bamboo shelf", "small desk storage", "2 tier desk shelf"],
      script: null,
    },
    claim_evidence: [
      ev("title", "Bamboo", ["fact-05"], "direct"),
      ev("title", "2-Tier", ["fact-11"], "direct"),
      ev("title", wi, ["fact-17"], "unit_convert"),
      ev("bullets[0]", "bamboo", ["fact-05"], "direct"),
      ev("bullets[0]", "matte lacquer", ["fact-23"], "direct"),
      ev("bullets[1]", "Two tiers", ["fact-11"], "direct"),
      ...(claim ? [] : [ev("bullets[2]", "wipe clean", ["fact-30"], "summarize")]),
      ev("bullets[3]", `${toInch(w)} in W`, ["fact-17"], "unit_convert"),
      ev("bullets[3]", `${toInch(d)} in D`, ["fact-18"], "unit_convert"),
      ev("bullets[3]", `${toInch(h)} in H`, ["fact-19"], "unit_convert"),
      ev("bullets[4]", "Tool-free assembly", ["fact-33"], "direct"),
    ],
    strategy_notes: [
      { field: "title", note: "英寸在前、厘米在括号内", basis: "market_convention", ref: null },
      { field: "bullets[3]", note: "尺寸同时给出英寸与厘米，方便美国买家对照桌面", basis: "market_convention", ref: null },
      { field: "description", note: "场景侧重小户型桌面，来自知乎洞察，在美国市场仍是假设", basis: "insight", ref: "ins-03" },
    ],
  };
}

function buildJP(facts: Fact[]): Built {
  const w = num(facts, "width_cm", 24);
  const d = num(facts, "depth_cm", 14);
  const h = num(facts, "height_cm", 30);
  return {
    fields: {
      title: `竹製デスクオーガナイザー 2段 幅${w}cm コンパクト 卓上収納ラック 省スペース`,
      bullets: [
        "天然竹を使用。なめらかなマット塗装でどんなデスクにも合います",
        "2段構造で、ノートや文房具、充電器をすっきり整理",
        "表面は濡れた布でさっと拭けるのでお手入れ簡単",
        `コンパクトサイズ：幅${w}cm × 奥行${d}cm × 高さ${h}cm`,
        "工具不要で簡単に組み立てられます",
      ],
      description:
        "小さなデスクのために作られた2段の竹製オーガナイザー。天然竹とマット塗装で、文房具や充電器をデスクの上からすっきり片付けます。",
      keywords: ["デスクオーガナイザー", "竹製", "卓上収納", "省スペース"],
      script: null,
    },
    claim_evidence: [
      ev("title", "竹製", ["fact-05"], "translate"),
      ev("title", "2段", ["fact-11"], "translate"),
      ev("title", `幅${w}cm`, ["fact-17"], "direct"),
      ev("bullets[0]", "天然竹", ["fact-05"], "translate"),
      ev("bullets[1]", "2段構造", ["fact-11"], "translate"),
      ev("bullets[2]", "さっと拭ける", ["fact-30"], "translate"),
      ev("bullets[3]", `幅${w}cm`, ["fact-17"], "direct"),
      ev("bullets[3]", `奥行${d}cm`, ["fact-18"], "direct"),
      ev("bullets[3]", `高さ${h}cm`, ["fact-19"], "direct"),
      ev("bullets[4]", "工具不要", ["fact-33"], "translate"),
    ],
    strategy_notes: [
      { field: "title", note: "日本站使用公制（cm），不换算为英寸", basis: "market_convention", ref: null },
      { field: "title", note: "「省スペース」来自小户型诉求，在日本市场仍是假设，需要评论或搜索数据验证", basis: "insight", ref: "ins-03" },
    ],
  };
}

function buildTikTok(facts: Fact[]): Built {
  const w = num(facts, "width_cm", 24);
  return {
    fields: {
      title: "",
      bullets: [],
      description: "",
      keywords: [],
      script:
        `[0-3s] 桌面乱成一团？镜头扫过堆满杂物的桌面。\n` +
        `[3-12s] 换上这个 2 层竹制收纳架，宽 ${toInch(w)} in（${w} cm），笔、本子、充电器一次归位。\n` +
        `[12-20s] 免工具安装，几分钟搭好，桌面立刻清爽。\n` +
        `[20-25s] 画面定格在整理好的桌面，字幕：Tidy desk, tool-free.`,
    },
    claim_evidence: [
      ev("script", "2 层竹制收纳架", ["fact-05", "fact-11"], "summarize"),
      ev("script", `${toInch(w)} in（${w} cm）`, ["fact-17"], "unit_convert"),
      ev("script", "免工具安装", ["fact-33"], "translate"),
    ],
    strategy_notes: [
      { field: "script", note: "TikTok 为 P1：时间不够时先砍脚本视图", basis: "market_convention", ref: null },
    ],
  };
}

export function buildDraft(
  target: Target,
  facts: Fact[],
  opts: { version: number; productVersion: number; claim: boolean },
): ContentDraft {
  const entry = findEntry(target);
  if (!entry) throw new Error("不支持的目标");
  const key = keyOf(target);
  const built =
    key === "amazon-US"
      ? buildUS(facts, opts.claim)
      : key === "amazon-JP"
        ? buildJP(facts)
        : buildTikTok(facts);
  return {
    artifact_id: ARTIFACT_IDS[key],
    product_id: DEMO_PRODUCT_ID,
    product_version: opts.productVersion,
    brief_id: BRIEF_IDS[key],
    platform: target.platform,
    market: target.market,
    locale: entry.locale,
    version: opts.version,
    fields: built.fields,
    claim_evidence: built.claim_evidence,
    strategy_notes: built.strategy_notes,
    warnings: [],
    status: "needs_review",
    prompt_version: "platform-content-writer@0.3",
    model: "mock-llm",
  };
}

export function buildBrief(target: Target, productVersion: number): Brief {
  const key = keyOf(target);
  const entry = findEntry(target)!;
  const jp = target.market === "JP";
  return {
    brief_id: BRIEF_IDS[key],
    product_id: DEMO_PRODUCT_ID,
    product_version: productVersion,
    platform: target.platform,
    market: target.market,
    locale: entry.locale,
    audience_hypothesis: jp ? "在小户型中居家办公的人" : "在小书桌上办公或学习的人",
    scenarios: [
      { text: jp ? "省スペース" : "small desk", basis: "insight", ref: "ins-03", status: "hypothesis" },
    ],
    terminology: [
      { zh: "收纳架", target: jp ? "収納ラック" : "desk organizer", source: "brand_glossary" },
    ],
    units: "metric",
    tone: "简洁、讲实用",
    forbidden_claims: ["抗菌", "环保认证"],
    uncertainties: jp ? ["缺少日本站的评论来验证省空间这一诉求"] : [],
    image_scene_prompt: jp
      ? "compact Japanese home desk, natural light, wooden desk surface"
      : "small home office desk, natural light, tidy workspace",
  };
}

/* ------------------------------------------------------------------ */
/* 检查：种子 + 「抗菌 / 功效声明」检测                                     */
/* ------------------------------------------------------------------ */
export const CLAIM_RULE_IDS = ["amz-us-claim-003", "amz-jp-claim-003", "tiktok-us-claim-001"];
const claimRuleId = (t: Target) =>
  t.platform === "tiktok_shop" ? "tiktok-us-claim-001" : t.market === "JP" ? "amz-jp-claim-003" : "amz-us-claim-003";

const CLAIM_RE = /antibacterial|anti-bacterial|99\.9\s*%|抗菌|抗菌率/i;

/** 取出命中位置所在的子句（按逗号、句号切），如 "Antibacterial rate 99.9%" */
function clauseAround(text: string): string {
  const m = CLAIM_RE.exec(text);
  if (!m) return "";
  // 句号只在后面是空白或结尾时才算句末，避免把 "99.9%" 里的小数点切断
  const parts = text.split(/(?<=[,，、。;；\n])|(?<=\.)(?=\s|$)/);
  let pos = 0;
  for (const p of parts) {
    if (m.index < pos + p.length) return p.replace(/[,，、.。;；\n]+$/, "").trim();
    pos += p.length;
  }
  return m[0];
}

/** 逐字段扫描，返回命中「功效声明但资料里没有依据」的 (field, quote) */
export function detectClaims(fields: ContentFields): { field: string; quote: string }[] {
  const hits: { field: string; quote: string }[] = [];
  const scan = (field: string, text: string) => {
    if (text && CLAIM_RE.test(text)) hits.push({ field, quote: clauseAround(text) });
  };
  scan("title", fields.title);
  fields.bullets.forEach((b, i) => scan(`bullets[${i}]`, b));
  scan("description", fields.description);
  fields.keywords.forEach((k, i) => scan(`keywords[${i}]`, k));
  if (fields.script) scan("script", fields.script);
  return hits;
}

export function claimCheck(
  id: string,
  artifact: ContentDraft,
  hit: { field: string; quote: string },
): CheckResult {
  return {
    check_id: id,
    target_type: "artifact",
    target_id: artifact.artifact_id,
    layer: "hard",
    rule_id: claimRuleId(artifact),
    severity: "block",
    field: hit.field,
    quote: hit.quote,
    problem: "这是功效声明，但资料中没有检测报告",
    missing_evidence: "抗菌检测报告（需对应具体型号）",
    suggestion: "删除该句，或改为 Easy to wipe clean（需要有“表面可擦拭”这一事实）",
  };
}

const base = (
  id: string,
  target_id: string,
  over: Partial<CheckResult>,
): CheckResult => ({
  check_id: id,
  target_type: "artifact",
  target_id,
  layer: "hard",
  rule_id: "",
  severity: "pass",
  field: "",
  quote: "",
  problem: "",
  missing_evidence: "",
  suggestion: "",
  ...over,
});

export function seedChecks(): CheckResult[] {
  return [
    // 美国站：1 阻断（抗菌）+ 1 警告 + 2 通过
    { ...claimCheck("chk-555", { artifact_id: "art-101", platform: "amazon", market: "US" } as ContentDraft, { field: "bullets[2]", quote: "Antibacterial rate 99.9%" }) },
    base("chk-556", "art-101", {
      layer: "semantic",
      rule_id: "amz-us-semantic-002",
      severity: "warn",
      field: "bullets[0]",
      quote: "suits any desk",
      problem: "「any desk」是绝对化表达，尺寸固定的商品无法适配所有桌面",
      missing_evidence: "适配桌面尺寸范围的依据",
      suggestion: "改为 fits most standard desks，或写明适用的桌面深度",
    }),
    base("chk-557", "art-101", {
      rule_id: "amz-us-title-001",
      severity: "pass",
      field: "title",
      problem: "标题长度在 200 字符内",
    }),
    base("chk-558", "art-101", {
      rule_id: "amz-us-unit-001",
      severity: "pass",
      field: "bullets[3]",
      problem: "尺寸同时给出英寸与厘米",
    }),
    // 日本站：1 信息不足 + 1 通过
    base("chk-601", "art-102", {
      layer: "semantic",
      rule_id: "amz-jp-semantic-004",
      severity: "info_missing",
      field: "title",
      quote: "省スペース",
      problem: "该卖点来自知乎洞察（假设），资料中没有对应的事实",
      missing_evidence: "日本站评论或搜索数据对「省スペース」诉求的验证",
      suggestion: "保留并在简报中标注为假设，或补充验证数据后再确认",
    }),
    base("chk-602", "art-102", {
      rule_id: "amz-jp-title-001",
      severity: "pass",
      field: "title",
      problem: "标题长度在上限内",
    }),
    base("chk-701", "art-103", {
      rule_id: "tiktok-us-script-001",
      severity: "pass",
      field: "script",
      problem: "脚本时长在 15–30 秒内",
    }),
  ];
}

/* ------------------------------------------------------------------ */
/* 图片                                                                */
/* ------------------------------------------------------------------ */
function cand(
  p: Partial<ImageCandidateView> &
    Pick<ImageCandidateView, "image_id" | "kind" | "market" | "provider" | "url">,
): ImageCandidateView {
  return {
    product_id: DEMO_PRODUCT_ID,
    product_version: 1,
    platform: "amazon",
    source_image_id: "photo-01",
    mask_id: "mask-01",
    model_version: "local-1.0",
    prompt: "",
    negative_prompt: "",
    seed: 1234,
    cost_usd: 0,
    latency_ms: 1200,
    storage_path: `images/${DEMO_PRODUCT_ID}/${p.image_id}.png`,
    fidelity: {
      ssim: 0.98,
      delta_e: 1.2,
      vlm_findings: [],
      passed: true,
      thresholds: { ssim_min: 0.95, delta_e_max: 3.0 },
    },
    depends_on_facts: [],
    status: "candidate",
    ...p,
  };
}

export function seedImages(): ImageCandidateView[] {
  const scene = (bg: string, caption: string, badge?: string, tiers = 2) =>
    placeholderImage({ bg, caption, badge, tiers });
  return [
    cand({ image_id: "img-300", kind: "white_main", market: "US", provider: "local", url: placeholderImage({ bg: "#FFFFFF", caption: "白底主图（示例）" }) }),
    cand({ image_id: "img-305", kind: "white_main", market: "JP", provider: "local", url: placeholderImage({ bg: "#FFFFFF", caption: "白底主图（示例）" }) }),
    cand({
      image_id: "img-303", kind: "scene", market: "US", provider: "provider_a", model_version: "a-2026-11",
      prompt: "small home office desk, natural light", negative_prompt: "text, watermark", seed: 2201,
      cost_usd: 0.04, latency_ms: 18000, url: scene("#E8EEF2", "US 场景图 · provider_a（示例）"),
    }),
    cand({
      image_id: "img-304", kind: "scene", market: "US", provider: "provider_b", model_version: "b-2026-10",
      prompt: "small home office desk, natural light", negative_prompt: "text, watermark", seed: 2202,
      cost_usd: 0.06, latency_ms: 24000,
      fidelity: { ssim: 0.96, delta_e: 2.1, vlm_findings: [], passed: true, thresholds: { ssim_min: 0.95, delta_e_max: 3.0 } },
      url: scene("#EFE9E1", "US 场景图 · provider_b（示例）"),
    }),
    cand({
      image_id: "img-301", kind: "scene", market: "JP", provider: "provider_a", model_version: "a-2026-11",
      prompt: "compact Japanese home desk, natural light", negative_prompt: "text, watermark", seed: 1234,
      cost_usd: 0.04, latency_ms: 18000, url: scene("#F1ECE4", "JP 场景图 · provider_a（示例）"),
    }),
    cand({
      // 保真未通过：商品形状被改变，被阻断。选定它必须返回 409 FIDELITY_BLOCKED
      image_id: "img-302", kind: "scene", market: "JP", provider: "provider_b", model_version: "b-2026-10",
      prompt: "compact Japanese home desk, natural light", negative_prompt: "text, watermark", seed: 1235,
      cost_usd: 0.06, latency_ms: 26000,
      fidelity: {
        ssim: 0.88, delta_e: 4.7,
        vlm_findings: ["商品轮廓被改变：支架层数由 2 层变为 3 层"],
        passed: false, thresholds: { ssim_min: 0.95, delta_e_max: 3.0 },
      },
      status: "blocked",
      url: scene("#E9E4DC", "JP 场景图 · provider_b（示例）", "商品被改动", 3),
    }),
    cand({
      image_id: "img-306", kind: "infographic", market: "US", provider: "local",
      depends_on_facts: ["fact-11", "fact-17", "fact-18", "fact-19"],
      url: placeholderImage({ bg: "#F7F8FA", caption: "尺寸信息图 24 × 14 × 30 cm（示例）" }),
    }),
    cand({
      image_id: "img-307", kind: "infographic", market: "JP", provider: "local",
      depends_on_facts: ["fact-11", "fact-17", "fact-18", "fact-19"],
      url: placeholderImage({ bg: "#F7F8FA", caption: "サイズ図 24 × 14 × 30 cm（示例）" }),
    }),
  ];
}

/* ------------------------------------------------------------------ */
/* 任务                                                                */
/* ------------------------------------------------------------------ */
export const CONTENT_NODES = ["build_brief", "generate_content", "hard_check", "semantic_review"] as const;
export const IMAGE_NODES = ["remove_bg", "generate_scene", "check_fidelity"] as const;

export function makeNodes(kind: "content" | "image", targets: Target[], status: JobNode["status"]): JobNode[] {
  const names = kind === "content" ? CONTENT_NODES : IMAGE_NODES;
  return targets.flatMap((t) =>
    names.map((name) => ({
      name,
      target: nodeTarget(t),
      status,
      attempts: status === "pending" ? 0 : 1,
      error: null,
    })),
  );
}

export function makeInitialState(): MockState {
  const now = new Date().toISOString();
  const facts = seedFacts();
  const usJp: Target[] = SUPPORT_MATRIX.slice(0, 2).map(({ platform, market }) => ({ platform, market }));
  const artifacts = usJp.map((t) =>
    buildDraft(t, facts, { version: 1, productVersion: 1, claim: true }),
  );
  const seedJob: Job = {
    job_id: "job-9",
    kind: "content",
    product_id: DEMO_PRODUCT_ID,
    product_version: 1,
    targets: usJp,
    status: "needs_review",
    nodes: makeNodes("content", usJp, "done"),
    // 故意不按 targetKey 排序（与 01 示例一致），这样界面第一次生成时会得到新的 job，
    // 能演示轮询进度；同一组目标再次提交则走幂等，直接回到同一个 job
    idempotency_key: `${DEMO_PRODUCT_ID}:v1:content:amazon-US,amazon-JP`,
    created_at: now,
    heartbeat_at: now,
  };
  return {
    product: {
      product_id: DEMO_PRODUCT_ID,
      name: "竹制桌面收纳架（2 层）",
      category: "home_storage",
      product_version: 1,
    },
    facts,
    originals: [
      { source_image_id: "photo-01", url: placeholderImage({ bg: "#D9DEE3", caption: "实拍图 photo-01（示例）" }) },
      { source_image_id: "photo-02", url: placeholderImage({ bg: "#CFD6DC", caption: "实拍图 photo-02（示例）" }) },
    ],
    artifacts,
    checks: seedChecks(),
    briefs: usJp.map((t) => buildBrief(t, 1)),
    insights: seedInsights(),
    images: seedImages(),
    jobs: [{ job: seedJob, tick: 99, artifactIds: artifacts.map((a) => a.artifact_id), materialized: true }],
    seq: 10,
    claimAllowed: { "art-101": true },
  };
}
