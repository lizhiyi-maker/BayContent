import type { ContentDraft, Fact } from "./types";

/**
 * 哪些字段因为事实变更而过期：该字段的证据引用了「版本比产物更新」的事实。
 * 只靠已有字段推导（Fact.product_version、ContentDraft.product_version、claim_evidence）。
 * 变更前的旧值 01 没有提供，所以只能说「已变更」，不能说「24 → 26」（03 第 7 节 GAP-13）。
 */
export function staleInfo(artifact: ContentDraft, facts: Fact[]) {
  const changed = facts.filter((f) => f.product_version > artifact.product_version);
  const ids = new Set(changed.map((f) => f.fact_id));
  const fields = new Set<string>();
  for (const e of artifact.claim_evidence) {
    if (e.fact_ids.some((id) => ids.has(id))) fields.add(e.field);
  }
  return { changed, fields };
}
