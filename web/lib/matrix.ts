/**
 * 支持矩阵（01 第 3 节）。平台和市场只开放这 3 个组合，前后端都要校验。
 * 界面上所有「选目标」的地方都由 SUPPORT_MATRIX 生成，不存在自由组合。
 */
import { z } from "zod";
import type { ImageKind, Locale, Market, Platform, Target } from "./types";

export const PLATFORMS = ["amazon", "tiktok_shop"] as const;
export const MARKETS = ["US", "JP"] as const;

export interface MatrixEntry extends Target {
  locale: Locale;
  /** 展示名，如 Amazon US */
  label: string;
  /** P0 = 主链路；P1 = 时间不够先砍 */
  priority: "P0" | "P1";
  /** 文案类内容：amazon 为标题、五点、描述、关键词；tiktok 为短视频脚本 */
  contentKind: "listing" | "script";
  imageKinds: ImageKind[];
}

export const SUPPORT_MATRIX: readonly MatrixEntry[] = [
  {
    platform: "amazon",
    market: "US",
    locale: "en-US",
    label: "Amazon US",
    priority: "P0",
    contentKind: "listing",
    imageKinds: ["white_main", "scene", "infographic"],
  },
  {
    platform: "amazon",
    market: "JP",
    locale: "ja-JP",
    label: "Amazon JP",
    priority: "P0",
    contentKind: "listing",
    imageKinds: ["white_main", "scene", "infographic"],
  },
  {
    platform: "tiktok_shop",
    market: "US",
    locale: "en-US",
    label: "TikTok Shop US",
    priority: "P1",
    contentKind: "script",
    imageKinds: ["scene"],
  },
] as const;

export function findEntry(t: Target): MatrixEntry | undefined {
  return SUPPORT_MATRIX.find(
    (e) => e.platform === t.platform && e.market === t.market,
  );
}

export function isSupported(t: Target): boolean {
  return findEntry(t) !== undefined;
}

export function localeOf(t: Target): Locale {
  const e = findEntry(t);
  if (!e) throw new Error(`不支持的目标：${t.platform}/${t.market}`);
  return e.locale;
}

export function labelOf(t: Target): string {
  return findEntry(t)?.label ?? `${t.platform} ${t.market}`;
}

/* ------------------------------------------------------------------ */
/* target 字符串互转                                                    */
/*   key  ：`amazon-US`   用于 URL 参数 ?target= 和 idempotency_key      */
/*   node ：`amazon/US`   用于 Job.nodes[].target（01 第 4 节示例）        */
/* 平台名含下划线（tiktok_shop）但不含连字符，所以按最后一个 `-` 切分是安全的。   */
/* ------------------------------------------------------------------ */
export function targetKey(t: Target): string {
  return `${t.platform}-${t.market}`;
}

export function nodeTarget(t: Target): string {
  return `${t.platform}/${t.market}`;
}

function build(platform: string, market: string): Target | null {
  const t = { platform, market } as Target;
  return isSupported(t) ? t : null;
}

/** 解析 `amazon-US`。不在支持矩阵内返回 null（URL 被手改时不报错，回退到默认） */
export function parseTargetKey(key: string | null | undefined): Target | null {
  if (!key) return null;
  const i = key.lastIndexOf("-");
  if (i <= 0) return null;
  return build(key.slice(0, i), key.slice(i + 1));
}

/** 解析 `amazon/US` */
export function parseNodeTarget(s: string | null | undefined): Target | null {
  if (!s) return null;
  const i = s.indexOf("/");
  if (i <= 0) return null;
  return build(s.slice(0, i), s.slice(i + 1));
}

export function sameTarget(a: Target, b: Target): boolean {
  return a.platform === b.platform && a.market === b.market;
}

/**
 * 03 第 5.2 节：`${product_id}:v${version}:content:${targets.sort().join(',')}`
 * 按 targetKey 排序，保证同一组目标无论勾选顺序都得到同一个 key。
 */
export function contentIdempotencyKey(
  productId: string,
  version: number,
  targets: Target[],
): string {
  const keys = targets.map(targetKey).sort();
  return `${productId}:v${version}:content:${keys.join(",")}`;
}

/* ------------------------------------------------------------------ */
/* Zod schema                                                          */
/* ------------------------------------------------------------------ */
export const TargetSchema = z
  .object({
    platform: z.enum(PLATFORMS),
    market: z.enum(MARKETS),
  })
  .refine(isSupported, { message: "暂不支持该平台和市场的组合" });

export const TargetsSchema = z
  .array(TargetSchema)
  .min(1, "至少选择一个目标市场");

export type { Market, Platform };
