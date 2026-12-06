"use client";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { downloadUrl } from "@/lib/download";
import type { ContentDraft, ExportFormat } from "@/lib/types";

// CSV 的按钮文字固定为「内容整理表 (CSV)」，不说可以直接导入平台
const FORMATS: { format: ExportFormat; label: string; ext: string }[] = [
  { format: "json", label: "JSON", ext: "json" },
  { format: "md", label: "Markdown", ext: "md" },
  { format: "csv", label: "内容整理表 (CSV)", ext: "csv" },
];

/** 单个产物导出：只有 approved 状态可以导出 */
export function ExportMenu({ artifact }: { artifact: ContentDraft }) {
  const [busy, setBusy] = useState<ExportFormat | null>(null);
  const ok = artifact.status === "approved" || artifact.status === "exported";

  async function run(format: ExportFormat, ext: string) {
    setBusy(format);
    try {
      const url = await api.exportArtifactUrl(artifact.artifact_id, format);
      downloadUrl(url, `${artifact.platform}-${artifact.market}-v${artifact.version}.${ext}`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "导出失败");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-1">
      <div className="flex flex-wrap gap-1.5">
        {FORMATS.map((f) => (
          <Button
            key={f.format}
            size="sm"
            variant="outline"
            disabled={!ok || busy !== null}
            onClick={() => run(f.format, f.ext)}
          >
            {f.label}
          </Button>
        ))}
      </div>
      {!ok && <p className="text-xs text-muted-foreground">批准后才能导出</p>}
    </div>
  );
}
