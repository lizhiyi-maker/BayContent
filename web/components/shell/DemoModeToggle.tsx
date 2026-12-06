"use client";
import { useDemoMode } from "@/hooks/useDemoMode";
import { cn } from "@/lib/utils";

/** 演示模式开关：打开后，演示商品的预生成结果会带「预生成」标记（03 第 5.5 节） */
export function DemoModeToggle() {
  const [on, setOn] = useDemoMode();
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      onClick={() => setOn(!on)}
      className="inline-flex h-9 items-center gap-2 rounded-xl border border-transparent bg-surface px-3 text-xs font-medium transition-colors hover:border-border hover:bg-brand-soft"
    >
      <span
        className={cn(
          "relative h-4 w-7 rounded-full transition-colors",
          on ? "bg-primary" : "bg-border",
        )}
      >
        <span
          className={cn(
            "absolute top-0.5 size-3 rounded-full bg-white shadow-sm transition-all",
            on ? "left-3.5" : "left-0.5",
          )}
        />
      </span>
      演示模式
      <span className="sr-only">{on ? "已开启" : "已关闭"}</span>
    </button>
  );
}
