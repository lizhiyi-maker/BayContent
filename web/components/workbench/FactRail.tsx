import { Check, Image as ImageIcon, ListChecks } from "lucide-react";
import { VerificationBadge } from "@/components/common/badges";
import { factFieldLabel } from "@/lib/labels";
import type { Fact, OriginalImage } from "@/lib/types";

const show = (f: Fact) =>
  f.value === null || f.value === ""
    ? "—"
    : typeof f.value === "boolean"
      ? f.value
        ? "是"
        : "否"
      : `${f.value}${f.unit ? ` ${f.unit}` : ""}`;

/**
 * 左栏：事实列表 + 原图缩略。Part 5 在这里加「点击事实 ↔ 高亮文案片段」的双向定位。
 * 已确认的事实只显示一个绿底对勾（安静），需要关注的（待确认、冲突、缺失）才显示带文字的状态。
 * 行 hover 时左侧亮起渐变光条，缩略图 hover 轻微放大。
 */
export function FactRail({ facts, originals }: { facts: Fact[]; originals: OriginalImage[] }) {
  return (
    <aside aria-label="事实与原图" className="space-y-6">
      <section aria-labelledby="rail-facts-h">
        <div className="mb-1.5 flex items-center gap-2">
          <span className="head-chip" aria-hidden>
            <ListChecks className="size-3.5" />
          </span>
          <h2 id="rail-facts-h" className="text-sm font-medium">
            事实
          </h2>
        </div>
        <ul>
          {facts.map((f) => (
            <li
              key={f.fact_id}
              id={`rail-${f.fact_id}`}
              className="rail-item -mx-2 flex items-center justify-between gap-3 rounded-md border-b border-border px-2 py-2 last:border-0 hover:bg-surface/70"
            >
              <span className="min-w-0">
                <span className="block truncate">{factFieldLabel(f.field)}</span>
                <span className="num block truncate text-xs text-muted-foreground">{show(f)}</span>
              </span>
              {f.verification === "seller_confirmed" ? (
                <span
                  className="flex size-5 shrink-0 items-center justify-center rounded-full bg-ver-confirmed-bg text-ver-confirmed"
                  role="img"
                  aria-label="已确认"
                >
                  <Check className="size-3" aria-hidden />
                </span>
              ) : (
                <VerificationBadge verification={f.verification} />
              )}
            </li>
          ))}
        </ul>
      </section>

      {originals.length > 0 && (
        <section aria-labelledby="rail-orig-h">
          <div className="mb-2 flex items-center gap-2">
            <span className="head-chip kpi-violet" aria-hidden>
              <ImageIcon className="size-3.5" />
            </span>
            <h2 id="rail-orig-h" className="text-sm font-medium">
              原图
            </h2>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {originals.map((o) => (
              <span
                key={o.source_image_id}
                className="block overflow-hidden rounded-lg border border-border shadow-[0_4px_12px_-8px_rgba(16,32,64,0.4)]"
              >
                {/* eslint-disable-next-line @next/next/no-img-element -- 签名 URL / data URI；Part 6 改为 next/image */}
                <img
                  src={o.url}
                  alt={`实拍图 ${o.source_image_id}`}
                  className="aspect-square w-full object-cover transition-transform duration-300 hover:scale-105"
                />
              </span>
            ))}
          </div>
        </section>
      )}
    </aside>
  );
}