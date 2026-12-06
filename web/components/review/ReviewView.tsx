"use client";
import { useState } from "react";
import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileCheck2, Image as ImageIcon, Package, ShieldAlert } from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { CountUp } from "@/components/common/CountUp";
import { PageSkeleton } from "@/components/common/Skeletons";
import { Button, buttonVariants } from "@/components/ui/button";
import { useArtifacts } from "@/hooks/useArtifacts";
import { useImages } from "@/hooks/useImages";
import { useProduct } from "@/hooks/useProduct";
import { api } from "@/lib/api";
import { downloadUrl } from "@/lib/download";
import { isApiError } from "@/lib/http";
import { pickContentJob } from "@/lib/jobs";
import { qk } from "@/lib/query-keys";
import type { ContentDraft } from "@/lib/types";
import { cn } from "@/lib/utils";
import { ArtifactTable } from "./ArtifactTable";
import { ImageApprovalList } from "./ImageApprovalList";

const TONES = {
  blue: { bg: "bg-tile-blue", ink: "text-tile-blue-ink" },
  green: { bg: "bg-tile-green", ink: "text-tile-green-ink" },
  violet: { bg: "bg-tile-violet", ink: "text-tile-violet-ink" },
  block: { bg: "bg-sev-block-bg", ink: "text-sev-block" },
} as const;

function Stat({
  icon: Icon,
  label,
  value,
  note,
  tone,
}: {
  icon: typeof Package;
  label: string;
  value: number;
  note: string;
  tone: keyof typeof TONES;
}) {
  const t = TONES[tone];
  return (
    <div className="kpi lift">
      <span className={cn("tile-icon size-8 rounded-lg", t.bg, t.ink)}>
        <Icon className="size-4" aria-hidden />
      </span>
      <p className="mt-2.5 text-[11px] text-muted-foreground">{label}</p>
      <p className="num mt-0.5 text-[23px] leading-7 font-semibold">
        <CountUp value={value} />
      </p>
      <p className="mt-0.5 text-[11px] text-muted-foreground">{note}</p>
    </div>
  );
}

