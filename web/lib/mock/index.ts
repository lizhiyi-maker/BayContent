/**
 * mock 适配器：签名与 lib/api.ts 的 Api 完全一致。
 * 加一点点延迟，让加载态和轮询在界面上真实可见。
 */
import { ApiError } from "../http";
import type { Api } from "../api";
import type { CheckResult, ContentDraft, ExportFormat } from "../types";
import {
  approveArtifact,
  approveImage,
  artifactWithChecks,
  createImageJob,
  createJob,
  createProduct,
  createRevision,
  getArtifacts,
  getImages,
  getJob,
  getProduct,
  getState,
  patchFacts,
  selectImage,
} from "./store";
import { buildZip, type ZipEntry } from "./zip";

const LATENCY_MS = 120;
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const wrap =
  <A extends unknown[], R>(fn: (...a: A) => R) =>
  async (...a: A): Promise<R> => {
    await sleep(LATENCY_MS);
    return fn(...a);
  };

/* ------------------------------------------------------------------ */
/* 导出内容（只有已批准的版本可以导出）                                     */
/* ------------------------------------------------------------------ */
function toMarkdown(a: ContentDraft): string {
  const f = a.fields;
  const lines = [`# ${a.platform} ${a.market} · v${a.version}`, ""];
  if (f.title) lines.push(`## Title`, f.title, "");
  if (f.bullets.length) lines.push(`## Bullets`, ...f.bullets.map((b) => `- ${b}`), "");
  if (f.description) lines.push(`## Description`, f.description, "");
  if (f.keywords.length) lines.push(`## Keywords`, f.keywords.join(", "), "");
  if (f.script) lines.push(`## Script`, f.script, "");
  lines.push("---", "AI 生成内容，已由卖家审核。mock 示例数据。");
  return lines.join("\n");
}

const csvCell = (v: string) => `"${v.replace(/"/g, '""')}"`;
function toCsv(a: ContentDraft): string {
  const f = a.fields;
  const rows: [string, string][] = [];
  if (f.title) rows.push(["title", f.title]);
  f.bullets.forEach((b, i) => rows.push([`bullet_${i + 1}`, b]));
  if (f.description) rows.push(["description", f.description]);
  if (f.keywords.length) rows.push(["keywords", f.keywords.join("; ")]);
  if (f.script) rows.push(["script", f.script]);
  // BOM：让 Excel 正确识别 UTF-8
  return "﻿" + ["field,value", ...rows.map(([k, v]) => `${k},${csvCell(v)}`)].join("\r\n");
}

function approvedOrThrow(id: string): { artifact: ContentDraft; checks: CheckResult[] } {
  const r = artifactWithChecks(id);
  if (r.artifact.status !== "approved") {
    throw new ApiError(409, "NOT_APPROVED", "只有已批准的版本可以导出");
  }
  return r;
}

function blobUrl(data: BlobPart, type: string): string {
  return URL.createObjectURL(new Blob([data], { type }));
}

function exportArtifactUrl(id: string, format: ExportFormat): string {
  const { artifact, checks } = approvedOrThrow(id);
  if (format === "json") {
    return blobUrl(JSON.stringify({ artifact, checks }, null, 2), "application/json");
  }
  if (format === "md") return blobUrl(toMarkdown(artifact), "text/markdown;charset=utf-8");
  return blobUrl(toCsv(artifact), "text/csv;charset=utf-8");
}

function dataUriToText(uri: string): string {
  const i = uri.indexOf(",");
  return decodeURIComponent(uri.slice(i + 1));
}

function exportZipUrl(productId: string): string {
  const s = getState();
  if (productId !== s.product.product_id) {
    throw new ApiError(404, "NOT_FOUND", `商品 ${productId} 不存在`);
  }
  const approved = s.artifacts.filter((a) => a.status === "approved");
  const images = s.images.filter((i) => i.status === "approved");
  if (approved.length === 0 && images.length === 0) {
    throw new ApiError(409, "NOT_APPROVED", "还没有已批准的内容，不能打包");
  }
  const entries: ZipEntry[] = [];
  for (const a of approved) {
    const stem = `copy/${a.platform}-${a.market}-v${a.version}`;
    entries.push({ name: `${stem}.json`, data: JSON.stringify(a, null, 2) });
    entries.push({ name: `${stem}.md`, data: toMarkdown(a) });
  }
  for (const im of images) {
    entries.push({ name: `images/${im.image_id}.svg`, data: dataUriToText(im.url) });
  }
  const ids = new Set(approved.map((a) => a.artifact_id));
  entries.push({
    name: "risk-report.json",
    data: JSON.stringify(
      s.checks.filter((c) => ids.has(c.target_id)),
      null,
      2,
    ),
  });
  entries.push({
    name: "AI-generation-note.md",
    data:
      "# AI 生成说明\n\n本包中的文案与图片由 BayContent 的 mock 环境生成，仅为界面演示用的示例数据。\n" +
      "文案已由卖家逐条审核后批准；风险报告只说明已覆盖规则内的检查结果。\n",
  });
  return blobUrl(buildZip(entries), "application/zip");
}

export const mockApi: Api = {
  createProduct: wrap(createProduct),
  getProduct: wrap(getProduct),
  patchFacts: wrap(patchFacts),
  createJob: wrap(createJob),
  getJob: wrap(getJob),
  getArtifacts: wrap(getArtifacts),
  createRevision: wrap(createRevision),
  approveArtifact: wrap(approveArtifact),
  exportArtifactUrl: wrap(exportArtifactUrl),
  createImageJob: wrap(createImageJob),
  getImages: wrap(getImages),
  selectImage: wrap(selectImage),
  approveImage: wrap(approveImage),
  exportZipUrl: wrap(exportZipUrl),
};

export { resetMockState } from "./store";
