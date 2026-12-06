"use client";
import Link from "next/link";
import { Dialog } from "@base-ui/react/dialog";
import { ArrowRight, X } from "lucide-react";
import { JobStatusBadge } from "@/components/common/badges";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { Button, buttonVariants } from "@/components/ui/button";
import { useTrackedJob } from "@/hooks/useTrackedJob";
import { isTerminal } from "@/lib/jobs";
import { JOB_STATUS_LABELS } from "@/lib/labels";
import { JobProgress } from "./JobProgress";
import { RetryJobButton } from "./RetryJobButton";

/**
 * 任务进度：右侧抽屉（03 第 5.2 节）。
 * - 轮询放在这个外层组件里：关掉抽屉任务照样跟踪，结束时照样刷新数据；
 *   轮询只重渲染这个组件，不会带动确认页。
 * - 抽屉外保留一行状态：关了也知道任务还在不在跑，随时可以打开。
 * - 三种方式关闭：关闭按钮、Esc、点遮罩（base-ui Dialog 自带焦点陷阱，并在关闭后把焦点还给触发处）。
 * - 动效：滑入 200ms ease-out，滑出 150ms（约 75%）；prefers-reduced-motion 时由 globals.css 统一压到 0。
 */
export function JobDrawer({
  jobId,
  productId,
  open,
  onOpenChange,
  onGoConfirm,
}: {
  jobId: string;
  productId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** needs_input 时，引导回事实表 */
  onGoConfirm: () => void;
}) {
  const { data: job, error } = useTrackedJob(jobId, productId);
  const status = job?.status;
  const running = status !== undefined && !isTerminal(status);

  return (
    <>
      <p className="flex flex-wrap items-center gap-x-2 text-sm text-muted-foreground" aria-live="polite">
        <span className="num">{jobId}</span>
        <span aria-hidden>·</span>
        <span>{status ? JOB_STATUS_LABELS[status] : "连接中"}</span>
        <button
          type="button"
          onClick={() => onOpenChange(true)}
          className="text-primary underline underline-offset-2"
        >
          查看进度
        </button>
      </p>

      <Dialog.Root open={open} onOpenChange={onOpenChange}>
        <Dialog.Portal>
          <Dialog.Backdrop className="fixed inset-0 z-40 bg-foreground/20 transition-opacity duration-200 data-[ending-style]:opacity-0 data-[starting-style]:opacity-0 data-[ending-style]:duration-150" />
          <Dialog.Popup
            aria-label="生成进度"
            className="fixed inset-y-0 right-0 z-50 flex w-[440px] max-w-full flex-col border-l border-border bg-background shadow-[0_0_32px_rgba(31,35,40,0.12)] outline-none transition-transform duration-200 ease-out data-[ending-style]:translate-x-full data-[starting-style]:translate-x-full data-[ending-style]:duration-150"
          >
            <header className="flex items-center gap-3 border-b border-border px-5 py-4">
              <Dialog.Title className="mr-auto text-base font-medium">生成进度</Dialog.Title>
              {job && <JobStatusBadge status={job.status} />}
              <Dialog.Close
                aria-label="关闭进度面板"
                className="-mr-2 rounded-md p-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
              >
                <X className="size-4" aria-hidden />
              </Dialog.Close>
            </header>

            <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
              {error ? (
                <ErrorNotice error={error} />
              ) : !job ? (
                <p className="text-muted-foreground">正在连接任务…</p>
              ) : (
                <>
                  <Dialog.Description className="mb-5 text-sm text-muted-foreground">
                    <span className="num">{job.job_id}</span>
                    {running ? " · 可以关闭这个面板，任务会继续运行。" : null}
                  </Dialog.Description>
                  <JobProgress job={job} />
                </>
              )}
            </div>

            {job && !running && (
              <footer className="space-y-3 border-t border-border px-5 py-4">
                {(job.status === "needs_review" || job.status === "approved" || job.status === "exported") && (
                  <Link
                    href={`/products/${productId}/workbench`}
                    className={buttonVariants({ size: "lg", className: "h-10 w-full" })}
                  >
                    进入工作台
                    <ArrowRight data-icon="inline-end" aria-hidden />
                  </Link>
                )}
                {job.status === "needs_input" && (
                  <>
                    <p className="text-sm">缺少必要的事实，或事实之间有冲突。补充并确认后再重新生成。</p>
                    <Button size="lg" className="h-10 w-full" onClick={onGoConfirm}>
                      去确认事实
                    </Button>
                  </>
                )}
                {job.status === "failed" && <RetryJobButton jobId={job.job_id} />}
                {(job.status === "failed" || job.status === "cancelled") && (
                  <p className="text-sm text-sev-block">任务没有完成。可以关闭面板，修改后重新生成。</p>
                )}
              </footer>
            )}
          </Dialog.Popup>
        </Dialog.Portal>
      </Dialog.Root>
    </>
  );
}
