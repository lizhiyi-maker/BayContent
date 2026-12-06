import type { Job, JobStatus } from "./types";

/** 轮询终止：不再是 queued / running（01 第 6 节「轮询」） */
export const isTerminal = (s: JobStatus | undefined): boolean =>
  s !== undefined && s !== "queued" && s !== "running";

/** 工作台和审核页用「最近一个已产出文案的内容任务」；还在跑的不算（产物还没出来） */
export function pickContentJob(jobs: Job[] | undefined): Job | undefined {
  return jobs?.find(
    (j) =>
      j.kind === "content" &&
      (j.status === "needs_review" || j.status === "approved" || j.status === "exported"),
  );
}
