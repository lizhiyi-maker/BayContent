"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FileText, ListChecks, Loader2, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/common/ErrorNotice";
import { Field, fieldIds, inputClass } from "@/components/common/Field";
import { api } from "@/lib/api";
import { qk } from "@/lib/query-keys";
import { validateFile } from "@/lib/upload";
import { FilePreviewList, type PickedFile } from "./FilePreviewList";
import { MissingFieldsList } from "./MissingFieldsList";
import { UploadDropzone } from "./UploadDropzone";

const FormSchema = z.object({
  name: z.string().trim().min(1, "请填写商品名称").max(120, "商品名称不超过 120 个字"),
  // P0 固定为 home_storage，不给选项（单选项的下拉是假选择）
  category: z.literal("home_storage"),
});
type FormValues = z.infer<typeof FormSchema>;

const NO_FILES = "请至少上传一个有效文件";
let seq = 0;

/** 右栏的流程说明：和左侧 4 步导航同源，只解释录入这一段会发生什么 */
const NEXT_STEPS = [
  { icon: FileText, title: "抽取事实", text: "从规格表或清晰的表格截图读取材质、尺寸、重量并保留出处。" },
  { icon: ListChecks, title: "逐条确认", text: "缺失与冲突的字段由你补；确认后的值才会写进文案。" },
  { icon: Sparkles, title: "生成内容", text: "按目标市场生成多语言文案与图片，再交给审核导出。" },
];

/**
 * ① 商品录入。左：表单卡；右：流程说明 + 演示捷径。
 * 校验：字段 onTouched；提交时一次性列出全部错误，并聚焦第一个。提交按钮始终可点，按下后说明原因。
 */
