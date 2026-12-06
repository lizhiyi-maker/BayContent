# BayContent web

Next.js（App Router）+ TypeScript + Tailwind + shadcn/ui。实施依据见仓库根目录的 `03-成员A-前端实施方案.md`。

## 运行

```bash
cp .env.example .env.local   # 默认 NEXT_PUBLIC_USE_MOCK=true
npm install
npm run dev                  # http://localhost:3000，predev 会先跑 scripts/sync-mock.mjs
```

| 命令 | 作用 |
| --- | --- |
| `npm run dev` / `build` / `start` | 开发 / 构建 / 运行 |
| `npm run typecheck` | `tsc --noEmit` |
| `npm run lint` | ESLint |

## mock 模式

`NEXT_PUBLIC_USE_MOCK=true` 时所有数据来自 `lib/mock`，不发任何网络请求。
mock 是内存状态机（`lib/mock/store.ts`），状态存在 sessionStorage：刷新页面不丢进度，关掉标签页才重置；顶部「重置 mock」可随时回到初始状态。
所有示例数据（洞察卡摘录、作者、图片）都是占位，不是真实内容。

演示商品在 mock 里预置了三条亮点链路的起点：
- **风险**：美国站 `bullets[2]` 含 “Antibacterial rate 99.9%”，是 1 个阻断；改掉这句后阻断消失才能审批
- **过期**：确认页把宽度 24 改成 26 → 两份文案和两张信息图变「已过期」→ 工作台重新生成 → 重新审批
- **图片**：日本站 provider_b 的场景图保真未通过，选定按钮禁用（直接调用会返回 409 `FIDELITY_BLOCKED`）

## 切到真实 API

```bash
NEXT_PUBLIC_USE_MOCK=false
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000   # B 的后端
NEXT_PUBLIC_DEMO_USER_TOKEN=<与 B 约定的演示 token>
```

- 所有请求带 `Authorization: Bearer <token>`；非 2xx 统一转换为 `ApiError { status, code, message, action }`。
- 导出和 ZIP 用带 token 的 fetch 取回 blob 再下载（`<a href>` 带不上 Authorization）。
- 浏览器跨域访问后端：B 需要允许 web 的来源、`Authorization` 与 `Content-Type` 请求头，并正确响应 OPTIONS 预检（见 03 第 7 节第 21 条）。
- 已验证的只是 web 一侧：对一个按 01 路由包装 mock 状态机的临时 HTTP 桩跑通了全流程。**还没有对 B 的真实后端联调过。**

## 目录

见 03 第 3 节。`lib/api.ts` 是唯一的数据入口。