export function ReviewView({ productId }: { productId: string }) {
  const qc = useQueryClient();
  const product = useProduct(productId);
  const job = pickContentJob(product.data?.latest_jobs);
  const art = useArtifacts(job?.job_id, "product");
  const images = useImages(productId);
  const [zipBusy, setZipBusy] = useState(false);

  const approve = useMutation({
    mutationFn: (a: ContentDraft) => api.approveArtifact(a.artifact_id, a.version),
    onSuccess: () => toast.success("已批准"),
    onError: (e) =>
      // message 原样显示（01 第 8 节）；STALE_VERSION 时刷新，让界面拿到最新状态
      toast.error(isApiError(e) ? e.message : "审批失败", {
        description: isApiError(e) ? e.code : undefined,
      }),
    // 03 第 6.2 节：approve → 失效 artifacts（失败也刷新：409 说明服务端状态已变）
    onSettled: () => {
      if (job) qc.invalidateQueries({ queryKey: qk.artifacts(job.job_id) });
    },
  });

  const approveImage = useMutation({
    mutationFn: (id: string) => api.approveImage(id),
    onSuccess: () => toast.success("图片已批准"),
    onError: (e) => toast.error(e instanceof Error ? e.message : "审批失败"),
    onSettled: () => qc.invalidateQueries({ queryKey: qk.images(productId) }),
  });

  async function downloadZip() {
    setZipBusy(true);
    try {
      const url = await api.exportZipUrl(productId);
      downloadUrl(url, `${productId}-content-pack.zip`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "打包失败");
    } finally {
      setZipBusy(false);
    }
  }

  if (product.isPending) return <PageSkeleton />;
  if (product.error) return <ErrorNotice error={product.error} />;
  if (!job) {
    return (
      <EmptyState
        title="还没有可审核的内容"
        hint="先生成内容，再来这里审批和导出。"
        action={
          <Link href={`/products/${productId}/confirm`} className={buttonVariants({ variant: "outline" })}>
            去确认页生成
          </Link>
        }
      />
    );
  }
  if (art.isPending) return <PageSkeleton />;
  if (art.error) return <ErrorNotice error={art.error} />;

  const artifacts = art.data.artifacts;
  const anyApproved =
    artifacts.some((a) => a.status === "approved" || a.status === "exported") ||
    (images.data?.candidates ?? []).some((i) => i.status === "approved");
  const selectedImages = (images.data?.candidates ?? []).filter(
    (i) => i.status === "selected" || i.status === "approved",
  );
  const approvedCount = artifacts.filter((a) => a.status === "approved" || a.status === "exported").length;
  const blockCount = art.data.checks.filter((c) => c.severity === "block").length;

  return (
    <div className="anim-page space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <h1 className="page-title">审核导出</h1>
          <p className="page-sub">逐份审批文案和图片。有阻断问题的内容不能审批；只有已批准的内容可以导出。</p>
        </div>
        <span className="rounded-full bg-card px-3 py-1 text-[11px] text-muted-foreground shadow-[0_1px_2px_rgba(16,32,64,0.04)]">
          第 4 步 / 共 4 步
        </span>
      </header>

      <div className="stagger grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat icon={FileCheck2} label="文案产物" value={artifacts.length} note="每个目标市场一份" tone="blue" />
        <Stat icon={CheckCircle2} label="已批准" value={approvedCount} note="可进内容包" tone="green" />
        <Stat icon={ShieldAlert} label="阻断问题" value={blockCount} note="审批前须清零" tone="block" />
        <Stat icon={ImageIcon} label="已选图片" value={selectedImages.length} note="逐张审批" tone="violet" />
      </div>

      <section aria-labelledby="art-h" className="card overflow-hidden">
        <div className="card-head">
          <h2 id="art-h" className="card-title">
            文案产物
          </h2>
          <p className="text-[11px] text-muted-foreground">阻断为 0 才能审批；批准后才能导出</p>
        </div>
        <div className="overflow-x-auto px-4 pt-1 pb-2">
          <ArtifactTable
            artifacts={artifacts}
            checks={art.data.checks}
            approvingId={approve.isPending ? (approve.variables?.artifact_id ?? null) : null}
            onApprove={(a) => approve.mutate(a)}
          />
        </div>
      </section>

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
        <section aria-labelledby="img-h" className="card overflow-hidden">
          <div className="card-head">
            <h2 id="img-h" className="card-title">
              图片审批
            </h2>
            <span className="num text-[11px] text-muted-foreground">{selectedImages.length} 张已选定</span>
          </div>
          <div className="p-4">
            {images.isPending ? (
              <PageSkeleton />
            ) : images.error ? (
              <ErrorNotice error={images.error} />
            ) : (
              <ImageApprovalList
                images={selectedImages}
                approvingId={approveImage.isPending ? (approveImage.variables ?? null) : null}
                onApprove={(id) => approveImage.mutate(id)}
              />
            )}
          </div>
        </section>

        <section aria-labelledby="pack-h" className="card overflow-hidden lg:sticky lg:top-24">
          <div className="card-head">
            <h2 id="pack-h" className="card-title">
              打包
            </h2>
            <Package className="size-4 text-muted-foreground" aria-hidden />
          </div>
          <div className="card-pad space-y-3">
            <p className="text-xs leading-5 text-muted-foreground">
              内容包包含已批准的文案、图片、风险报告和 AI 生成说明。
            </p>
            <Button className="w-full" onClick={downloadZip} disabled={!anyApproved || zipBusy}>
              {zipBusy ? "正在打包…" : "下载内容包 (ZIP)"}
            </Button>
            {!anyApproved && <p className="text-[11px] text-muted-foreground">批准至少一份内容后才能打包</p>}
          </div>
        </section>
      </div>
    </div>
  );
}
