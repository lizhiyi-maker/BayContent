"use client";
import { useId } from "react";
import { Button } from "@/components/ui/button";
import type { ContentDraft } from "@/lib/types";

/** 阻断数大于 0 时禁用，并写明原因（不只靠 hover，原因直接显示在按钮旁） */
export function ApproveButton({
  artifact,
  blockCount,
  pending,
  onApprove,
}: {
  artifact: ContentDraft;
  blockCount: number;
  pending: boolean;
  onApprove: () => void;
}) {
  const reasonId = useId();
  const approved = artifact.status === "approved" || artifact.status === "exported";
  const reason =
    artifact.status === "stale"
      ? "事实已变更，内容已过期，请先重新生成"
      : blockCount > 0
        ? `还有 ${blockCount} 个阻断问题未解决`
        : null;

  return (
    <div className="space-y-1">
      <Button
        size="sm"
        onClick={onApprove}
        disabled={approved || reason !== null || pending}
        aria-describedby={reason ? reasonId : undefined}
        title={reason ?? undefined}
      >
        {pending ? "审批中…" : approved ? "已批准" : `审批 v${artifact.version}`}
      </Button>
      {reason && (
        <p id={reasonId} className="text-xs text-sev-block">
          {reason}
        </p>
      )}
    </div>
  );
}
