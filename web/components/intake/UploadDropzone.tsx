"use client";
import { useRef, useState } from "react";
import { Upload } from "lucide-react";
import { ACCEPT_ATTR, MAX_UPLOAD_BYTES } from "@/lib/upload";
import { cn } from "@/lib/utils";

/**
 * 拖拽或点击上传。只收集 File，校验由调用方逐个文件完成。
 * 键盘：整块区域不是按钮，只有里面的「点击选择文件」是（原生 button，Enter / Space 可用）。
 */
export function UploadDropzone({
  onFiles,
  triggerId,
  describedBy,
  invalid,
}: {
  onFiles: (files: File[]) => void;
  triggerId: string;
  describedBy?: string;
  invalid?: boolean;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        onFiles(Array.from(e.dataTransfer.files));
      }}
      className={cn(
        "flex flex-col items-center gap-1.5 rounded-2xl border border-dashed px-6 py-9 text-center transition-colors",
        over ? "border-ring bg-brand-soft" : invalid ? "border-sev-block bg-sev-block-bg/30" : "border-input bg-surface/70",
      )}
    >
      <span className="mb-1 flex size-10 items-center justify-center rounded-full bg-brand-soft text-primary">
        <Upload className="size-4" aria-hidden />
      </span>
      <p>
        把资料拖到这里，或{" "}
        <button
          id={triggerId}
          type="button"
          onClick={() => input.current?.click()}
          aria-describedby={describedBy}
          className="font-medium text-primary underline-offset-2 hover:underline"
        >
          点击选择文件
        </button>
      </p>
      <p className="text-[11px] text-muted-foreground">
        XLSX、CSV、PNG、JPEG，单个文件不超过 {MAX_UPLOAD_BYTES / 1024 / 1024} MB
      </p>
      <input
        ref={input}
        type="file"
        multiple
        accept={ACCEPT_ATTR}
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          onFiles(Array.from(e.target.files ?? []));
          e.target.value = ""; // 允许再次选择同一个文件
        }}
      />
    </div>
  );
}
