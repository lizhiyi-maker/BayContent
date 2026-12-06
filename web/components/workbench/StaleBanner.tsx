"use client";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Clock } from "lucide-react";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { JobProgressPanel } from "@/components/job/JobProgressPanel";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { factFieldLabel } from "@/lib/labels";
import { contentIdempotencyKey } from "@/lib/matrix";
import { qk } from "@/lib/query-keys";
import type { Fact, Target } from "@/lib/types";

/**
 * 过期横幅：事实变更后，相关内容已过期。
 * 「重新生成受影响内容」复用 POST /jobs，只传受影响的 targets（03 第 7 节 GAP-3，待 B 确认）。
 */
export function StaleBanner({
  productId,
  productVersion,
  changed,
  staleTargets,
}: {
  productId: string;
  productVersion: number;
  changed: Fact[];
  staleTargets: Target[];
}) {
  const qc = useQueryClient();
  const [jobId, setJobId] = useState<string | null>(null);
  const regen = useMutation({
    mutationFn: () =>
      api.createJob({
        product_id: productId,
        product_version: productVersion,
        kind: "content",
        targets: staleTargets,
        idempotency_key: contentIdempotencyKey(productId, productVersion, staleTargets),
      }),
    onSuccess: (r) => {
      setJobId(r.job_id);
      qc.invalidateQueries({ queryKey: qk.product(productId) });
    },
  });

  return (
    <section role="status" className="space-y-2 rounded-xl bg-stale-bg p-3 text-stale">
      <div className="flex items-start gap-2">
        <Clock className="mt-0.5 size-4 shrink-0" aria-hidden />
        <div className="min-w-0 flex-1">
          <p className="font-medium">事实已变更，以下内容已过期</p>
          <p className="text-xs">
            已变更：
            {changed.length > 0
              ? changed
                  .map((f) => `${factFieldLabel(f.field)} 现为 ${f.value}${f.unit ? ` ${f.unit}` : ""}`)
                  .join("；")
              : "—"}
            。旧的审批已作废。
          </p>
        </div>
        <Button size="sm" variant="outline" onClick={() => regen.mutate()} disabled={regen.isPending || jobId !== null}>
          重新生成受影响内容
        </Button>
      </div>
      {regen.error && <ErrorNotice error={regen.error} />}
      {jobId && <JobProgressPanel jobId={jobId} productId={productId} />}
    </section>
  );
}
