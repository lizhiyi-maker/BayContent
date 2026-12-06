/**
 * mock 状态机（03 第 6.3 节）。不是静态 JSON：它能演完三条亮点链路。
 *
 * 1. createJob 之后，getJob 每被调用一次就推进一个节点，最终 needs_review
 * 2. 「Antibacterial rate 99.9%」对应一条 block 检查；createRevision 删掉该句后检查消失
 * 3. patchFacts 把 fact-17 改成 26：product_version +1；引用了它的 artifact / image 变 stale，审批作废
 * 4. 有阻断时 approveArtifact → 409 BLOCKING_ISSUES_UNRESOLVED
 * 5. 保真未通过的候选图，selectImage → 409 FIDELITY_BLOCKED
 *
 * 状态是纯 JSON，存在模块变量里，并同步到 sessionStorage：刷新页面不丢进度，
 * 关掉标签页才重置。页面右上角的「重置」可以随时回到种子状态。
 */
import { ApiError } from "../http";
import { isSupported, nodeTarget, targetKey } from "../matrix";
import type {
  CheckResult,
  ContentDraft,
  ContentFields,
  CreateImageJobRequest,
  CreateJobRequest,
  Fact,
  Job,
  PatchFactsRequest,
  PatchFactsResponse,
  Target,
} from "../types";
import {
  ARTIFACT_IDS,
  CLAIM_RULE_IDS,
  CONTENT_NODES,
  IMAGE_NODES,
  buildBrief,
  buildDraft,
  claimCheck,
  detectClaims,
  makeInitialState,
  makeNodes,
  type MockJob,
  type MockState,
} from "./data/seed";

const STORAGE_KEY = "baycontent:mock-state:v1";

let state: MockState | null = null;

function load(): MockState {
  if (state) return state;
  if (typeof window !== "undefined") {
    try {
      const raw = window.sessionStorage.getItem(STORAGE_KEY);
      if (raw) {
        state = JSON.parse(raw) as MockState;
        return state;
      }
    } catch {
      /* 损坏的存档：回到种子 */
    }
  }
  state = makeInitialState();
  return state;
}

function save() {
  if (typeof window === "undefined" || !state) return;
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    /* 存储已满或被禁用：只丢持久化，不影响本次会话 */
  }
}

/** 回到种子状态（演示前重置用） */
export function resetMockState() {
  state = makeInitialState();
  save();
}

/** 读取状态（给 mock/index.ts 和导出用） */
export function getState(): MockState {
  return load();
}

/* ------------------------------------------------------------------ */
/* 工具                                                                */
/* ------------------------------------------------------------------ */
const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
const nowIso = () => new Date().toISOString();

function notFound(what: string, id: string): never {
  throw new ApiError(404, "NOT_FOUND", `${what} ${id} 不存在`);
}

function artifactOf(s: MockState, id: string): ContentDraft {
  return s.artifacts.find((a) => a.artifact_id === id) ?? notFound("产物", id);
}

export function blockCount(s: MockState, artifactId: string): number {
  return s.checks.filter(
    (c) => c.target_type === "artifact" && c.target_id === artifactId && c.severity === "block",
  ).length;
}

/* ------------------------------------------------------------------ */
/* 商品与事实                                                           */
/* ------------------------------------------------------------------ */
export function createProduct(form: FormData) {
  const s = load();
  const name = String(form.get("name") ?? "").trim();
  if (name) s.product.name = name;
  save();
  // mock 只有演示商品：上传不会真的抽取，返回演示商品的事实（含 1 个 missing）
  return clone({
    product_id: s.product.product_id,
    product_version: s.product.product_version,
    facts: s.facts,
  });
}

export function getProduct(id: string) {
  const s = load();
  if (id !== s.product.product_id) notFound("商品", id);
  return clone({
    product: s.product,
    facts: s.facts,
    images: s.originals,
    // 新的在前
    latest_jobs: [...s.jobs].reverse().map((j) => j.job),
  });
}

