"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { isTerminal } from "@/lib/jobs";
import { qk } from "@/lib/query-keys";

/** 每 1.5 秒轮询一次，直到状态不再是 queued / running */
export function useJob(jobId: string | null) {
  return useQuery({
    queryKey: qk.job(jobId ?? "none"),
    queryFn: () => api.getJob(jobId!),
    enabled: jobId !== null,
    refetchInterval: (q) => (isTerminal(q.state.data?.status) ? false : 1500),
  });
}
