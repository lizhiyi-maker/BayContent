/** 节点名、状态、错误码 → 中文文案（03 第 5.6 节）。未知值原样显示，不报错。 */
import type {
  ArtifactStatus,
  CheckLayer,
  CheckSeverity,
  FactVerification,
  ImageKind,
  ImageStatus,
  JobStatus,
  NodeStatus,
} from "./types";

export const NODE_LABELS: Record<string, string> = {
  build_brief: "整理本地化简报",
  generate_content: "编写当地语言文案",
  hard_check: "核对事实与格式",
  semantic_review: "检查风险表达",
  revise: "修订问题字段",
  remove_bg: "抠出商品",
  make_white_main: "制作白底主图",
  generate_scene: "生成市场场景图",
  render_infographic: "渲染卖点信息图",
  check_fidelity: "校验商品保真",
};
export const nodeLabel = (name: string) => NODE_LABELS[name] ?? name;

export const NODE_STATUS_LABELS: Record<NodeStatus, string> = {
  pending: "等待",
  running: "进行中",
  done: "完成",
  failed: "失败",
  needs_input: "待确认",
};

export const JOB_STATUS_LABELS: Record<JobStatus, string> = {
  queued: "排队中",
  running: "生成中",
  needs_input: "需要补充事实",
  needs_review: "待审核",
  approved: "已批准",
  exported: "已导出",
  failed: "失败",
  cancelled: "已取消",
};

export const ARTIFACT_STATUS_LABELS: Record<ArtifactStatus, string> = {
  draft: "草稿",
  needs_review: "待审核",
  approved: "已批准",
  stale: "已过期",
  exported: "已导出",
};

export const IMAGE_STATUS_LABELS: Record<ImageStatus, string> = {
  candidate: "候选",
  selected: "已选定",
  approved: "已批准",
  stale: "已过期",
  blocked: "已阻断",
};

export const SEVERITY_LABELS: Record<CheckSeverity, string> = {
  block: "阻断",
  warn: "警告",
  info_missing: "信息不足",
  // 不写「100% 合规」「已通过全部法律审查」
  pass: "已覆盖规则内未发现问题",
};

export const LAYER_LABELS: Record<CheckLayer, string> = {
  hard: "代码检查",
  semantic: "模型审查",
  fidelity: "图片保真",
};

export const VERIFICATION_LABELS: Record<FactVerification, string> = {
  extracted: "待确认",
  seller_confirmed: "已确认",
  conflict: "有冲突",
  missing: "缺失",
};

export const IMAGE_KIND_LABELS: Record<ImageKind, string> = {
  white_main: "白底主图",
  scene: "场景图",
  infographic: "信息图",
};

export const FIELD_LABELS: Record<string, string> = {
  title: "标题",
  bullets: "五点卖点",
  description: "描述",
  keywords: "关键词",
  script: "短视频脚本",
};

/** 事实字段名 → 中文（仅演示商品用到；未知字段原样显示） */
export const FACT_FIELD_LABELS: Record<string, string> = {
  material: "材质",
  tiers: "层数",
  layers: "层数",
  width_cm: "宽度",
  depth_cm: "深度",
  height_cm: "高度",
  weight_g: "重量",
  finish: "表面处理",
  surface_wipeable: "表面可擦拭",
  assembly: "安装方式",
  certification: "认证 / 检测报告",
};
export const factFieldLabel = (f: string) => FACT_FIELD_LABELS[f] ?? f;

/** 错误码 → action 按钮文案。message 由后端给，原样显示；按钮由前端提供。 */
export interface ErrorActionSpec {
  label: string;
  kind: "goto-confirm" | "retry" | "reseed" | "regenerate" | "open-risks";
}
export const ERROR_ACTIONS: Record<string, ErrorActionSpec | undefined> = {
  NEEDS_INPUT_MISSING_FACT: { label: "去确认事实", kind: "goto-confirm" },
  NEEDS_INPUT_FACT_CONFLICT: { label: "去确认事实", kind: "goto-confirm" },
  MODEL_TIMEOUT: { label: "重试", kind: "retry" },
  FIDELITY_BLOCKED: { label: "换种子重新生成", kind: "reseed" },
  STALE_VERSION: { label: "重新生成受影响内容", kind: "regenerate" },
  BLOCKING_ISSUES_UNRESOLVED: { label: "查看阻断问题", kind: "open-risks" },
  // UNSUPPORTED_TARGET：无按钮（前端本应在选择时就拦住）
  // PROVIDER_POLICY_REJECTED：仅提示，后端已切换到备用模型
};