export function patchFacts(id: string, patch: PatchFactsRequest["facts"]): PatchFactsResponse {
  const s = load();
  if (id !== s.product.product_id) notFound("商品", id);

  const changed = new Set<string>();
  for (const p of patch) {
    const f = s.facts.find((x) => x.fact_id === p.fact_id) ?? notFound("事实", p.fact_id);
    if (f.value !== p.value) changed.add(f.fact_id);
    f.value = p.value;
    f.verification = p.verification;
  }

  // 只有「值」变了才算事实变更：把 extracted 点成「已确认」不会让已有内容过期。
  // （这是 mock 的假设，01 没写，见 03 第 7 节 GAP-19）
  if (changed.size === 0) {
    save();
    return { product_version: s.product.product_version, stale_artifacts: [], stale_images: [] };
  }

  s.product.product_version += 1;
  for (const f of s.facts) if (changed.has(f.fact_id)) f.product_version = s.product.product_version;

  const staleArtifacts: string[] = [];
  for (const a of s.artifacts) {
    if (a.claim_evidence.some((e) => e.fact_ids.some((id2) => changed.has(id2)))) {
      a.status = "stale"; // 审批随之作废：status 不再是 approved
      staleArtifacts.push(a.artifact_id);
    }
  }
  const staleImages: string[] = [];
  for (const im of s.images) {
    if (im.depends_on_facts.some((id2) => changed.has(id2))) {
      im.status = "stale";
      staleImages.push(im.image_id);
    }
  }
  save();
  return {
    product_version: s.product.product_version,
    stale_artifacts: staleArtifacts,
    stale_images: staleImages,
  };
}

/* ------------------------------------------------------------------ */
/* 任务                                                                */
/* ------------------------------------------------------------------ */
function validateTargets(targets: Target[]) {
  for (const t of targets) {
    if (!isSupported(t)) {
      throw new ApiError(422, "UNSUPPORTED_TARGET", "暂不支持该平台和市场的组合");
    }
  }
  if (targets.length === 0) {
    throw new ApiError(422, "UNSUPPORTED_TARGET", "至少选择一个目标市场");
  }
}

function newJob(s: MockState, kind: "content" | "image", body: {
  product_version: number;
  targets: Target[];
  idempotency_key: string;
}): MockJob {
  const id = `job-${s.seq++}`;
  const t = nowIso();
  const mj: MockJob = {
    job: {
      job_id: id,
      kind,
      product_id: s.product.product_id,
      product_version: body.product_version,
      targets: body.targets,
      status: "queued",
      nodes: makeNodes(kind, body.targets, "pending"),
      idempotency_key: body.idempotency_key,
      created_at: t,
      heartbeat_at: t,
    },
    tick: 0,
    artifactIds: body.targets.map((x) => ARTIFACT_IDS[targetKey(x)]),
    materialized: false,
  };
  s.jobs.push(mj);
  return mj;
}

export function createJob(body: CreateJobRequest): { job_id: string } {
  const s = load();
  validateTargets(body.targets);
  // 幂等：同一个 key 返回同一个 job
  const existing = s.jobs.find((j) => j.job.idempotency_key === body.idempotency_key);
  if (existing) return { job_id: existing.job.job_id };
  const mj = newJob(s, "content", body);
  save();
  return { job_id: mj.job.job_id };
}

export function createImageJob(productId: string, body: CreateImageJobRequest): { job_id: string } {
  const s = load();
  if (productId !== s.product.product_id) notFound("商品", productId);
  const targets: Target[] = body.markets.map((market) => ({ platform: "amazon", market }));
  validateTargets(targets);
  const existing = s.jobs.find((j) => j.job.idempotency_key === body.idempotency_key);
  if (existing) return { job_id: existing.job.job_id };
  const mj = newJob(s, "image", { ...body, targets });
  save();
  return { job_id: mj.job.job_id };
}

