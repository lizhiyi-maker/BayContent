/** 上传限制。大小上限以 B 的为准，暂定 10 MB（03 第 7 节 GAP-9）。 */
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const ACCEPT_EXT = ["csv", "xlsx", "png", "jpg", "jpeg"] as const;
export const ACCEPT_ATTR = ACCEPT_EXT.map((e) => `.${e}`).join(",");

export type FileKind = "csv" | "xlsx" | "image";

export function fileKind(f: File): FileKind | null {
  const ext = f.name.split(".").pop()?.toLowerCase();
  if (ext === "csv" || ext === "xlsx") return ext;
  if (ext === "png" || ext === "jpg" || ext === "jpeg") return "image";
  return null;
}

/** 返回 null 表示通过；否则是就地提示的原因（逐个文件提示，不整体失败） */
export function validateFile(f: File): string | null {
  if (!fileKind(f)) return "只支持 XLSX、CSV、PNG 和 JPEG";
  if (f.size === 0) return "文件是空的";
  if (f.size > MAX_UPLOAD_BYTES) {
    return `超过 ${MAX_UPLOAD_BYTES / 1024 / 1024} MB 上限（当前 ${(f.size / 1024 / 1024).toFixed(1)} MB）`;
  }
  return null;
}

export function formatSize(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}
