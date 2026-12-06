"use client";
import { AlertCircle } from "lucide-react";
import { PlatformIcon } from "@/components/common/PlatformIcon";
import { SUPPORT_MATRIX, targetKey } from "@/lib/matrix";

/**
 * 目标市场：由支持矩阵生成，不存在自由组合（03 第 5.2 节）。
 * 3 个选项用纵向复选行（forms.md：2–5 项不用下拉也不横排），原生 checkbox，键盘与读屏开箱即用。
 */
export function TargetPicker({
  value,
  onChange,
  error,
}: {
  value: string[];
  onChange: (keys: string[]) => void;
  error?: string;
}) {
  return (
    <fieldset aria-describedby={error ? "targets-error" : undefined}>
      <legend className="mb-2 text-xs font-medium text-muted-foreground">目标市场</legend>
      <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface/50">
        {SUPPORT_MATRIX.map((e) => {
          const key = targetKey(e);
          const on = value.includes(key);
          return (
            <li key={key}>
              <label className="flex cursor-pointer items-start gap-3 bg-card px-3.5 py-3 transition-colors hover:bg-brand-soft/60 has-[:focus-visible]:bg-brand-soft/60">
                <input
                  type="checkbox"
                  checked={on}
                  onChange={() => onChange(on ? value.filter((k) => k !== key) : [...value, key])}
                  className="mt-0.5 size-4 shrink-0 accent-[#2563EB]"
                />
                <span className="min-w-0 flex-1">
                  <span className="flex items-baseline gap-2">
                    <span className="flex items-center gap-1.5 font-medium">
                      <PlatformIcon platform={e.platform} />
                      {e.label}
                    </span>
                    <span className="num text-xs text-muted-foreground">{e.locale}</span>
                    {e.priority === "P1" && <span className="text-xs text-muted-foreground">P1，时间不够先砍</span>}
                  </span>
                  <span className="block text-xs text-muted-foreground">
                    {e.contentKind === "listing" ? "标题、五点卖点、描述、关键词" : "短视频脚本、场景图"}
                  </span>
                </span>
              </label>
            </li>
          );
        })}
      </ul>
      {error && (
        <p id="targets-error" role="alert" className="mt-1.5 flex items-center gap-1 text-xs text-sev-block">
          <AlertCircle className="size-3.5" aria-hidden />
          {error}
        </p>
      )}
    </fieldset>
  );
}
