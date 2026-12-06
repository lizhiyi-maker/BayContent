"use client";
import { ShieldCheck } from "lucide-react";
import { SeverityBadge } from "@/components/common/badges";
import { LAYER_LABELS, SEVERITY_LABELS } from "@/lib/labels";
import type { CheckResult, CheckSeverity } from "@/lib/types";
import { cn } from "@/lib/utils";

const ORDER: CheckSeverity[] = ["block", "warn", "info_missing", "pass"];

/** 条目小卡的淡底与左侧色条：颜色与等级徽标同源 */
const SEV_CARD: Record<CheckSeverity, string> = {
  block: "bg-sev-block-bg/45 [--risk-ink:var(--sev-block)]",
  warn: "bg-sev-warn-bg/55 [--risk-ink:var(--sev-warn)]",
  info_missing: "bg-sev-info-bg/55 [--risk-ink:var(--sev-info)]",
  pass: "bg-sev-pass-bg/55 [--risk-ink:var(--sev-pass)]",
};

/** 概览分段条的颜色（与徽标一致，按真实计数分段） */
const SEV_COLOR: Record<CheckSeverity, string> = {
  block: "var(--sev-block)",
  warn: "var(--sev-warn)",
  info_missing: "var(--sev-info)",
  pass: "var(--sev-pass)",
};

function RiskItem({ check }: { check: CheckResult }) {
  function locate() {
    // 点击条目：中栏滚动到该字段。Part 5 再加 quote 级别的高亮。
    const el = document.getElementById(`field-${check.field}`);
    if (!el) return;
    el.scrollIntoView({ block: "center", behavior: "smooth" });
    el.classList.remove("flash");
    void el.offsetWidth; // 重启动画
    el.classList.add("flash");
  }
  return (
    <li className={cn("risk-card space-y-1 px-3 py-2.5", SEV_CARD[check.severity])}>
      <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
        {LAYER_LABELS[check.layer]}
        <span aria-hidden>·</span>
        <span className="num">{check.rule_id}</span>
      </p>
      {check.quote && (
        <button
          type="button"
          onClick={locate}
          title="定位到原文"
          className="block w-full text-left font-medium underline decoration-dotted underline-offset-4 hover:decoration-solid"
        >
          “{check.quote}”
        </button>
      )}
      <p>{check.problem}</p>
      {check.missing_evidence && (
        <p className="text-xs text-muted-foreground">所缺证据：{check.missing_evidence}</p>
      )}
      {check.suggestion && <p className="text-xs">建议：{check.suggestion}</p>}
    </li>
  );
}

/** 风险侧栏：按 block / warn / info_missing / pass 分组并计数。pass 的文案固定，不出现「100% 合规」 */
export function RiskSidebar({ checks }: { checks: CheckResult[] }) {
  const groups = ORDER.map((sev) => ({ sev, items: checks.filter((c) => c.severity === sev) }));
  const total = checks.length;
  return (
    <aside aria-label="风险" className="space-y-5">
      <div className="space-y-2.5">
        <div className="flex items-center gap-2">
          <span className="head-chip" aria-hidden>
            <ShieldCheck className="size-3.5" />
          </span>
          <h2 className="text-sm font-medium">风险检查</h2>
        </div>
        {/* 概览分段条：各等级占比一目了然，纯装饰（计数在下方分组里） */}
        {total > 0 && (
          <div className="risk-meter" aria-hidden>
            {groups.map(
              ({ sev, items }) =>
                items.length > 0 && (
                  <span
                    key={sev}
                    style={{ width: `${(items.length / total) * 100}%`, background: SEV_COLOR[sev] }}
                  />
                ),
            )}
          </div>
        )}
      </div>
      {groups.map(({ sev, items }) => (
        <section key={sev} aria-label={SEVERITY_LABELS[sev]} className="space-y-2">
          <div className="flex items-center gap-2">
            <SeverityBadge severity={sev} />
            <span className="num rounded-full bg-surface px-2 py-0.5 text-xs text-muted-foreground">
              {items.length}
            </span>
            {sev === "block" && items.length > 0 && (
              <span className="pulse-dot text-sev-block" aria-hidden />
            )}
          </div>
          {sev === "pass" ? (
            items.length > 0 && (
              <ul className="space-y-0.5 text-xs text-muted-foreground">
                {items.map((c) => (
                  <li key={c.check_id}>
                    <span className="num">{c.rule_id}</span> {c.problem}
                  </li>
                ))}
              </ul>
            )
          ) : items.length === 0 ? (
            <p className="text-xs text-muted-foreground">暂无</p>
          ) : (
            <ul className="space-y-2">
              {items.map((c) => (
                <RiskItem key={c.check_id} check={c} />
              ))}
            </ul>
          )}
        </section>
      ))}
    </aside>
  );
}