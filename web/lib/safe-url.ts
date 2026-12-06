/** 模型 / 检索结果里的链接只接受 http(s)，避免 javascript: 之类的 URL 进入 href */
export function safeHref(url: string): string | undefined {
  try {
    const u = new URL(url);
    return u.protocol === "http:" || u.protocol === "https:" ? u.href : undefined;
  } catch {
    return undefined;
  }
}
