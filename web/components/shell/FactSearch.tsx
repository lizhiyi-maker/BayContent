"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { useProduct } from "@/hooks/useProduct";
import { factFieldLabel } from "@/lib/labels";
import type { Fact } from "@/lib/types";
import { cn } from "@/lib/utils";

const show = (f: Fact) =>
  f.value === null || f.value === ""
    ? "—"
    : typeof f.value === "boolean"
      ? f.value
        ? "是"
        : "否"
      : `${f.value}${f.unit ? ` ${f.unit}` : ""}`;

/**
 * 顶栏搜索：只在已有商品的页面出现，检索的是当前商品的事实（字段名、数值、fact_id）。
 * 选中一条就跳到确认页并高亮那一行，不新造一个「搜了没结果」的假入口。
 */
export function FactSearch({ productId }: { productId: string }) {
  const router = useRouter();
  const { data } = useProduct(productId);
  const facts = useMemo(() => data?.facts ?? [], [data]);
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  const results = useMemo(() => {
    const k = q.trim().toLowerCase();
    if (!k) return [];
    return facts
      .filter((f) =>
        `${factFieldLabel(f.field)} ${show(f)} ${f.fact_id} ${f.source_id ?? ""}`.toLowerCase().includes(k),
      )
      .slice(0, 6);
  }, [q, facts]);

  useEffect(() => {
    function onDown(e: MouseEvent) {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, []);

  function go(f: Fact) {
    setOpen(false);
    setQ("");
    router.push(`/products/${productId}/confirm?focus=${encodeURIComponent(f.fact_id)}`);
  }

  return (
    <div ref={box} className="relative mr-auto hidden w-[300px] md:block lg:w-[380px] xl:w-[420px]">
      <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
      <input
        type="search"
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && results[0]) {
            e.preventDefault();
            go(results[0]);
          } else if (e.key === "Escape") {
            setOpen(false);
          }
        }}
        placeholder="搜索商品事实、字段或数值…"
        aria-label="搜索商品事实"
        className={cn(
          "h-10 w-full rounded-xl border border-border bg-surface pr-3.5 pl-10 text-sm text-foreground",
          "transition-colors placeholder:text-muted-foreground",
          "hover:border-brand/50 hover:bg-card focus-visible:border-ring focus-visible:bg-card focus-visible:outline-none",
        )}
      />

      {open && q.trim() !== "" && (
        <div className="absolute inset-x-0 top-12 z-40 overflow-hidden rounded-2xl border border-border bg-popover p-1.5 shadow-[0_16px_40px_-16px_rgba(16,32,64,0.35)]">
          {results.length === 0 ? (
            <p className="px-3 py-2.5 text-xs text-muted-foreground">没有匹配的事实，换个字段名或数值试试。</p>
          ) : (
            <ul>
              {results.map((f) => (
                <li key={f.fact_id}>
                  <button
                    type="button"
                    onClick={() => go(f)}
                    className="flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left transition-colors hover:bg-brand-soft"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm">{factFieldLabel(f.field)}</span>
                      <span className="num block truncate text-[11px] text-muted-foreground">{f.fact_id}</span>
                    </span>
                    <span className="num shrink-0 text-sm text-muted-foreground">{show(f)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
