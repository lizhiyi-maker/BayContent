"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { qk } from "@/lib/query-keys";

export function useArtifacts(jobId: string | undefined, scope: "job" | "product" = "job") {
  return useQuery({
    queryKey: [...qk.artifacts(jobId ?? "none"), scope],
    queryFn: () => api.getArtifacts(jobId!, scope),
    enabled: jobId !== undefined,
  });
}
