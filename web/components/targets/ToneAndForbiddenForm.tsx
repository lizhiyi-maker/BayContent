"use client";
import { Field, fieldIds, inputClass } from "@/components/common/Field";

export interface ToneState {
  tone: string;
  /** 逗号或换行分隔 */
  forbidden: string;
}

/** 语气与禁止声明。提交时随 job 一起保存在本地；是否落库待 B 确认（03 第 7 节 GAP-8） */
export function ToneAndForbiddenForm({
  value,
  onChange,
}: {
  value: ToneState;
  onChange: (v: ToneState) => void;
}) {
  return (
    <div className="space-y-5">
      <Field id="tone" label="语气">
        <input
          id="tone"
          value={value.tone}
          onChange={(e) => onChange({ ...value, tone: e.target.value })}
          className={inputClass}
        />
      </Field>
      <Field id="forbidden" label="禁止声明" hint="用逗号分隔。文案里不应出现这些声明。">
        <input
          id="forbidden"
          value={value.forbidden}
          onChange={(e) => onChange({ ...value, forbidden: e.target.value })}
          aria-describedby={fieldIds("forbidden").hint}
          placeholder="例如：抗菌, 环保认证"
          className={inputClass}
        />
      </Field>
    </div>
  );
}
