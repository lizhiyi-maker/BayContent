import { cn } from "@/lib/utils";
import type { ReactNode } from "react";

/** 语义色徽标。状态不能只靠颜色：每个徽标都带文字，必要时再加图标。 */
const TONES = {
  block: "bg-sev-block-bg text-sev-block",
  warn: "bg-sev-warn-bg text-sev-warn",
  info: "bg-sev-info-bg text-sev-info",
  pass: "bg-sev-pass-bg text-sev-pass",
  stale: "bg-stale-bg text-stale",
  extracted: "bg-ver-extracted-bg text-ver-extracted",
  confirmed: "bg-ver-confirmed-bg text-ver-confirmed",
  conflict: "bg-ver-conflict-bg text-ver-conflict",
  /** 缺失：虚线框 */
  missing: "border border-dashed border-input text-muted-foreground",
  /** 中性描边：预生成 / 缓存 */
  outline: "border border-pregen/40 text-pregen",
  neutral: "bg-muted text-muted-foreground",
  brand: "bg-brand-soft text-accent-foreground",
} as const;

export type PillTone = keyof typeof TONES;

export function Pill({
  tone,
  children,
  icon,
  className,
}: {
  tone: PillTone;
  children: ReactNode;
  icon?: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-full px-2 text-xs font-medium [&_svg]:size-3",
        TONES[tone],
        className,
      )}
    >
      {icon}
      {children}
    </span>
  );
}
