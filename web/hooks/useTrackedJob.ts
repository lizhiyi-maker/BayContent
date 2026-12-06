"use client";
import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { isTerminal } from "@/lib/jobs";
import { qk } from "@/lib/query-keys";
import { useJob } from "./useJob";

/**
 * 轮询任务，并在任务结束时刷新商品（latest_jobs）、产物和图片，工作台才能看到新内容。
 * 抽屉关闭时轮询也不能停，所以这个 hook 放在抽屉外层组件里，而不是抽屉内容里。
 */
export function useTrackedJob(jobId: string | null, productId: string) {
  const q = useJob(jobId);
  const qc = useQueryClient();
  const status = q.data?.status;

  useEffect(() => {
    if (!jobId || !isTerminal(status)) return;
    qc.invalidateQueries({ queryKey: qk.product(productId) });
    qc.invalidateQueries({ queryKey: qk.artifacts(jobId) });
    qc.invalidateQueries({ queryKey: qk.images(productId) });
  }, [status, qc, productId, jobId]);

  return q;
}