/** 一次轮询推进一步；不同 target 错开一拍，让进度面板看起来是并行但不同步 */
function advance(s: MockState, mj: MockJob) {
  const { job } = mj;
  if (job.status !== "queued" && job.status !== "running") return;
  mj.tick += 1;
  const names = job.kind === "content" ? CONTENT_NODES : IMAGE_NODES;
  job.status = "running";
  job.heartbeat_at = nowIso();

  let allDone = true;
  job.targets.forEach((t, ti) => {
    const progress = mj.tick - 1 - ti; // 已完成的节点数
    names.forEach((name, ni) => {
      const node = job.nodes.find((n) => n.name === name && n.target === nodeTarget(t));
      if (!node) return;
      if (ni < progress) {
        node.status = "done";
        node.attempts = 1;
      } else if (ni === progress) {
        node.status = "running";
        node.attempts = 1;
        allDone = false;
      } else {
        node.status = "pending";
        allDone = false;
      }
    });
  });

  if (allDone) {
    job.status = "needs_review";
    materialize(s, mj);
  }
}

/** 任务完成：把产出落到 state */
function materialize(s: MockState, mj: MockJob) {
  if (mj.materialized) return;
  mj.materialized = true;

  if (mj.job.kind === "image") {
    // 过期的图重新生成：回到候选，版本跟上当前事实
    for (const im of s.images) {
      if (im.status === "stale" && mj.job.targets.some((t) => t.market === im.market)) {
        im.status = im.fidelity.passed ? "candidate" : "blocked";
        im.product_version = s.product.product_version;
      }
    }
    return;
  }

  for (const t of mj.job.targets) {
    const id = ARTIFACT_IDS[targetKey(t)];
    const prev = s.artifacts.find((a) => a.artifact_id === id);
    const claim = s.claimAllowed[id] ?? id === "art-101";
    const draft = buildDraft(t, s.facts, {
      version: (prev?.version ?? 0) + 1,
      productVersion: s.product.product_version,
      claim,
    });
    // 重新生成：旧审批作废（新草稿 status = needs_review）
    s.artifacts = s.artifacts.filter((a) => a.artifact_id !== id);
    s.artifacts.push(draft);
    s.artifacts.sort((a, b) => a.artifact_id.localeCompare(b.artifact_id));
    s.briefs = s.briefs.filter((b) => b.brief_id !== draft.brief_id);
    s.briefs.push(buildBrief(t, s.product.product_version));

    // 新版本的检查整体换新：保留种子里那条「模型审查 / 通过」类检查，重新检测功效声明
    s.checks = s.checks.filter((c) => !(c.target_type === "artifact" && c.target_id === id && CLAIM_RULE_IDS.includes(c.rule_id)));
    recomputeClaimChecks(s, draft);
  }
}

export function getJob(id: string): Job {
  const s = load();
  const mj = s.jobs.find((j) => j.job.job_id === id) ?? notFound("任务", id);
  advance(s, mj);
  save();
  return clone(mj.job);
}

/* ------------------------------------------------------------------ */
/* 产物、检查、审批                                                      */
/* ------------------------------------------------------------------ */
export function getArtifacts(jobId: string) {
  const s = load();
  const mj = s.jobs.find((j) => j.job.job_id === jobId) ?? notFound("任务", jobId);
  // 内容任务没跑完时还没有产物
  const ready = mj.job.kind === "content" && mj.materialized;
  const artifacts = ready
    ? s.artifacts.filter((a) => mj.artifactIds.includes(a.artifact_id))
    : [];
  const ids = new Set(artifacts.map((a) => a.artifact_id));
  return clone({
    artifacts,
    checks: s.checks.filter((c) => c.target_type === "artifact" && ids.has(c.target_id)),
    briefs: s.briefs.filter((b) => artifacts.some((a) => a.brief_id === b.brief_id)),
    insights: s.insights,
  });
}

