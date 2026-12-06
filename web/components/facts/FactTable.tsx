"use client";
import { useEffect, useId, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { VerificationBadge } from "@/components/common/badges";
import { inputClass } from "@/components/common/Field";
import { factFieldLabel } from "@/lib/labels";
import type { Fact } from "@/lib/types";
import { cn } from "@/lib/utils";

/** 保存是否成功；失败时行保持编辑态，用户输入不丢 */
export type FactSave = (fact: Fact, value: Fact["value"]) => Promise<boolean>;

const show = (f: Fact) =>
  f.value === null || f.value === ""
    ? "—"
    : typeof f.value === "boolean"
      ? f.value
        ? "是"
        : "否"
      : `${f.value}${f.unit ? ` ${f.unit}` : ""}`;

/** 把输入框里的文本还原成原来的值类型；数字字段输入非数字时返回 undefined */
function parse(f: Fact, text: string): Fact["value"] | undefined {
  if (typeof f.value === "number") {
    const n = Number(text);
    return text.trim() !== "" && Number.isFinite(n) ? n : undefined;
  }
  if (typeof f.value === "boolean") return text === "true";
  return text.trim() === "" ? undefined : text.trim();
}

/** 滚动到某一行并高亮 1.5 秒（录入页「待补充」链接、进度抽屉「去确认事实」共用） */
export function flashFact(factId: string) {
  const el = document.getElementById(factId);
  if (!el) return;
  el.scrollIntoView({ block: "center" });
  el.classList.remove("flash");
  void el.offsetWidth; // 重启动画
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 1500);
}

/** 链接工具：下划线 + 弱化颜色的三级操作（下划线是色盲可识别性的要求，不是装饰） */
const tertiary =
  "text-muted-foreground underline decoration-border underline-offset-4 transition-colors hover:text-foreground hover:decoration-foreground";

function FactRow({ fact, onSave }: { fact: Fact; onSave: FactSave }) {
  const missing = fact.verification === "missing";
  const label = factFieldLabel(fact.field);
  const errId = useId();
  const [editing, setEditing] = useState(missing);
  const [text, setText] = useState(fact.value === null ? "" : String(fact.value));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function save(value: Fact["value"]) {
    setSaving(true);
    try {
      if (await onSave(fact, value)) setEditing(false);
    } finally {
      setSaving(false);
    }
  }

  function submitEdit() {
    const v = parse(fact, text);
    if (v === undefined) {
      setError(typeof fact.value === "number" ? "请输入数字" : "不能为空");
      return;
    }
    setError(null);
    void save(v);
  }

  return (
    <tr
      id={fact.fact_id}
      className={cn("scroll-mt-20 border-b border-border align-top transition-colors last:border-0 hover:bg-surface/70", fact.verification === "conflict" && "bg-sev-block-bg/40 hover:bg-sev-block-bg/60")}
    >
      <th scope="row" className="py-3 pl-1 pr-3 text-left font-normal">
        <span className="block font-medium">{label}</span>
        <span className="num text-xs text-muted-foreground">{fact.fact_id}</span>
      </th>

      <td className="px-3 py-3">
        {editing ? (
          <div className="space-y-1">
            {typeof fact.value === "boolean" ? (
              <select
                value={text}
                onChange={(e) => setText(e.target.value)}
                aria-label={`${label}的值`}
                className={cn(inputClass, "h-9 w-28")}
              >
                <option value="true">是</option>
                <option value="false">否</option>
              </select>
            ) : (
              <div className="flex items-center gap-1.5">
                <input
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  onKeyDown={(e) => {
                    // Enter 保存，Esc 取消（缺失项没有「取消」，Esc 不处理）
                    if (e.key === "Enter") {
                      e.preventDefault();
                      submitEdit();
                    } else if (e.key === "Escape" && !missing) {
                      setError(null);
                      setText(fact.value === null ? "" : String(fact.value));
                      setEditing(false);
                    }
                  }}
                  aria-label={`${label}的值`}
                  aria-invalid={!!error}
                  aria-describedby={error ? errId : undefined}
                  inputMode={typeof fact.value === "number" ? "decimal" : undefined}
                  className={cn(inputClass, "num h-9 w-32")}
                />
                {fact.unit && <span className="text-muted-foreground">{fact.unit}</span>}
              </div>
            )}
            {error && (
              <p id={errId} role="alert" className="flex items-center gap-1 text-xs text-sev-block">
                <AlertCircle className="size-3.5" aria-hidden />
                {error}
              </p>
            )}
          </div>
        ) : (
          <span className="num">{show(fact)}</span>
        )}
      </td>

      <td className="px-3 py-3 text-xs text-muted-foreground">
        {fact.source_id ? (
          <>
            <span className="block">{fact.source_id}</span>
            <span className="num block">{fact.source_location}</span>
          </>
        ) : (
          "—"
        )}
      </td>

      <td className="px-3 py-3">
        <VerificationBadge verification={fact.verification} />
        {fact.verification === "conflict" && (
          <p className="mt-1 max-w-48 text-xs text-sev-block">来源之间的值不一致，请确认正确的值</p>
        )}
      </td>

      <td className="py-3 pl-3 pr-1">
        <div className="flex items-center justify-end gap-3 whitespace-nowrap">
          {editing ? (
            <>
              {!missing && (
                <button
                  type="button"
                  className={tertiary}
                  disabled={saving}
                  onClick={() => {
                    setError(null);
                    setText(fact.value === null ? "" : String(fact.value));
                    setEditing(false);
                  }}
                >
                  取消
                </button>
              )}
              <Button size="sm" variant="outline" onClick={submitEdit} disabled={saving}>
                {saving ? "保存中" : missing ? "补充并确认" : "保存并确认"}
              </Button>
            </>
          ) : (
            <>
              <button type="button" className={tertiary} onClick={() => setEditing(true)} aria-label={`编辑${label}`}>
                编辑
              </button>
              {fact.verification !== "seller_confirmed" && (
                <Button size="sm" variant="outline" disabled={saving} onClick={() => void save(fact.value)} aria-label={`确认${label}`}>
                  {saving ? "保存中" : "确认"}
                </Button>
              )}
            </>
          )}
        </div>
      </td>
    </tr>
  );
}

/** 事实表：字段、值（带单位）、来源、核验状态；可行内编辑，确认后写回（03 第 5.2 节） */
export function FactTable({ facts, onSave }: { facts: Fact[]; onSave: FactSave }) {
  // 从录入页「待补充」链接（#fact-xx）进来时，滚动到对应行并高亮
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (id) flashFact(id);
  }, [facts.length]);

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] border-collapse">
        <thead>
          <tr className="border-b border-border text-left text-[11px] text-muted-foreground">
            <th className="py-2 pl-1 pr-3 font-medium">字段</th>
            <th className="px-3 py-2 font-medium">值</th>
            <th className="px-3 py-2 font-medium">来源</th>
            <th className="px-3 py-2 font-medium">核验状态</th>
            <th className="py-2 pl-3 pr-1">
              <span className="sr-only">操作</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {facts.map((f) => (
            // 值或核验状态变了就重建行，让行内的编辑状态回到最新数据
            <FactRow key={`${f.fact_id}:${f.verification}:${f.value}:${f.unit}`} fact={f} onSave={onSave} />
          ))}
        </tbody>
      </table>
    </div>
  );
}
