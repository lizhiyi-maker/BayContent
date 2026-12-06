/** fetch 封装：Bearer token；错误统一转换为 ApiError（组件只认 code）。 */
import type { ApiErrorBody } from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

/** 黑客松期间的共享演示账号 token，不是密钥 */
const DEMO_USER_TOKEN = process.env.NEXT_PUBLIC_DEMO_USER_TOKEN ?? "";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly action?: string;

  constructor(status: number, code: string, message: string, action?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.action = action;
  }
}

export function isApiError(e: unknown): e is ApiError {
  return e instanceof ApiError;
}

async function send(
  path: string,
  init: Omit<RequestInit, "body"> & { json?: unknown; form?: FormData },
): Promise<Response> {
  const { json, form, headers, ...rest } = init;
  const h = new Headers(headers);
  if (DEMO_USER_TOKEN) h.set("Authorization", `Bearer ${DEMO_USER_TOKEN}`);
  let body: BodyInit | undefined;
  if (form) {
    body = form; // multipart：不要手动设置 Content-Type，浏览器会带上 boundary
  } else if (json !== undefined) {
    h.set("Content-Type", "application/json");
    body = JSON.stringify(json);
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, { ...rest, headers: h, body });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "无法连接到服务器，请检查网络后重试");
  }

  if (!res.ok) {
    let parsed: Partial<ApiErrorBody> = {};
    try {
      parsed = (await res.json()) as Partial<ApiErrorBody>;
    } catch {
      /* 非 JSON 响应 */
    }
    const e = parsed.error;
    throw new ApiError(
      res.status,
      e?.code ?? `HTTP_${res.status}`,
      e?.message ?? `请求失败（${res.status}）`,
      e?.action,
    );
  }
  return res;
}

export async function request<T>(
  path: string,
  init: Omit<RequestInit, "body"> & { json?: unknown; form?: FormData } = {},
): Promise<T> {
  const res = await send(path, init);
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

/**
 * 下载文件：带 Authorization 取回 blob，返回 blob URL（03 第 7 节第 16 条，方案 A）。
 * 不能直接给 <a href> 一个后端地址：那样的请求带不上 Bearer token。
 * 调用方用完要 revoke（lib/download.ts 会处理）。
 */
export async function requestBlobUrl(path: string): Promise<string> {
  const res = await send(path, {});
  return URL.createObjectURL(await res.blob());
}
