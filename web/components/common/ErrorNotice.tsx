"use client";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ERROR_ACTIONS } from "@/lib/labels";
import { isApiError } from "@/lib/http";

export interface ErrorActionHandlers {
  "goto-confirm"?: () => void;
  retry?: () => void;
  reseed?: () => void;
  regenerate?: () => void;
  "open-risks"?: () => void;
}

/**
 * 所有页面的错误统一用它：message 原样显示，action 按钮由前端按 code 提供（03 第 5.6 节）。
 * 没有对应 handler 的 action 不渲染按钮，而不是渲染一个点了没反应的按钮。
 */
export function ErrorNotice({
  error,
  handlers,
}: {
  error: unknown;
  handlers?: ErrorActionHandlers;
}) {
  const code = isApiError(error) ? error.code : "UNKNOWN";
  const message = error instanceof Error ? error.message : "出了点问题，请重试";
  const spec = ERROR_ACTIONS[code];
  const run = spec ? handlers?.[spec.kind] : undefined;
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-xl bg-sev-block-bg px-3.5 py-3 text-sev-block"
    >
      <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">{message}</p>
        <p className="num text-xs opacity-80">错误码 {code}</p>
      </div>
      {spec && run && (
        <Button size="sm" variant="outline" onClick={run}>
          {spec.label}
        </Button>
      )}
    </div>
  );
}
