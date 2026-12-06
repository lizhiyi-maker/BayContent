"use client";
import { useEffect, useState } from "react";
import { AlertCircle, FileText, X } from "lucide-react";
import { fileKind, formatSize } from "@/lib/upload";

export interface PickedFile {
  id: string;
  file: File;
  /** 校验失败的原因；有值的文件不会提交 */
  error: string | null;
}

/** 图片显示缩略图；CSV 显示前 5 行；XLSX 显示文件名（03 第 5.1 节） */
function Thumb({ file }: { file: File }) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    // 用 data URL 而不是 blob URL：setState 发生在回调里，也没有需要回收的句柄
    let alive = true;
    const reader = new FileReader();
    reader.onload = () => alive && setUrl(String(reader.result));
    reader.readAsDataURL(file);
    return () => {
      alive = false;
      reader.abort();
    };
  }, [file]);
  return url ? (
    // eslint-disable-next-line @next/next/no-img-element -- 本地预览，无需优化
    <img src={url} alt="" className="size-10 shrink-0 rounded-lg border border-border object-cover" />
  ) : (
    <span className="size-10 shrink-0 rounded-md bg-muted" aria-hidden />
  );
}

function CsvRows({ file }: { file: File }) {
  const [rows, setRows] = useState<string[] | null>(null);
  useEffect(() => {
    let alive = true;
    // 只读前 4 KB，避免大表格卡住界面
    file
      .slice(0, 4096)
      .text()
      .then((t) => alive && setRows(t.split(/\r?\n/).filter(Boolean).slice(0, 5)));
    return () => {
      alive = false;
    };
  }, [file]);
  if (!rows) return null;
  return (
    <pre
      aria-label={`${file.name} 的前 ${rows.length} 行`}
      className="mt-1.5 max-h-24 overflow-x-auto rounded-lg bg-muted px-2.5 py-1.5 font-mono text-xs leading-5"
    >
      {rows.join("\n")}
    </pre>
  );
}

export function FilePreviewList({
  files,
  onRemove,
}: {
  files: PickedFile[];
  onRemove: (id: string) => void;
}) {
  if (files.length === 0) return null;
  return (
    <ul aria-label="已选择的文件" className="divide-y divide-border rounded-xl border border-border">
      {files.map(({ id, file, error }) => {
        const kind = fileKind(file);
        return (
          <li key={id} className="flex items-start gap-3 px-3 py-2.5">
            {!error && kind === "image" ? (
              <Thumb file={file} />
            ) : (
              <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-muted" aria-hidden>
                {error ? (
                  <AlertCircle className="size-4 text-sev-block" />
                ) : (
                  <FileText className="size-4 text-muted-foreground" />
                )}
              </span>
            )}
            <div className="min-w-0 flex-1">
              <p className="truncate font-medium">{file.name}</p>
              <p className="num text-xs text-muted-foreground">{formatSize(file.size)}</p>
              {error ? (
                <p role="alert" className="mt-0.5 text-xs text-sev-block">
                  {error}。这个文件不会提交。
                </p>
              ) : kind === "csv" ? (
                <CsvRows file={file} />
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => onRemove(id)}
              aria-label={`移除 ${file.name}`}
              className="-mr-1 rounded-md p-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
            >
              <X className="size-4" aria-hidden />
            </button>
          </li>
        );
      })}
    </ul>
  );
}