export function IntakeView() {
  const router = useRouter();
  const qc = useQueryClient();
  const [files, setFiles] = useState<PickedFile[]>([]);
  const [filesError, setFilesError] = useState<string | null>(null);
  const resultRef = useRef<HTMLHeadingElement>(null);

  const form = useForm<FormValues>({
    resolver: zodResolver(FormSchema),
    mode: "onTouched",
    defaultValues: { name: "", category: "home_storage" },
  });

  const create = useMutation({
    mutationFn: (fd: FormData) => api.createProduct(fd),
    onSuccess: (res) => {
      void qc.invalidateQueries({ queryKey: qk.product(res.product_id) });
      void qc.invalidateQueries({ queryKey: qk.products });
    },
  });
  const result = create.data;

  // 结果出现后把焦点移到结果标题，读屏用户能听到「抽取结果」
  useEffect(() => {
    if (result) resultRef.current?.focus();
  }, [result]);

  // 选了文件但还没提交就离开：提醒一次
  const dirty = files.length > 0 && !result;
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const validFiles = files.filter((item) => !item.error);
  const validCount = validFiles.length;

  function addFiles(list: File[]) {
    // 逐个文件校验、就地提示，不因为一个文件超限而整体失败
    const picked = list.map((file) => ({ id: `f${seq++}`, file, error: validateFile(file) }));
    setFiles((prev) => [...prev, ...picked]);
    if (picked.some((p) => !p.error)) setFilesError(null);
  }

  function removeFile(id: string) {
    setFiles((prev) => prev.filter((f) => f.id !== id));
  }

  const sample = useMutation({
    mutationFn: async () => {
      const responses = await Promise.all([
        fetch("/demo/supplier-sheet.csv"),
        fetch("/demo/product.png"),
      ]);
      if (responses.some((response) => !response.ok)) throw new Error("示例资料加载失败，请重试。");
      const [csv, photo] = await Promise.all(responses.map((response) => response.blob()));
      return [
        new File([csv], "supplier-sheet.csv", { type: "text/csv" }),
        new File([photo], "product.png", { type: "image/png" }),
      ];
    },
    onSuccess: (sampleFiles) => {
      setFiles(sampleFiles.map((file) => ({ id: `f${seq++}`, file, error: null })));
      setFilesError(null);
      create.reset();
      form.setValue("name", "竹制桌面收纳架（2 层）", { shouldValidate: true });
    },
    onError: () => setFilesError("示例资料加载失败，请重试。"),
  });

  function focusFiles() {
    document.getElementById("files-trigger")?.focus();
  }

  const onSubmit = form.handleSubmit(
    (values) => {
      if (validCount === 0) {
        setFilesError(NO_FILES);
        focusFiles();
        return;
      }
      const fd = new FormData();
      fd.set("name", values.name);
      fd.set("category", values.category);
      validFiles.forEach((item) => fd.append("files[]", item.file));
      create.mutate(fd);
    },
    // 字段有错时，同时把文件的错误也一并亮出来（一次性列出全部，RHF 会聚焦第一个有错的字段）
    () => {
      if (validCount === 0) setFilesError(NO_FILES);
    },
  );

  const nameIds = fieldIds("name");
  const nameError = form.formState.errors.name?.message;
  const uploaded = !!result;

  return (
    <div className="anim-page mx-auto max-w-5xl space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <h1 className="page-title">录入商品资料</h1>
          <p className="page-sub">上传供应商资料，系统从中抽取商品事实；下一步由你逐条确认。</p>
        </div>
        <span className="rounded-full bg-card px-3 py-1 text-[11px] text-muted-foreground shadow-[0_1px_2px_rgba(16,32,64,0.04)]">
          第 1 步 / 共 4 步
        </span>
      </header>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_300px]">
        <form onSubmit={onSubmit} noValidate className="card overflow-hidden">
          <div className="card-head">
            <h2 className="card-title">商品信息</h2>
            <span className="text-[11px] text-muted-foreground">只需名称与资料，其余由系统抽取</span>
          </div>

          <div className="card-pad space-y-4">
            <Field id="name" label="商品名称" error={nameError}>
              <input
                id="name"
                autoComplete="off"
                placeholder="例如：竹制桌面收纳架（2 层）"
                aria-invalid={!!nameError}
                aria-describedby={nameError ? nameIds.error : undefined}
                className={inputClass}
                {...form.register("name")}
              />
            </Field>

            <div className="inset flex flex-wrap items-center gap-x-3 gap-y-1 px-3.5 py-3">
              <span className="text-xs text-muted-foreground">品类</span>
              <span className="text-sm font-medium">家居收纳</span>
              <span className="text-[11px] text-muted-foreground">当前版本只支持这个品类</span>
              <input type="hidden" {...form.register("category")} />
            </div>
          </div>

          <section aria-labelledby="files-h" className="border-t border-border px-4 py-5 lg:px-5">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="files-h" className="card-title">
                资料文件
              </h2>
              <span className="num text-[11px] text-muted-foreground">XLSX · CSV · PNG · JPEG</span>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              支持 XLSX、CSV 和带「字段、值」表头的清晰截图。商品照片可一起上传。
            </p>
            <a href="/supplier-template.csv" download className="mt-2 inline-block text-xs font-medium text-primary underline underline-offset-2">
              下载供应商 CSV 模板
            </a>
            <div className="mt-3 space-y-2">
              <UploadDropzone
                triggerId="files-trigger"
                describedBy={filesError ? "files-error" : undefined}
                invalid={!!filesError}
                onFiles={addFiles}
              />
              <FilePreviewList files={files} onRemove={removeFile} />
              {filesError && (
                <p id="files-error" role="alert" className="text-xs text-sev-block">
                  {filesError}
                </p>
              )}
            </div>
          </section>

          {create.error && (
            <div className="px-4 pb-4 lg:px-5">
              <ErrorNotice error={create.error} />
            </div>
          )}

          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-border bg-surface/70 px-4 py-4 lg:px-5">
            {/* 一个上下文只有一个实心主按钮：抽取完成后，主按钮让位给「下一步」 */}
            <Button
              type="submit"
              size="lg"
              variant={uploaded ? "outline" : "default"}
              className="h-10 px-5"
              disabled={create.isPending}
            >
              {create.isPending && <Loader2 className="animate-spin" aria-hidden />}
              {create.isPending ? "正在读取资料" : uploaded ? "重新上传" : "上传并抽取事实"}
            </Button>
            <p className="text-[11px] text-muted-foreground">
              抽取只读取资料，不会改写你的原始文件。
            </p>
          </div>
        </form>

        <aside className="space-y-4 lg:sticky lg:top-24">
          <section className="card card-pad" aria-labelledby="next-h">
            <h2 id="next-h" className="card-title">
              录入后会发生什么
            </h2>
            <ol className="mt-3 space-y-3.5">
              {NEXT_STEPS.map((s, i) => {
                const Icon = s.icon;
                return (
                  <li key={s.title} className="flex gap-3">
                    <span className="flex size-7 shrink-0 items-center justify-center rounded-lg bg-brand-soft text-primary">
                      <Icon className="size-3.5" aria-hidden />
                    </span>
                    <span className="min-w-0">
                      <span className="flex items-baseline gap-1.5">
                        <span className="num text-[11px] text-muted-foreground">{i + 1}</span>
                        <span className="text-sm font-medium">{s.title}</span>
                      </span>
                      <span className="mt-0.5 block text-[11px] leading-4 text-muted-foreground">{s.text}</span>
                    </span>
                  </li>
                );
              })}
            </ol>
          </section>

          <section className="card card-pad" aria-labelledby="demo-h">
              <h2 id="demo-h" className="card-title">
                演示捷径
              </h2>
              <p className="mt-1 text-[11px] leading-4 text-muted-foreground">
                载入收纳架规格表和商品示意图，体验一次完整流程。
              </p>
              <Button variant="outline" size="sm" className="mt-3" onClick={() => sample.mutate()} disabled={sample.isPending || create.isPending}>
                {sample.isPending ? "正在载入" : "载入演示资料"}
              </Button>
              <p className="mt-3 text-[11px]">
                <Link
                  href="/products/sku-demo-01/confirm"
                  className="text-primary underline-offset-2 hover:underline"
                >
                  想直接看演示商品？去确认页 →
                </Link>
              </p>
          </section>
        </aside>
      </div>

      {result && (
        <section aria-labelledby="result-h" className="card overflow-hidden">
          <div className="card-head">
            <div className="min-w-0">
              <h2 id="result-h" ref={resultRef} tabIndex={-1} className="card-title outline-none">
                抽取结果
              </h2>
              <p className="num mt-0.5 text-[11px] text-muted-foreground">
                {result.facts.filter((f) => f.verification !== "missing").length} 条已提取事实
                {" · "}
                {result.facts.filter((f) => f.verification === "missing").length} 项待补充
                {" · "}
                product_version v{result.product_version}
              </p>
            </div>
            <Button
              size="lg"
              className="h-10 px-5"
              onClick={() => router.push(`/products/${result.product_id}/confirm`)}
            >
              下一步：确认事实
              <ArrowRight data-icon="inline-end" aria-hidden />
            </Button>
          </div>
          <div className="card-pad space-y-3">
            <MissingFieldsList productId={result.product_id} facts={result.facts} />
            {result.facts.every((f) => f.verification === "missing") ? (
              <p role="status" className="text-sm text-muted-foreground">
                已保存上传的文件，暂未识别到规格。可在下一步手动填写，或添加清晰的表格截图、XLSX 或 CSV 后重新上传。
              </p>
            ) : result.facts.every((f) => f.verification !== "missing") && (
              <p className="text-xs text-muted-foreground">
                已提取的字段可以逐条核对，确认后即可生成内容。
              </p>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
