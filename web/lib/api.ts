/**
 * 唯一的数据入口。组件和 hooks 只从这里取数，不直接 fetch、不直接碰 lib/mock。
 * NEXT_PUBLIC_USE_MOCK=true → lib/mock（内存状态机）；否则 → 真实 API（01 第 6 节）。
 *
 * 非 2xx 一律抛 ApiError { status, code, message, action }，组件只认 code。
 *
 * 与 03 第 6.1 节签名的差异：exportArtifactUrl / exportZipUrl 返回 Promise<string>（blob URL）。
 * 原因：真实 API 的下载要带 Bearer token，只能 fetch 取回 blob；mock 也是点击时现场生成。
 * mock 用动态 import 加载，生产构建（USE_MOCK=false）不会把 mock 代码带进首屏。
 */
import { request, requestBlobUrl } from "./http";
import type {
  ArtifactsResponse,
  ContentDraft,
  ContentFields,
  CreateImageJobRequest,
  CreateJobRequest,
  CreateProductResponse,
  ExportFormat,
  GetImagesResponse,
  GetProductResponse,
  Job,
  PatchFactsRequest,
  PatchFactsResponse,
  Product,
} from "./types";

export const USE_MOCK = process.env.NEXT_PUBLIC_USE_MOCK === "true";

export interface Api {
  listProducts?(): Promise<{ products: Product[] }>;
  createProduct(form: FormData): Promise<CreateProductResponse>;
  getProduct(id: string): Promise<GetProductResponse>;
  patchFacts(
    id: string,
    facts: PatchFactsRequest["facts"],
  ): Promise<PatchFactsResponse>;
  createJob(body: CreateJobRequest): Promise<{ job_id: string }>;
  getJob(id: string): Promise<Job>;
  retryJob?(id: string): Promise<{ job_id: string }>;
  getArtifacts(jobId: string, scope?: "job" | "product"): Promise<ArtifactsResponse>;
  createRevision(
    artifactId: string,
    fields: ContentFields,
  ): Promise<ContentDraft>;
  approveArtifact(artifactId: string, version: number): Promise<void>;
  exportArtifactUrl(artifactId: string, format: ExportFormat): Promise<string>;
  createImageJob(
    productId: string,
    body: CreateImageJobRequest,
  ): Promise<{ job_id: string }>;
  getImages(productId: string): Promise<GetImagesResponse>;
  selectImage(id: string): Promise<void>;
  approveImage(id: string): Promise<void>;
  exportZipUrl(productId: string): Promise<string>;
}

const real: Api = {
  listProducts: () => request<{ products: Product[] }>("/products"),
  createProduct: (form) =>
    request<CreateProductResponse>("/products", { method: "POST", form }),
  getProduct: (id) => request<GetProductResponse>(`/products/${id}`),
  patchFacts: (id, facts) =>
    request<PatchFactsResponse>(`/products/${id}/facts`, {
      method: "PATCH",
      json: { facts },
    }),
  createJob: (body) =>
    request<{ job_id: string }>("/jobs", { method: "POST", json: body }),
  getJob: (id) => request<Job>(`/jobs/${id}`),
  retryJob: (id) => request<{ job_id: string }>(`/jobs/${id}/retry`, { method: "POST" }),
  getArtifacts: (jobId, scope) =>
    request<ArtifactsResponse>(`/jobs/${jobId}/artifacts${scope === "product" ? "?scope=product" : ""}`),
  createRevision: (artifactId, fields) =>
    request<ContentDraft>(`/artifacts/${artifactId}/revisions`, {
      method: "POST",
      json: { fields },
    }),
  approveArtifact: (artifactId, version) =>
    request<void>(`/artifacts/${artifactId}/approve`, {
      method: "POST",
      json: { version },
    }),
  // 下载要带 Authorization，<a href> 做不到：取回 blob 再下载（03 第 7 节第 16 条，方案 A）
  exportArtifactUrl: (artifactId, format) =>
    requestBlobUrl(`/artifacts/${artifactId}/export?format=${format}`),
  createImageJob: (productId, body) =>
    request<{ job_id: string }>(`/products/${productId}/images/jobs`, {
      method: "POST",
      json: body,
    }),
  getImages: (productId) => request<GetImagesResponse>(`/products/${productId}/images`),
  selectImage: (id) => request<void>(`/images/${id}/select`, { method: "POST" }),
  approveImage: (id) => request<void>(`/images/${id}/approve`, { method: "POST" }),
  exportZipUrl: (productId) => requestBlobUrl(`/products/${productId}/export.zip`),
};

async function backend(): Promise<Api> {
  if (USE_MOCK) return (await import("./mock")).mockApi;
  return real;
}

export const api: Api = {
  listProducts: real.listProducts,
  createProduct: async (a) => (await backend()).createProduct(a),
  getProduct: async (a) => (await backend()).getProduct(a),
  patchFacts: async (a, b) => (await backend()).patchFacts(a, b),
  createJob: async (a) => (await backend()).createJob(a),
  getJob: async (a) => (await backend()).getJob(a),
  retryJob: real.retryJob,
  getArtifacts: async (a, b) => (await backend()).getArtifacts(a, b),
  createRevision: async (a, b) => (await backend()).createRevision(a, b),
  approveArtifact: async (a, b) => (await backend()).approveArtifact(a, b),
  exportArtifactUrl: async (a, b) => (await backend()).exportArtifactUrl(a, b),
  createImageJob: async (a, b) => (await backend()).createImageJob(a, b),
  getImages: async (a) => (await backend()).getImages(a),
  selectImage: async (a) => (await backend()).selectImage(a),
  approveImage: async (a) => (await backend()).approveImage(a),
  exportZipUrl: async (a) => (await backend()).exportZipUrl(a),
};
