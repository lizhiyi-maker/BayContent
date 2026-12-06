import Link from "next/link";
import { CircleDashed } from "lucide-react";
import { factFieldLabel } from "@/lib/labels";
import type { Fact } from "@/lib/types";

/** verification=missing 的事实列成「待补充」清单，每项可直接跳到确认页对应的行（虚线框 = 缺失） */
export function MissingFieldsList({ productId, facts }: { productId: string; facts: Fact[] }) {
  const missing = facts.filter((f) => f.verification === "missing");
  if (missing.length === 0) return null;
  return (
    <section aria-labelledby="missing-h" className="rounded-xl border border-dashed border-input bg-surface/60 px-4 py-3">
      <h3 id="missing-h" className="flex items-center gap-1.5 font-medium">
        <CircleDashed className="size-4 text-muted-foreground" aria-hidden />
        待补充
        <span className="num text-muted-foreground">{missing.length}</span>
      </h3>
      <p className="mt-1 text-xs text-muted-foreground">
        资料里没有找到这些依据。可以补充资料，或到确认页手动填写；缺少依据的卖点无法通过检查。
      </p>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
        {missing.map((f) => (
          <li key={f.fact_id}>
            <Link
              href={`/products/${productId}/confirm#${f.fact_id}`}
              className="text-primary underline underline-offset-2"
            >
              {factFieldLabel(f.field)}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
