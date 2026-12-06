import { Pill } from "@/components/common/Pill";
import type { StrategyNote } from "@/lib/types";

const BASIS: Record<string, string> = {
  market_convention: "市场惯例",
  insight: "知乎洞察",
};

/** 策略依据：按字段列出。Part 5 改成可折叠，并让 ref 打开洞察抽屉。 */
export function StrategyNotes({ notes }: { notes: StrategyNote[] }) {
  if (notes.length === 0) return null;
  return (
    <section aria-labelledby="notes-h" className="pt-2">
      <h3 id="notes-h" className="mb-1 text-sm font-medium">
        策略依据
      </h3>
      <ul>
        {notes.map((n, i) => (
          <li key={i} className="flex flex-wrap items-baseline gap-x-2 gap-y-1 border-b border-border py-2">
            <span className="num w-20 shrink-0 text-xs text-muted-foreground">{n.field}</span>
            <Pill tone={n.basis === "insight" ? "info" : "neutral"}>{BASIS[n.basis] ?? n.basis}</Pill>
            <span className="min-w-0 flex-1">{n.note}</span>
            {n.ref && <span className="num text-xs text-muted-foreground">{n.ref}</span>}
          </li>
        ))}
      </ul>
    </section>
  );
}
