import { CheckCircle2, CircleDashed, HelpCircle, Loader2, OctagonX } from "lucide-react";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { PlatformIcon } from "@/components/common/PlatformIcon";
import { ApiError } from "@/lib/http";
import { NODE_STATUS_LABELS, nodeLabel } from "@/lib/labels";
import { labelOf, nodeTarget } from "@/lib/matrix";
import type { Job, JobNode, NodeStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

const ICON: Record<NodeStatus, React.ReactNode> = {
  pending: <CircleDashed className="size-4 text-muted-foreground" aria-hidden />,
  running: <Loader2 className="size-4 animate-spin text-primary motion-reduce:animate-none" aria-hidden />,
  done: <CheckCircle2 className="size-4 text-primary" aria-hidden />,
  failed: <OctagonX className="size-4 text-sev-block" aria-hidden />,
  needs_input: <HelpCircle className="size-4 text-sev-warn" aria-hidden />,
};

function NodeRow({ node }: { node: JobNode }) {
  return (
    <li className="flex items-center gap-2.5 py-1">
      {ICON[node.status]}
      <span className={cn(node.status === "pending" && "text-muted-foreground")}>{nodeLabel(node.name)}</span>
      {/* 状态同时有图标和文字，不只靠颜色 */}
      <span className="ml-auto text-xs text-muted-foreground">{NODE_STATUS_LABELS[node.status]}</span>
    </li>
  );
}

/**
 * 任务进度主体（纯展示）：按 target 分组，每组是一串节点，节点名用中文（03 第 5.2 节）。
 * 抽屉和工作台里的过期横幅共用它。
 * 失败节点只显示错误；「重试」按钮需要节点重试接口，01 没有，见 03 第 7 节第 20 条，所以不渲染一个点了没反应的按钮。
 */
export function JobProgress({ job }: { job: Job }) {
  return (
    <div className="space-y-6">
      {job.targets.map((t) => {
        const nodes = job.nodes.filter((n) => n.target === nodeTarget(t));
        const done = nodes.filter((n) => n.status === "done").length;
        return (
          <section key={nodeTarget(t)} aria-label={labelOf(t)}>
            <h3 className="mb-1 flex items-baseline justify-between text-sm font-medium">
              <span className="flex items-center gap-1.5">
                <PlatformIcon platform={t.platform} />
                {labelOf(t)}
              </span>
              <span className="num text-xs font-normal text-muted-foreground">
                {done}/{nodes.length}
              </span>
            </h3>
            <ul className="divide-y divide-border">
              {nodes.map((n) => (
                <NodeRow key={n.name} node={n} />
              ))}
            </ul>
            {nodes
              .filter((n) => n.error)
              .map((n) => (
                <div key={`e-${n.name}`} className="mt-2">
                  <ErrorNotice error={new ApiError(0, n.error!.code, n.error!.message, n.error!.action)} />
                </div>
              ))}
          </section>
        );
      })}
    </div>
  );
}
