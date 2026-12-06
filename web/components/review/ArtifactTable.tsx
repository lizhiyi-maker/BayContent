"use client";
import { StatusBadge } from "@/components/common/badges";
import { PlatformIcon } from "@/components/common/PlatformIcon";
import { labelOf } from "@/lib/matrix";
import type { CheckResult, ContentDraft } from "@/lib/types";
import { ApproveButton } from "./ApproveButton";
import { ExportMenu } from "./ExportMenu";

/** 产物表：每行是一个 target 的文案产物。「最近修改时间」01 没有对应字段，见 03 第 7 节 GAP-12。 */
export function ArtifactTable({
  artifacts,
  checks,
  onApprove,
  approvingId,
}: {
  artifacts: ContentDraft[];
  checks: CheckResult[];
  onApprove: (a: ContentDraft) => void;
  approvingId: string | null;
}) {
  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full min-w-[720px] border-collapse">
        <thead>
          <tr className="border-b border-border bg-muted text-left text-xs text-muted-foreground">
            <th className="px-3 py-1.5 font-medium">目标</th>
            <th className="px-3 py-1.5 font-medium">版本</th>
            <th className="px-3 py-1.5 font-medium">状态</th>
            <th className="px-3 py-1.5 text-right font-medium">阻断</th>
            <th className="px-3 py-1.5 text-right font-medium">警告</th>
            <th className="px-3 py-1.5 font-medium">审批</th>
            <th className="px-3 py-1.5 font-medium">导出</th>
          </tr>
        </thead>
        <tbody>
          {artifacts.map((a) => {
            const mine = checks.filter((c) => c.target_id === a.artifact_id);
            const block = mine.filter((c) => c.severity === "block").length;
            const warn = mine.filter((c) => c.severity === "warn").length;
            return (
              <tr key={a.artifact_id} className="border-b border-border align-top">
                <th scope="row" className="px-3 py-2.5 text-left font-medium">
                  <span className="flex items-center gap-1.5">
                    <PlatformIcon platform={a.platform} />
                    {labelOf(a)}
                  </span>
                  <span className="num block text-xs font-normal text-muted-foreground">{a.artifact_id}</span>
                </th>
                <td className="num px-3 py-2.5">v{a.version}</td>
                <td className="px-3 py-2.5">
                  <StatusBadge status={a.status} />
                </td>
                <td className="num px-3 py-2.5 text-right">{block}</td>
                <td className="num px-3 py-2.5 text-right">{warn}</td>
                <td className="px-3 py-2.5">
                  <ApproveButton
                    artifact={a}
                    blockCount={block}
                    pending={approvingId === a.artifact_id}
                    onApprove={() => onApprove(a)}
                  />
                </td>
                <td className="px-3 py-2.5">
                  <ExportMenu artifact={a} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
