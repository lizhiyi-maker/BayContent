import type { ReactNode } from "react";
import { AlertCircle } from "lucide-react";

/**
 * 表单字段外壳（forms.md）：标签在输入框上方，提示在输入框上方，错误在下方。
 * 错误同时有图标 + 文字 + 红色描边（描边由输入框自己的 aria-invalid 样式负责），不只靠颜色。
 * 输入框需要自己设置 id、aria-invalid，并用 `describedBy` 返回的 id 设置 aria-describedby。
 */
export function fieldIds(id: string) {
  return { hint: `${id}-hint`, error: `${id}-error` };
}

export function Field({
  id,
  label,
  hint,
  error,
  children,
}: {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  children: ReactNode;
}) {
  const ids = fieldIds(id);
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium">
        {label}
      </label>
      {hint && (
        <p id={ids.hint} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {children}
      {error && (
        <p id={ids.error} role="alert" className="flex items-start gap-1 text-xs text-sev-block">
          <AlertCircle className="mt-px size-3.5 shrink-0" aria-hidden />
          {error}
        </p>
      )}
    </div>
  );
}

/** 输入框的统一外观：10px 圆角、3:1 描边、聚焦时描边变强调色并带浅蓝光晕、aria-invalid 时变红 */
export const inputClass =
  "h-10 w-full rounded-[10px] border border-input bg-card px-3.5 text-sm outline-none transition-colors " +
  "placeholder:text-muted-foreground hover:border-brand/60 focus-visible:border-ring focus-visible:ring-4 focus-visible:ring-brand-soft " +
  "aria-[invalid=true]:border-sev-block aria-[invalid=true]:focus-visible:ring-sev-block-bg";
