"use client";
import Link from "next/link";
import { JobStatusBadge } from "@/components/common/badges";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { buttonVariants } from "@/components/ui/button";
import { useTrackedJob } from "@/hooks/useTrackedJob";
import { JobProgress } from "./JobProgress";
import { RetryJobButton } from "./RetryJobButton";

/**
 * 内联进度面板：给不需要抽屉的地方用（工作台的过期横幅）。
 * 确认页用 JobDrawer。
 */
export function JobProgressPanel({ jobId, productId }: { jobId: string; productId: string }) {
  const { data: job, error } = useTrackedJob(jobId, productId);
  if (error) return <ErrorNotice error={error} />;
  if (!job) return <p className="text-muted-foreground">正在连接任务…</p>;

  return (
    <section aria-label="生成进度" className="space-y-4 rounded-xl border border-border bg-card p-4 text-foreground">
      <header className="flex items-center gap-2">
        <h3 className="mr-auto font-medium">生成进度</h3>
        <span className="num text-xs text-muted-foreground">{job.job_id}</span>
        <JobStatusBadge status={job.status} />
      </header>
      <JobProgress job={job} />
      {job.status === "failed" && <RetryJobButton jobId={job.job_id} />}
      {(job.status === "needs_review" || job.status === "approved") && (
        <Link href={`/products/${productId}/workbench`} className={buttonVariants()}>
          进入工作台
        </Link>
      )}
    </section>
  );
}