/** 重新检测「功效声明」：保留仍然命中的旧检查（id 不变），删掉不再命中的，补上新命中的 */
function recomputeClaimChecks(s: MockState, draft: ContentDraft) {
  const hits = detectClaims(draft.fields);
  const old = s.checks.filter(
    (c) => c.target_id === draft.artifact_id && CLAIM_RULE_IDS.includes(c.rule_id),
  );
  const next: CheckResult[] = hits.map((h) => {
    const same = old.find((c) => c.field === h.field && c.quote === h.quote);
    return same ?? claimCheck(`chk-${s.seq++}`, draft, h);
  });
  s.checks = [
    ...s.checks.filter(
      (c) => !(c.target_id === draft.artifact_id && CLAIM_RULE_IDS.includes(c.rule_id)),
    ),
    ...next,
  ];
}

export function createRevision(artifactId: string, fields: ContentFields): ContentDraft {
  const s = load();
  const a = artifactOf(s, artifactId);
  a.fields = clone(fields);
  a.version += 1;
  // 改过内容：旧审批作废；过期的产物仍保持过期，要重新生成才能解除
  if (a.status !== "stale") a.status = "needs_review";
  recomputeClaimChecks(s, a);
  if (detectClaims(a.fields).length === 0) s.claimAllowed[artifactId] = false;
  save();
  return clone(a);
}

export function approveArtifact(artifactId: string, version: number): void {
  const s = load();
  const a = artifactOf(s, artifactId);
  if (a.status === "stale" || a.version !== version) {
    throw new ApiError(409, "STALE_VERSION", "事实已经变更，这一版内容已过期");
  }
  const n = blockCount(s, artifactId);
  if (n > 0) {
    throw new ApiError(409, "BLOCKING_ISSUES_UNRESOLVED", `还有 ${n} 个阻断问题未解决，暂不能审批`);
  }
  a.status = "approved";
  save();
}

/* ------------------------------------------------------------------ */
/* 图片                                                                */
/* ------------------------------------------------------------------ */
export function getImages(productId: string) {
  const s = load();
  if (productId !== s.product.product_id) notFound("商品", productId);
  return clone({ originals: s.originals, candidates: s.images });
}

export function selectImage(id: string): void {
  const s = load();
  const im = s.images.find((x) => x.image_id === id) ?? notFound("图片", id);
  if (im.status === "blocked" || !im.fidelity.passed) {
    throw new ApiError(409, "FIDELITY_BLOCKED", "生成图中的商品与实拍图不一致，已阻断");
  }
  if (im.status === "stale") {
    throw new ApiError(409, "STALE_VERSION", "事实已经变更，这张图已过期");
  }
  // 同一 市场 × 类型 只能选定一张
  for (const o of s.images) {
    if (o !== im && o.market === im.market && o.kind === im.kind && (o.status === "selected" || o.status === "approved")) {
      o.status = "candidate";
    }
  }
  im.status = "selected";
  save();
}

export function approveImage(id: string): void {
  const s = load();
  const im = s.images.find((x) => x.image_id === id) ?? notFound("图片", id);
  if (im.status === "stale") {
    throw new ApiError(409, "STALE_VERSION", "事实已经变更，这张图已过期");
  }
  if (im.status !== "selected" && im.status !== "approved") {
    throw new ApiError(409, "IMAGE_NOT_SELECTED", "请先选定这张图，再审批");
  }
  im.status = "approved";
  save();
}

/** 供导出用：某个产物 + 它的检查 */
export function artifactWithChecks(id: string): { artifact: ContentDraft; checks: CheckResult[] } {
  const s = load();
  const artifact = artifactOf(s, id);
  return {
    artifact: clone(artifact),
    checks: clone(s.checks.filter((c) => c.target_id === id)),
  };
}

/** 供导出用：事实表 */
export function allFacts(): Fact[] {
  return clone(load().facts);
}
