"use client";
import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { cn } from "@/lib/utils";

export interface TabItem<T extends string> {
  value: T;
  label: ReactNode;
  /** 给读屏用的纯文本名称（label 里有徽标时必填，否则名称会读出徽标内容之外的杂项） */
  name?: string;
}

/**
 * 页签（WAI-ARIA tabs 模式）：浅色轨道 + 白色胶囊当前态（参照图的分段控件）。
 * 键盘：← → 切换，Home / End 跳首尾；只有当前页签在 Tab 顺序里（roving tabindex）。
 * 面板由调用方渲染，需要 role="tabpanel"、id={panelId}、aria-labelledby={tabId(value)}。
 */
export function tabId(idPrefix: string, value: string) {
  return `${idPrefix}-tab-${value}`;
}

export function Tabs<T extends string>({
  label,
  idPrefix,
  panelId,
  value,
  items,
  onChange,
  className,
}: {
  label: string;
  idPrefix: string;
  panelId: string;
  value: T;
  items: TabItem<T>[];
  onChange: (v: T) => void;
  className?: string;
}) {
  const refs = useRef<Map<T, HTMLButtonElement>>(new Map());

  function onKeyDown(e: KeyboardEvent) {
    const i = items.findIndex((x) => x.value === value);
    let next = -1;
    if (e.key === "ArrowRight") next = (i + 1) % items.length;
    else if (e.key === "ArrowLeft") next = (i - 1 + items.length) % items.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = items.length - 1;
    if (next < 0) return;
    e.preventDefault();
    const v = items[next].value;
    onChange(v);
    refs.current.get(v)?.focus();
  }

  return (
    <div
      role="tablist"
      aria-label={label}
      onKeyDown={onKeyDown}
      className={cn("inline-flex flex-wrap items-center gap-1 rounded-full bg-surface p-1", className)}
    >
      {items.map((it) => {
        const on = it.value === value;
        return (
          <button
            key={it.value}
            ref={(el) => {
              if (el) refs.current.set(it.value, el);
              else refs.current.delete(it.value);
            }}
            id={tabId(idPrefix, it.value)}
            role="tab"
            type="button"
            aria-selected={on}
            aria-controls={panelId}
            aria-label={it.name}
            tabIndex={on ? 0 : -1}
            onClick={() => onChange(it.value)}
            className={cn(
              "flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[13px] whitespace-nowrap transition-colors",
              on
                ? "bg-card font-medium text-foreground shadow-[0_1px_2px_rgba(16,32,64,0.1)]"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {it.label}
          </button>
        );
      })}
    </div>
  );
}

