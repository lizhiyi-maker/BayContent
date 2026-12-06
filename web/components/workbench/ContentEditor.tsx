"use client";
import { useRef, useState } from "react";
import { Clock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { inputClass } from "@/components/common/Field";
import { FIELD_LABELS } from "@/lib/labels";
import type { ContentDraft, ContentFields } from "@/lib/types";
import { cn } from "@/lib/utils";

const tertiary =
  "text-xs text-muted-foreground underline decoration-border underline-offset-4 transition-colors hover:text-foreground hover:decoration-foreground";

/**
 * 单个字段：行内编辑。⌘/Ctrl+Enter 保存，Esc 取消；保存失败时保持编辑态，用户内容不丢。
 * 字段之间用细线分隔，不套卡片。模型输出一律按纯文本渲染。
 */
function FieldRow({
  path,
  label,
  index,
  value,
  lang,
  stale,
  multiline,
  showCount,
  onSave,
}: {
  path: string;
  /** 有 index 时（五点卖点）不显示标签，由分组标题承担 */
  label?: string;
  index?: number;
  value: string;
  lang: string;
  stale: boolean;
  multiline?: boolean;
  showCount?: boolean;
  onSave: (text: string) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(value);
  const [saving, setSaving] = useState(false);
  const editBtn = useRef<HTMLButtonElement>(null);
  const name = label ?? `${FIELD_LABELS.bullets} ${index}`;

  function cancel() {
    setEditing(false);
    // 关闭编辑后把焦点还给「编辑」按钮
    setTimeout(() => editBtn.current?.focus(), 0);
  }

  async function save() {
    if (saving || text.trim() === "") return;
    setSaving(true);
    try {
      await onSave(text);
      setEditing(false);
    } catch {
      /* 上层已用 toast 提示；保持编辑态 */
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      id={`field-${path}`}
      className={cn(
        "scroll-mt-20 -mx-2 flex gap-3 rounded-lg border-b border-border px-2 py-3 transition-colors last:border-0 hover:bg-surface/60",
        stale && "bg-stale-bg/80 hover:bg-stale-bg/80",
      )}
    >
      {index !== undefined && <span className="idx-chip num mt-0.5">{index}</span>}
      <div className="min-w-0 flex-1">
        {label && (
          <p className="mb-1 flex items-center gap-2 text-xs text-muted-foreground">
            <span
              aria-hidden
              className="inline-block h-3 w-[3px] rounded-full bg-gradient-to-b from-[#5b8cff] to-[#7c3aed]"
            />
            {label}
            {showCount && !editing && <span className="num">{value.length} 字符</span>}
          </p>
        )}
        {stale && (
          <p className="mb-1 flex items-center gap-1 text-xs text-stale">
            <Clock className="size-3" aria-hidden />
            依赖的事实已变更
          </p>
        )}
        {editing ? (
          <div className="space-y-2">
            <textarea
              autoFocus
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                  e.preventDefault();
                  void save();
                } else if (e.key === "Escape") {
                  e.preventDefault();
                  cancel();
                }
              }}
              lang={lang}
              rows={multiline ? 5 : 3}
              aria-label={name}
              className={cn(inputClass, "h-auto py-2 leading-6")}
            />
            <div className="flex items-center gap-3">
              <Button size="sm" onClick={save} disabled={saving || text.trim() === ""}>
                {saving ? "保存中" : "保存"}
              </Button>
              <button type="button" className={tertiary} onClick={cancel} disabled={saving}>
                取消
              </button>
              <span className="num ml-auto text-xs text-muted-foreground">
                {text.length} 字符 · ⌘/Ctrl + Enter 保存
              </span>
            </div>
          </div>
        ) : (
          <p lang={lang} className="whitespace-pre-wrap leading-6">
            {value || "—"}
          </p>
        )}
      </div>
      {!editing && (
        <button
          ref={editBtn}
          type="button"
          className={cn(tertiary, "self-start pt-0.5")}
          onClick={() => {
            setText(value);
            setEditing(true);
          }}
          aria-label={`编辑${name}`}
        >
          编辑
        </button>
      )}
    </div>
  );
}

/** 文案编辑区：标题、五点卖点、描述、关键词（TikTok 为脚本）。Part 5 在这里加证据下划线。 */
export function ContentEditor({
  artifact,
  staleFields,
  onSave,
}: {
  artifact: ContentDraft;
  staleFields: Set<string>;
  onSave: (fields: ContentFields) => Promise<void>;
}) {
  const f = artifact.fields;
  const lang = artifact.locale === "ja-JP" ? "ja" : "en";
  const isStale = (path: string) => staleFields.has(path);
  const set = (patch: Partial<ContentFields>) => onSave({ ...f, ...patch });

  if (f.script !== null) {
    return (
      <FieldRow
        path="script"
        label={FIELD_LABELS.script}
        value={f.script}
        lang="zh"
        stale={isStale("script")}
        multiline
        onSave={(t) => set({ script: t })}
      />
    );
  }

  return (
    <div>
      <FieldRow
        path="title"
        label={FIELD_LABELS.title}
        value={f.title}
        lang={lang}
        stale={isStale("title")}
        showCount
        onSave={(t) => set({ title: t })}
      />
      <div role="group" aria-labelledby="bullets-h" className="pt-4">
        <h3 id="bullets-h" className="text-xs text-muted-foreground">
          {FIELD_LABELS.bullets}
        </h3>
        {f.bullets.map((b, i) => (
          <FieldRow
            key={i}
            path={`bullets[${i}]`}
            index={i + 1}
            value={b}
            lang={lang}
            stale={isStale(`bullets[${i}]`)}
            onSave={(t) => set({ bullets: f.bullets.map((x, j) => (j === i ? t : x)) })}
          />
        ))}
      </div>
      <div className="pt-4">
        <FieldRow
          path="description"
          label={FIELD_LABELS.description}
          value={f.description}
          lang={lang}
          stale={isStale("description")}
          multiline
          onSave={(t) => set({ description: t })}
        />
      </div>
      <FieldRow
        path="keywords"
        label={FIELD_LABELS.keywords}
        value={f.keywords.join(", ")}
        lang={lang}
        stale={isStale("keywords")}
        onSave={(t) =>
          set({
            keywords: t
              .split(/[,，、]/)
              .map((k) => k.trim())
              .filter(Boolean),
          })
        }
      />
    </div>
  );
}
