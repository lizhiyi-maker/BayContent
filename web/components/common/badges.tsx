import type { ReactNode } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  CircleDashed,
  Clock,
  Info,
  OctagonX,
  ShieldQuestion,
} from "lucide-react";
import {
  ARTIFACT_STATUS_LABELS,
  IMAGE_STATUS_LABELS,
  JOB_STATUS_LABELS,
  SEVERITY_LABELS,
  VERIFICATION_LABELS,
} from "@/lib/labels";
import type {
  ArtifactStatus,
  CheckSeverity,
  DataLabel,
  FactVerification,
  ImageStatus,
  JobStatus,
} from "@/lib/types";
import { Pill, type PillTone } from "./Pill";

const ARTIFACT_TONE: Record<ArtifactStatus, PillTone> = {
  draft: "neutral",
  needs_review: "info",
  approved: "pass",
  stale: "stale",
  exported: "brand",
};
const IMAGE_TONE: Record<ImageStatus, PillTone> = {
  candidate: "neutral",
  selected: "info",
  approved: "pass",
  stale: "stale",
  blocked: "block",
};
const JOB_TONE: Record<JobStatus, PillTone> = {
  queued: "neutral",
  running: "info",
  needs_input: "warn",
  needs_review: "info",
  approved: "pass",
  exported: "brand",
  failed: "block",
  cancelled: "neutral",
};

/** 状态不能只靠颜色：有语义的色调都配一个图标 */
function toneIcon(tone: PillTone): ReactNode {
  if (tone === "pass") return <CheckCircle2 aria-hidden />;
  if (tone === "stale") return <Clock aria-hidden />;
  if (tone === "block") return <OctagonX aria-hidden />;
  if (tone === "warn") return <AlertTriangle aria-hidden />;
  return undefined;
}

/** 文案产物状态 */
export function StatusBadge({ status }: { status: ArtifactStatus }) {
  const tone = ARTIFACT_TONE[status];
  return (
    <Pill tone={tone} icon={toneIcon(tone)}>
      {ARTIFACT_STATUS_LABELS[status]}
    </Pill>
  );
}

export function ImageStatusBadge({ status }: { status: ImageStatus }) {
  const tone = IMAGE_TONE[status];
  return (
    <Pill tone={tone} icon={toneIcon(tone)}>
      {IMAGE_STATUS_LABELS[status]}
    </Pill>
  );
}

export function JobStatusBadge({ status }: { status: JobStatus }) {
  const tone = JOB_TONE[status];
  return (
    <Pill tone={tone} icon={toneIcon(tone)}>
      {JOB_STATUS_LABELS[status]}
    </Pill>
  );
}

const SEV_TONE: Record<CheckSeverity, PillTone> = {
  block: "block",
  warn: "warn",
  info_missing: "info",
  pass: "pass",
};
const SEV_ICON: Record<CheckSeverity, ReactNode> = {
  block: <OctagonX aria-hidden />,
  warn: <AlertTriangle aria-hidden />,
  info_missing: <Info aria-hidden />,
  pass: <CheckCircle2 aria-hidden />,
};

/** 风险等级。pass 的文案固定为「已覆盖规则内未发现问题」，不写「100% 合规」 */
export function SeverityBadge({
  severity,
  label,
}: {
  severity: CheckSeverity;
  label?: string;
}) {
  return (
    <Pill tone={SEV_TONE[severity]} icon={SEV_ICON[severity]}>
      {label ?? SEVERITY_LABELS[severity]}
    </Pill>
  );
}

/** 事实核验状态 */
export function VerificationBadge({ verification }: { verification: FactVerification }) {
  const tone: PillTone =
    verification === "seller_confirmed"
      ? "confirmed"
      : verification === "conflict"
        ? "conflict"
        : verification === "missing"
          ? "missing"
          : "extracted";
  const icon =
    verification === "seller_confirmed" ? (
      <CheckCircle2 aria-hidden />
    ) : verification === "conflict" ? (
      <OctagonX aria-hidden />
    ) : verification === "missing" ? (
      <CircleDashed aria-hidden />
    ) : (
      <ShieldQuestion aria-hidden />
    );
  return (
    <Pill tone={tone} icon={icon}>
      {VERIFICATION_LABELS[verification]}
    </Pill>
  );
}

const LABEL_TEXT: Record<DataLabel, string> = {
  real: "真实数据",
  anonymized: "匿名化",
  simulated: "模拟数据",
};
export function DataLabelBadge({ label }: { label: DataLabel }) {
  return <Pill tone="neutral">{LABEL_TEXT[label]}</Pill>;
}

/** 预生成 / 缓存的结果必须打标，不能说成是实时生成 */
export function PregenBadge({ kind = "pregen" }: { kind?: "pregen" | "cache" }) {
  return <Pill tone="outline">{kind === "pregen" ? "预生成" : "缓存"}</Pill>;
}
