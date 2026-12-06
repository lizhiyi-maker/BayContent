import { ExternalLink } from "lucide-react";
import { DataLabelBadge } from "@/components/common/badges";
import { Pill } from "@/components/common/Pill";
import { safeHref } from "@/lib/safe-url";
import type { Insight } from "@/lib/types";

const CONFIDENCE: Record<Insight["confidence"], string> = {
  low: "置信度 低",
  medium: "置信度 中",
  high: "置信度 高",
};
const REGION: Record<string, string> = { CN: "中国", JP: "日本", US: "美国" };

/**
 * 知乎洞察：摘要、出处链接（新窗口）、作者、检索时间、适用地域、置信度、数据标签。全部按纯文本渲染。
 * 用细线分隔而不是包一层卡片（minimal：卡片只用于并列的同类对象，这里是一个列表）。
 */
export function InsightCard({ insight }: { insight: Insight }) {
  return (
    <article className="card card-pad lift space-y-3">
      <header className="flex flex-wrap items-center gap-1.5">
        <h3 className="mr-auto text-sm font-semibold">{insight.topic}</h3>
        <Pill tone="neutral">{CONFIDENCE[insight.confidence]}</Pill>
        <DataLabelBadge label={insight.data_label} />
      </header>
      <p>{insight.summary}</p>
      <ul className="flex flex-wrap gap-1.5" aria-label="适用地域">
        {Object.entries(insight.region_applicability).map(([region, kind]) => (
          <li key={region}>
            <Pill tone={kind === "direct" ? "confirmed" : "warn"}>
              {REGION[region] ?? region}：{kind === "direct" ? "直接适用" : "假设"}
            </Pill>
          </li>
        ))}
      </ul>
      {insight.excerpts.map((x, i) => {
        const href = safeHref(x.url);
        return (
          <blockquote key={i} className="border-l-2 border-brand-soft-2 pl-3 text-xs leading-5 text-muted-foreground">
            <p>{x.text}</p>
            <footer className="mt-1 flex items-center gap-2 text-xs">
              <span>{x.author}</span>
              {href && (
                <a
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-0.5 text-primary underline underline-offset-2"
                >
                  出处
                  <ExternalLink className="size-3" aria-hidden />
                  <span className="sr-only">（在新窗口打开）</span>
                </a>
              )}
            </footer>
          </blockquote>
        );
      })}
      <p className="num text-xs text-muted-foreground">检索时间 {insight.retrieved_at}</p>
    </article>
  );
}
