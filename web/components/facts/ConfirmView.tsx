"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  CircleDashed,
  Clock,
  Database,
  Layers,
  Loader2,
  OctagonX,
  Sparkles,
  Wand2,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { CountUp } from "@/components/common/CountUp";
import { PageSkeleton } from "@/components/common/Skeletons";
import { InsightCard } from "@/components/insights/InsightCard";
import { JobDrawer } from "@/components/job/JobDrawer";
import { TargetPicker } from "@/components/targets/TargetPicker";
import { useArtifacts } from "@/hooks/useArtifacts";
import { useProduct } from "@/hooks/useProduct";
import { api, USE_MOCK } from "@/lib/api";
import { pickContentJob } from "@/lib/jobs";
import { contentIdempotencyKey, parseTargetKey, TargetsSchema } from "@/lib/matrix";
import { qk } from "@/lib/query-keys";
import { factFieldLabel } from "@/lib/labels";
import type { Fact, Target } from "@/lib/types";
import { cn } from "@/lib/utils";
import { FactTable, flashFact } from "./FactTable";

const TONES = {
  blue: "kpi-blue",
  green: "kpi-green",
  violet: "kpi-violet",
  amber: "kpi-amber",
  block: "kpi-red",
} as const;

/** 顶部概览小卡：渐变图标砖 + 角部柔光 + 占比进度条（真实计数），数字用等宽数字 */
function Stat({
  icon: Icon,
  label,
  value,
  note,
  tone,
  total,
}: {
  icon: typeof Layers;
  label: string;
  value: number;
  note: string;
  tone: keyof typeof TONES;
  total: number;
}) {
  const pct = total > 0 ? Math.min(100, Math.round((value / total) * 100)) : 0;
  return (
    <div className={cn("kpi kpi-live lift", TONES[tone])}>
      <span className="tile-icon tile-grad size-9 rounded-xl">
        <Icon className="size-4" aria-hidden />
      </span>
      <p className="mt-2.5 text-[11px] text-muted-foreground">{label}</p>
      <p className="num mt-0.5 text-[23px] leading-7 font-semibold">
        <CountUp value={value} />
      </p>
      <p className="mt-0.5 text-[11px] text-muted-foreground">{note}</p>
      <div className="meter mt-3" aria-hidden>
        <div className="meter-fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

/**
 * ② 事实与策略确认。顶部概览小卡；左：事实表（逐条确认）；右：策略（目标、语气、禁止声明）与生成。
 * 右栏吸顶，滚动长事实表时「生成」按钮始终可见。进度在右侧抽屉里。
 */
export function ConfirmView({ productId }: { productId: string }) {
  const qc = useQueryClient();
  const product = useProduct(productId);
  // 洞察卡随任务产物一起返回（01 第 6 节）；首次生成之前没有任务，见 03 第 7 节 GAP-17
  const prevJob = pickContentJob(product.data?.latest_jobs);
  const prev = useArtifacts(prevJob?.job_id);

  const [targets, setTargets] = useState<string[]>(["amazon-US", "amazon-JP"]);
  const [targetError, setTargetError] = useState<string>();
  const [jobId, setJobId] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  // 顶栏搜索（?focus=fact-id）跳过来时，滚到那一行并高亮；已经在确认页再搜也能重新高亮
  const sp = useSearchParams();
  const focusId = sp.get("focus");
  useEffect(() => {
    if (!product.data || !focusId) return;
    const t = setTimeout(() => flashFact(focusId), 120);
    return () => clearTimeout(t);
  }, [product.data, focusId]);

  const patch = useMutation({
    mutationFn: (v: { fact: Fact; value: Fact["value"] }) =>
      api.patchFacts(productId, [{ fact_id: v.fact.fact_id, value: v.value, verification: "seller_confirmed" }]),
    onSuccess: (res) => {
      // 03 第 6.2 节：patchFacts → 失效 product、artifacts、images
      qc.invalidateQueries({ queryKey: qk.product(productId) });
      qc.invalidateQueries({ queryKey: ["artifacts"] });
      qc.invalidateQueries({ queryKey: qk.images(productId) });
      const a = res.stale_artifacts.length;
      const i = res.stale_images.length;
      if (a + i > 0) {
        toast.warning(`事实已更新为 v${res.product_version}：${a} 份文案、${i} 张图片已过期`, {
          description: "到工作台重新生成受影响的内容",
        });
      } else {
        toast.success("已确认");
      }
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : "保存失败，已保留你填写的值"),
  });

  const confirmExtracted = useMutation({
    mutationFn: (facts: Fact[]) => api.patchFacts(productId, facts.map((fact) => ({
      fact_id: fact.fact_id, value: fact.value, verification: "seller_confirmed",
    }))),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.product(productId) }),
  });

  const generate = useMutation({
    mutationFn: () => {
      const parsed: Target[] = targets.map(parseTargetKey).filter((t): t is Target => t !== null);
      const check = TargetsSchema.safeParse(parsed);
      if (!check.success) {
        setTargetError(check.error.issues[0]?.message ?? "目标不合法");
        throw check.error;
      }
      setTargetError(undefined);
      const version = product.data!.product.product_version;
      return api.createJob({
        product_id: productId,
        product_version: version,
        kind: "content",
        targets: parsed,
        idempotency_key: contentIdempotencyKey(productId, version, parsed),
      });
    },
    onSuccess: (res) => {
      setJobId(res.job_id);
      setDrawerOpen(true);
    },
  });

  if (product.isPending) return <PageSkeleton />;
  if (product.error) return <ErrorNotice error={product.error} />;

  const { facts } = product.data;
  const insights = (prev.data?.insights ?? []).filter((i) => i.data_label !== "simulated");
  const confirmed = facts.filter((f) => f.verification === "seller_confirmed").length;
  const conflicts = facts.filter((f) => f.verification === "conflict");
  const missing = facts.filter((f) => f.verification === "missing");
  const extracted = facts.filter((fact) => fact.verification === "extracted");
  const toConfirm = extracted.length;
  const required = USE_MOCK ? [] : ["material", "width_cm", "depth_cm", "height_cm", "layers"];
  const incomplete = required.filter((field) => !facts.some(
    (fact) => fact.field === field && fact.verification === "seller_confirmed",
  ));

  function goConfirm() {
    setDrawerOpen(false);
    const first = conflicts[0] ?? missing[0] ?? facts.find((f) => f.verification === "extracted");
    // 等抽屉的滑出动画和滚动锁解除后再滚动
    if (first) setTimeout(() => flashFact(first.fact_id), 200);
  }

  return (
    <div className="anim-page space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <h1 className="page-title">确认事实与策略</h1>
          <p className="page-sub num">
            {facts.length} 条事实 · {confirmed} 已确认
            {toConfirm > 0 && ` · ${toConfirm} 待确认`}
            {conflicts.length > 0 && ` · ${conflicts.length} 有冲突`}
            {missing.length > 0 && ` · ${missing.length} 缺失`}
          </p>
        </div>
        <span className="rounded-full bg-card px-3 py-1 text-[11px] text-muted-foreground shadow-[0_1px_2px_rgba(16,32,64,0.04)]">
          第 2 步 / 共 4 步
        </span>
      </header>

      <div className="stagger grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <Stat icon={Layers} label="全部事实" value={facts.length} note="都带来源与出处" tone="blue" total={facts.length} />
        <Stat icon={CheckCircle2} label="已确认" value={confirmed} note="可以写进文案" tone="green" total={facts.length} />
        <Stat icon={Clock} label="待确认" value={toConfirm} note="等你逐条核对" tone="violet" total={facts.length} />
        <Stat icon={OctagonX} label="来源冲突" value={conflicts.length} note="不解决会阻断审批" tone="block" total={facts.length} />
        <Stat icon={CircleDashed} label="资料缺失" value={missing.length} note="卖点无法通过检查" tone="amber" total={facts.length} />
      </div>

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_400px]">
        <section aria-labelledby="facts-h" className="card overflow-hidden">
          <div className="card-head">
            <div className="flex items-center gap-2.5">
              <span className="head-chip" aria-hidden>
                <Database className="size-3.5" />
              </span>
              <h2 id="facts-h" className="card-title">
                商品事实
              </h2>
            </div>
            {extracted.length > 0 && (
              <Button variant="outline" size="sm" onClick={() => confirmExtracted.mutate(extracted)} disabled={confirmExtracted.isPending || patch.isPending}>
                {confirmExtracted.isPending ? "正在确认" : `确认全部待核对项（${extracted.length}）`}
              </Button>
            )}
          </div>
          {/* 确认进度：已确认 / 全部事实，随确认动作弹性增长 */}
          <div className="kpi-green px-4 pt-3 lg:px-5" aria-hidden>
            <div className="meter">
              <div
                className="meter-fill"
                style={{ width: `${facts.length > 0 ? (confirmed / facts.length) * 100 : 0}%` }}
              />
            </div>
          </div>
          <div className="overflow-x-auto px-4 pt-1 pb-2">
            {confirmExtracted.error && <ErrorNotice error={confirmExtracted.error} />}
            {facts.length === 0 && (
              <p className="py-3 text-sm text-muted-foreground">
                需要先提供商品规格。<Link className="text-primary underline" href="/products/new">去上传 XLSX 或 CSV 规格表</Link>
              </p>
            )}
            <FactTable
              facts={facts}
              onSave={(fact, value) =>
                patch.mutateAsync({ fact, value }).then(
                  () => true,
                  () => false,
                )
              }
            />
          </div>
        </section>

        <section aria-labelledby="strategy-h" className="space-y-4 xl:sticky xl:top-24">
          <div className="card">
            <div className="card-head">
              <div className="flex items-center gap-2.5">
                <span className="head-chip kpi-violet" aria-hidden>
                  <Wand2 className="size-3.5" />
                </span>
                <h2 id="strategy-h" className="card-title">
                  生成策略
                </h2>
              </div>
              <span className="text-[11px] text-muted-foreground">决定文案的口径</span>
            </div>
            <div className="card-pad space-y-5">
              <TargetPicker value={targets} onChange={setTargets} error={targetError} />
              {(conflicts.length > 0 || incomplete.length > 0) && (
                <p className="flex items-start gap-2 rounded-xl bg-sev-warn-bg px-3 py-2.5 text-xs text-sev-warn">
                  <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
                  <span>
                    {conflicts.length > 0 && "请先处理有冲突的事实。"}
                    {incomplete.length > 0 && `生成前请确认 ${incomplete.map(factFieldLabel).join("、")}。`}
                  </span>
                </p>
              )}
              {generate.error && !targetError && <ErrorNotice error={generate.error} />}

              <div className="space-y-2">
                <Button
                  size="lg"
                  className="btn-live sheen-loop h-10 w-full"
                  onClick={() => generate.mutate()}
                  disabled={generate.isPending || patch.isPending || confirmExtracted.isPending || confirmed === 0 || incomplete.length > 0 || conflicts.length > 0}
                >
                  {generate.isPending && <Loader2 className="animate-spin" aria-hidden />}
                  {generate.isPending ? "正在创建任务" : "生成多语言内容"}
                </Button>
                <p className="text-[11px] text-muted-foreground">
                  任务在后台运行，可以关掉进度面板，结果会留在工作台。
                </p>
                {jobId && (
                  <JobDrawer
                    jobId={jobId}
                    productId={productId}
                    open={drawerOpen}
                    onOpenChange={setDrawerOpen}
                    onGoConfirm={goConfirm}
                  />
                )}
              </div>
            </div>
          </div>
        </section>
      </div>

      <section aria-labelledby="insight-h" className="space-y-3">
        <div className="flex items-baseline gap-2">
          <h2 id="insight-h" className="card-title">
            知乎洞察
          </h2>
          <span className="num text-xs text-muted-foreground">{insights.length}</span>
        </div>
        {insights.length === 0 ? (
          <div className="card card-pad flex items-center gap-3">
            <span className="tile-icon bg-brand-soft text-primary">
              <Sparkles className="size-4" aria-hidden />
            </span>
            <p className="text-muted-foreground">生成内容后，这里会出现与本商品相关的洞察。</p>
          </div>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {insights.map((i) => (
              <InsightCard key={i.insight_id} insight={i} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
