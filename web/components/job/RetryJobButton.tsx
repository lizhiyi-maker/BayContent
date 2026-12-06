"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { Button } from "@/components/ui/button";
import { api, USE_MOCK } from "@/lib/api";
import { qk } from "@/lib/query-keys";

export function RetryJobButton({ jobId }: { jobId: string }) {
  const client = useQueryClient();
  const retry = useMutation({
    mutationFn: () => api.retryJob!(jobId),
    onSuccess: () => client.invalidateQueries({ queryKey: qk.job(jobId) }),
  });
  if (USE_MOCK) return null;

  return (
    <div className="space-y-2">
      <Button type="button" variant="outline" disabled={retry.isPending} onClick={() => retry.mutate()}>
        重试失败任务
      </Button>
      {retry.error && <ErrorNotice error={retry.error} />}
    </div>
  );
}
