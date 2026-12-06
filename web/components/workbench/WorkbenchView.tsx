"use client";
import { useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { PregenBadge, StatusBadge } from "@/components/common/badges";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { PlatformIcon } from "@/components/common/PlatformIcon";
import { PageSkeleton, Skeleton } from "@/components/common/Skeletons";
import { Tabs, tabId } from "@/components/common/Tabs";
import { ImageTab } from "@/components/images/ImageTab";
import { useArtifacts } from "@/hooks/useArtifacts";
import { useDemoMode } from "@/hooks/useDemoMode";
import { useImages } from "@/hooks/useImages";
import { useProduct } from "@/hooks/useProduct";
import { api } from "@/lib/api";
import { pickContentJob } from "@/lib/jobs";
import { ARTIFACT_STATUS_LABELS } from "@/lib/labels";
import { labelOf, parseTargetKey, sameTarget, targetKey } from "@/lib/matrix";
import { qk } from "@/lib/query-keys";
import { staleInfo } from "@/lib/stale";
import type { ContentFields } from "@/lib/types";
import { ContentEditor } from "./ContentEditor";
import { FactRail } from "./FactRail";
import { HeroBanner } from "./HeroBanner";
import { RiskSidebar } from "./RiskSidebar";
import { StaleBanner } from "./StaleBanner";
import { StrategyNotes } from "./StrategyNotes";

type Tab = "copy" | "images";
const PANEL = "wb-panel";

function WorkbenchSkeleton() {
  return (
    <div className="grid gap-4 lg:grid-cols-[250px_minmax(0,1fr)_320px]" role="status" aria-label="加载中">
      <div className="card card-pad space-y-3">
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton key={i} className="h-9 w-full" />
        ))}
      </div>
      <div className="card card-pad space-y-3">
        <Skeleton className="h-6 w-64" />
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton key={i} className="h-12 w-full" />
        ))}
      </div>
      <div className="card card-pad space-y-3">
        <Skeleton className="h-6 w-24" />
        <Skeleton className="h-32 w-full" />
      </div>
    </div>
  );
}

/**
 * ③ 内容工作台（基础版）。三栏：事实 / 内容 / 风险。URL 参数 target 和 tab 决定当前视图，刷新后不丢失。
 * 两侧栏吸顶，中栏滚动时事实与风险始终在视野里。
 */
