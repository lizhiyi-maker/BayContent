"use client";
import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import {
  ArrowRight,
  Check,
  FileUp,
  LayoutPanelLeft,
  ListChecks,
  PackageCheck,
  Ship,
  Sparkles,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useArtifacts } from "@/hooks/useArtifacts";
import { useProduct } from "@/hooks/useProduct";
import { DEMO_PRODUCT_ID } from "@/lib/demo";
import { pickContentJob } from "@/lib/jobs";
import { cn } from "@/lib/utils";

interface Step {
  key: "new" | "confirm" | "workbench" | "review";
  label: string;
  icon: LucideIcon;
  hint: string;
  href: (id: string) => string;
}

const STEPS: Step[] = [
  { key: "new", label: "录入", icon: FileUp, hint: "上传资料", href: () => "/products/new" },
  { key: "confirm", label: "确认", icon: ListChecks, hint: "逐条核对事实", href: (id) => `/products/${id}/confirm` },
  { key: "workbench", label: "工作台", icon: LayoutPanelLeft, hint: "改文案、选图片", href: (id) => `/products/${id}/workbench` },
  { key: "review", label: "审核导出", icon: PackageCheck, hint: "审批与打包", href: (id) => `/products/${id}/review` },
];

/**
 * 左侧导航：品牌、4 步流程、底部提示卡。
 * 当前态 = 浅蓝胶囊底 + 蓝色图标与文字（参照图的侧栏）；已完成的步骤右侧显示对勾。
 * 没满足前置条件的步骤仍然可以点击，但会写明原因（03 第 5.0 节）。
 */
export function StepNav() {
  const params = useParams<{ id?: string }>();
  const pathname = usePathname();
  const id = params.id ?? DEMO_PRODUCT_ID;

  const product = useProduct(id);
  const job = pickContentJob(product.data?.latest_jobs);
  const artifacts = useArtifacts(job?.job_id);
  const list = artifacts.data?.artifacts ?? [];
  const version = product.data?.product.product_version;

  const done: Record<Step["key"], boolean> = {
    new: !!product.data,
    confirm: !!job,
    workbench: list.length > 0,
    review: list.length > 0 && list.every((a) => a.status === "approved"),
  };
  const reason: Partial<Record<Step["key"], string>> = {
    workbench: job ? undefined : "先在「确认」里生成内容",
    review: list.length > 0 ? undefined : "还没有可审核的内容",
  };

  return (
    <aside className="sticky top-0 hidden h-screen w-[236px] shrink-0 flex-col overflow-y-auto border-r border-border bg-card px-3.5 py-5 md:flex">
      <Link href="/" className="flex items-center gap-2.5 rounded-xl px-2 py-1">
        <span
          aria-hidden
          className="flex size-9 items-center justify-center rounded-xl text-white shadow-[0_6px_16px_-6px_rgba(47,107,255,0.8)]"
          style={{ backgroundImage: "linear-gradient(140deg, var(--p-grad-from), var(--p-grad-to))" }}
        >
          <Ship className="size-[18px]" />
        </span>
        <span className="min-w-0">
          <span className="block text-[15px] leading-5 font-semibold tracking-tight">湾品出海</span>
          <span className="block truncate text-[11px] leading-4 text-muted-foreground">BayContent 内容工作台</span>
        </span>
      </Link>

      <p className="mt-7 mb-2 px-2 text-[11px] font-medium tracking-wide text-muted-foreground">工作流程</p>
      <nav aria-label="流程步骤">
        <ol className="space-y-1">
          {STEPS.map((s, i) => {
            const href = s.href(id);
            const active = pathname === href;
            const Icon = s.icon;
            return (
              <li key={s.key}>
                <Link
                  href={href}
                  aria-current={active ? "step" : undefined}
                  className={cn(
                    "group flex items-center gap-2.5 rounded-xl px-2.5 py-2 transition-colors",
                    active
                      ? "grad-live bg-gradient-to-br from-[var(--p-grad-nav-from)] to-[var(--p-grad-nav-to)] text-white shadow-[0_10px_22px_-12px_rgba(37,99,235,0.9)]"
                      : "hover:bg-surface",
                  )}
                >
                  <span
                    className={cn(
                      "flex size-8 shrink-0 items-center justify-center rounded-lg transition-colors",
                      active
                        ? "bg-white/15 text-white"
                        : "bg-surface text-muted-foreground group-hover:text-foreground",
                    )}
                  >
                    <Icon className="size-4" aria-hidden />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span
                      className={cn(
                        "block truncate text-sm leading-5",
                        active ? "font-semibold text-white" : "text-foreground",
                      )}
                    >
                      {s.label}
                    </span>
                    <span
                      className={cn(
                        "block truncate text-[11px] leading-4",
                        active ? "text-white/75" : "text-muted-foreground",
                      )}
                    >
                      {reason[s.key] ?? s.hint}
                    </span>
                  </span>
                  {done[s.key] ? (
                    <span
                      className={cn(
                        "flex size-4 shrink-0 items-center justify-center rounded-full",
                        active ? "bg-white/25 text-white" : "bg-sev-pass-bg text-sev-pass",
                      )}
                      title="已完成"
                    >
                      <Check className="size-2.5" aria-hidden />
                      <span className="sr-only">已完成</span>
                    </span>
                  ) : (
                    <span
                      className={cn("num text-[11px]", active ? "text-white/70" : "text-muted-foreground")}
                    >
                      {i + 1}
                    </span>
                  )}
                </Link>
              </li>
            );
          })}
        </ol>
      </nav>

      <div className="mt-auto space-y-3 pt-6">
        <div
          className="grad-live sheen relative overflow-hidden rounded-2xl px-4 py-4 text-white"
          style={{ backgroundImage: "linear-gradient(150deg, var(--p-grad-from), var(--p-grad-to))" }}
        >
          <span aria-hidden className="absolute -right-8 -bottom-10 size-28 rounded-full bg-white/10" />
          <span aria-hidden className="absolute -right-1 top-5 size-12 rounded-full bg-white/10" />
          <Sparkles className="size-4 text-white/90" aria-hidden />
          <p className="mt-2 text-sm leading-5 font-semibold">把好商品，卖向全球</p>
          <p className="mt-1 text-[11px] leading-4 text-white/85">
            每一句卖点都有出处，每一处风险都有依据。
          </p>
          <p className="num mt-2 text-[11px] text-white/75">
            {version ? `商品版本 v${version}` : "等待录入商品"}
          </p>
          <Link
            href="/products/new"
            className="mt-3 inline-flex h-8 items-center gap-1.5 rounded-full bg-white px-3 text-xs font-semibold text-brand-deep transition-transform hover:-translate-y-px"
          >
            新建商品
            <ArrowRight className="size-3.5" aria-hidden />
          </Link>
        </div>
      </div>
    </aside>
  );
}
