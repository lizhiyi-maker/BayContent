"use client";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ImageStatusBadge, PregenBadge } from "@/components/common/badges";
import { Pill } from "@/components/common/Pill";
import { EmptyState } from "@/components/common/EmptyState";
import { JobProgressPanel } from "@/components/job/JobProgressPanel";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { isApiError } from "@/lib/http";
import { IMAGE_KIND_LABELS } from "@/lib/labels";
import { qk } from "@/lib/query-keys";
import type { ImageCandidateView, ImageKind, Market } from "@/lib/types";
import { cn } from "@/lib/utils";

const KINDS: ImageKind[] = ["white_main", "scene", "infographic"];

function CandidateCard({
  c,
  pregen,
  onSelect,
  pending,
}: {
  c: ImageCandidateView;
  pregen: boolean;
  onSelect: () => void;
  pending: boolean;
}) {
  const f = c.fidelity;
  // blocked 或 passed=false：置灰，写明原因，选定按钮禁用
  const unusable = c.status === "blocked" || !f.passed || c.status === "stale";
  return (
    <article className={cn("group lift space-y-2 rounded-xl border border-border bg-card p-2.5", unusable && "bg-muted/60")}>
      {/* eslint-disable-next-line @next/next/no-img-element -- 签名 URL / data URI；Part 6 改为 next/image */}
      <img
        src={c.url}
        alt={`${IMAGE_KIND_LABELS[c.kind]} ${c.image_id}`}
        className={cn("aspect-square w-full rounded-lg border border-border object-cover transition-transform duration-300 group-hover:scale-[1.02]", unusable && "opacity-50 grayscale")}
      />
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="font-medium">{c.provider}</span>
        <ImageStatusBadge status={c.status} />
        {pregen && <PregenBadge />}
      </div>
      <dl className="num grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
        <dt>模型</dt>
        <dd>{c.model_version}</dd>
        <dt>耗时</dt>
        <dd>{(c.latency_ms / 1000).toFixed(1)} 秒</dd>
        <dt>成本</dt>
        <dd>${c.cost_usd.toFixed(2)}</dd>
        <dt>SSIM</dt>
        <dd>
          {f.ssim.toFixed(2)}（≥ {f.thresholds.ssim_min}）
        </dd>
        <dt>ΔE</dt>
        <dd>
          {f.delta_e.toFixed(1)}（≤ {f.thresholds.delta_e_max}）
        </dd>
      </dl>
      <Pill tone={f.passed ? "pass" : "block"}>{f.passed ? "保真通过" : "保真未通过"}</Pill>
      {f.vlm_findings.length > 0 && (
        <ul className="space-y-0.5 text-xs text-sev-block">
          {f.vlm_findings.map((v, i) => (
            <li key={i}>{v}</li>
          ))}
        </ul>
      )}
      <Button
        size="sm"
        variant={c.status === "selected" || c.status === "approved" ? "secondary" : "outline"}
        disabled={unusable || pending || c.status === "selected" || c.status === "approved"}
        onClick={onSelect}
      >
        {c.status === "selected" || c.status === "approved"
          ? "已选定"
          : unusable
            ? "不可选定"
            : "选定这张"}
      </Button>
    </article>
  );
}

/** 图片页签：按 类型 分组（当前市场内），每组内各 provider 的候选图并排。CompareSlider 在 Part 5。 */
export function ImageTab({
  productId,
  productVersion,
  market,
  candidates,
  pregenIds,
}: {
  productId: string;
  productVersion: number;
  market: Market;
  candidates: ImageCandidateView[];
  pregenIds: Set<string>;
}) {
  const qc = useQueryClient();
  const select = useMutation({
    mutationFn: (id: string) => api.selectImage(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.images(productId) }),
    onError: (e) => {
      toast.error(isApiError(e) ? `${e.message}（${e.code}）` : "选定失败");
      qc.invalidateQueries({ queryKey: qk.images(productId) });
    },
  });

  const [jobId, setJobId] = useState<string | null>(null);
  const regen = useMutation({
    mutationFn: () =>
      api.createImageJob(productId, {
        product_version: productVersion,
        kinds: ["white_main", "scene"],
        markets: [market],
        providers: ["pillow"],
        n: 2,
        idempotency_key: `${productId}:v${productVersion}:image:${market}`,
      }),
    onSuccess: (r) => setJobId(r.job_id),
    onError: (e) => toast.error(e instanceof Error ? e.message : "创建任务失败"),
  });

  const inMarket = candidates.filter((c) => c.market === market);
  const staleCount = inMarket.filter((c) => c.status === "stale").length;
  if (inMarket.length === 0) {
    return (
      <div className="space-y-4">
        <EmptyState title="这个市场还没有图片" hint="使用商品原图制作白底图和本地场景图。" />
        <Button onClick={() => regen.mutate()} disabled={regen.isPending || jobId !== null}>生成商品图片</Button>
        {jobId && <JobProgressPanel jobId={jobId} productId={productId} />}
      </div>
    );
  }
  return (
    <div className="space-y-6">
      {staleCount > 0 && (
        <div role="status" className="flex items-center gap-3 rounded-xl bg-stale-bg p-3 text-stale">
          <span className="flex-1">{staleCount} 张图片依赖的事实已变更，已过期。</span>
          <Button size="sm" variant="outline" onClick={() => regen.mutate()} disabled={regen.isPending || jobId !== null}>
            重新生成过期图片
          </Button>
        </div>
      )}
      {jobId && <JobProgressPanel jobId={jobId} productId={productId} />}
      {KINDS.map((kind) => {
        const list = inMarket.filter((c) => c.kind === kind);
        if (list.length === 0) return null;
        return (
          <section key={kind} aria-label={IMAGE_KIND_LABELS[kind]} className="space-y-2">
            <h3 className="font-medium">{IMAGE_KIND_LABELS[kind]}</h3>
            <div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-3">
              {list.map((c) => (
                <CandidateCard
                  key={c.image_id}
                  c={c}
                  pregen={pregenIds.has(c.image_id)}
                  pending={select.isPending}
                  onSelect={() => select.mutate(c.image_id)}
                />
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}