export function WorkbenchView({ productId }: { productId: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const sp = useSearchParams();
  const qc = useQueryClient();
  const [demo] = useDemoMode();

  const product = useProduct(productId);
  const job = pickContentJob(product.data?.latest_jobs);
  const art = useArtifacts(job?.job_id, "product");
  const images = useImages(productId); // 与 artifacts 并行，不串行等待

  const artifacts = art.data?.artifacts;
  const tab: Tab = sp.get("tab") === "images" ? "images" : "copy";
  const wanted = parseTargetKey(sp.get("target"));
  const current = artifacts?.find((a) => wanted && sameTarget(a, wanted)) ?? artifacts?.[0];

  function setParams(next: { target?: string; tab?: Tab }) {
    const p = new URLSearchParams(sp.toString());
    if (next.target) p.set("target", next.target);
    if (next.tab) p.set("tab", next.tab);
    router.replace(`${pathname}?${p.toString()}`, { scroll: false });
  }

  const revise = useMutation({
    mutationFn: (fields: ContentFields) => api.createRevision(current!.artifact_id, fields),
    // 03 第 6.2 节：revision → 失效 artifacts（返回新版本，checks 自动刷新）
    onSuccess: () => {
      if (job) qc.invalidateQueries({ queryKey: qk.artifacts(job.job_id) });
      toast.success("已保存为新版本");
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : "保存失败，已保留你的修改"),
  });

  const stale = useMemo(
    () => (current && product.data ? staleInfo(current, product.data.facts) : null),
    [current, product.data],
  );
  const checks = useMemo(
    () => art.data?.checks.filter((c) => c.target_id === current?.artifact_id) ?? [],
    [art.data, current],
  );
  const pregenIds = useMemo(
    // 演示模式下，种子任务（job-9）里的候选图是预生成的
    () => new Set(demo ? (images.data?.candidates ?? []).map((c) => c.image_id) : []),
    [demo, images.data],
  );

  if (product.isPending) return <WorkbenchSkeleton />;
  if (product.error) return <ErrorNotice error={product.error} />;
  if (!job) {
    return (
      <EmptyState
        title="还没有生成内容"
        hint="先到「确认」页确认事实、选择目标市场，然后点「生成多语言内容」。"
      />
    );
  }
  if (art.isPending) return <WorkbenchSkeleton />;
  if (art.error) return <ErrorNotice error={art.error} />;
  if (!current) return <EmptyState title="这个任务没有产出文案" />;

  const staleArtifacts = artifacts!.filter((a) => a.status === "stale");
  const blockCount = (art.data?.checks ?? []).filter((c) => c.severity === "block").length;

  return (
    <div className="anim-page space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="page-title">内容工作台</h1>
            {demo && job.job_id === "job-9" && <PregenBadge />}
            {(current.model === "local-fixture" || current.model.startsWith("offline-writer@")) && (
              <span className="rounded-full bg-card px-3 py-1 text-xs text-muted-foreground">本地模板文案</span>
            )}
            <span className="rounded-full bg-card px-3 py-1 text-[11px] text-muted-foreground shadow-[0_1px_2px_rgba(16,32,64,0.04)]">
              第 3 步 / 共 4 步
            </span>
          </div>
          <p className="num page-sub">
            任务 {job.job_id} · 当前商品版本 v{product.data.product.product_version}
          </p>
        </div>
      </header>

      <HeroBanner
        productName={product.data.product.name}
        productVersion={product.data.product.product_version}
        markets={artifacts!.length}
        blocks={blockCount}
        reviewHref={`/products/${productId}/review`}
      />

      <div className="grid gap-4 lg:grid-cols-[250px_minmax(0,1fr)_320px] min-[1500px]:grid-cols-[270px_minmax(0,1fr)_340px]">
        <div className="lg:sticky lg:top-24 lg:max-h-[calc(100vh-7rem)] lg:self-start lg:overflow-y-auto">
          <div className="card card-pad">
            <FactRail facts={product.data.facts} originals={product.data.images} />
          </div>
        </div>

        <section aria-label="内容" className="card min-w-0 self-start overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-3 py-2.5">
            <Tabs
              label="目标市场"
              idPrefix="wb-target"
              panelId={PANEL}
              value={targetKey(current)}
              onChange={(k) => setParams({ target: k })}
              items={artifacts!.map((a) => ({
                value: targetKey(a),
                name: `${labelOf(a)}，${ARTIFACT_STATUS_LABELS[a.status]}`,
                label: (
                  <>
                    <PlatformIcon platform={a.platform} />
                    {labelOf(a)}
                    <StatusBadge status={a.status} />
                  </>
                ),
              }))}
            />
            <Tabs
              label="内容类型"
              idPrefix="wb-type"
              panelId={PANEL}
              value={tab}
              onChange={(t) => setParams({ tab: t })}
              items={[
                { value: "copy", label: "文案" },
                { value: "images", label: "图片" },
              ]}
            />
          </div>

          <div className="space-y-4 p-4 lg:p-5">
            {staleArtifacts.length > 0 && (
              <StaleBanner
                productId={productId}
                productVersion={product.data.product.product_version}
                changed={stale?.changed ?? []}
                staleTargets={staleArtifacts.map(({ platform, market }) => ({ platform, market }))}
              />
            )}

            <div
              key={`${tab}:${targetKey(current)}`}
              role="tabpanel"
              id={PANEL}
              aria-labelledby={tabId("wb-type", tab)}
              className="anim-fade space-y-4"
            >
              {tab === "copy" ? (
                <>
                  <p className="num text-[11px] text-muted-foreground">
                    版本 v{current.version} · 基于商品版本 v{current.product_version}
                  </p>
                  <ContentEditor
                    // 切换目标或保存出新版本后重建，编辑态回到最新数据
                    key={`${current.artifact_id}:${current.version}`}
                    artifact={current}
                    staleFields={current.status === "stale" ? (stale?.fields ?? new Set()) : new Set()}
                    onSave={async (fields) => {
                      await revise.mutateAsync(fields);
                    }}
                  />
                  <StrategyNotes notes={current.strategy_notes} />
                </>
              ) : images.isPending ? (
                <PageSkeleton />
              ) : images.error ? (
                <ErrorNotice error={images.error} />
              ) : (
                <ImageTab
                  productId={productId}
                  productVersion={product.data.product.product_version}
                  market={current.market}
                  candidates={images.data.candidates}
                  pregenIds={pregenIds}
                />
              )}
            </div>
          </div>
        </section>

        <div className="lg:sticky lg:top-24 lg:max-h-[calc(100vh-7rem)] lg:self-start lg:overflow-y-auto">
          <div className="card card-pad">
            <RiskSidebar checks={checks} />
          </div>
        </div>
      </div>
    </div>
  );
}
