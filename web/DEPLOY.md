# BayContent 部署说明（给接手部署的同学 / Agent）

Next.js 16 项目，演示数据全部走本地 mock，不需要后端。

## 1. 环境

- Node.js 20 LTS 或 22（`node -v` 确认 ≥ 20.9）
- 网络：`npm ci` 需要访问 npm registry；`next build` 会通过 `next/font/google` 下载 Geist / Noto Sans SC / Noto Sans JP，构建机需能访问 Google Fonts，否则 build 直接失败
- 不需要数据库、不需要外部图片服务（应用内的图都是内联 SVG data URI，封面页的资源都在 `public/cover/assets`）

## 2. 启动

```bash
npm ci
npm run build
npm start          # 默认 3000，可 PORT=8080 npm start
```

`npm run dev` 只用于本地调试，不要用来部署。

## 3. 最容易踩的坑：`.env.local`

`.env.local` 在 `.gitignore` 里，如果单独提交源码被漏掉，`USE_MOCK` 会变成 false，
应用会去请求 `http://localhost:8000` 的真实后端，四个页面全部没有数据。

必须保证 `.env.local` 存在，或用环境变量：

```
NEXT_PUBLIC_USE_MOCK=true
NEXT_PUBLIC_DEMO_MODE=false
NEXT_PUBLIC_DEMO_USER_TOKEN=demo-token
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

`NEXT_PUBLIC_*` 是**构建期内联**的：必须在 `npm run build` 之前设置，运行期再改无效。

## 4. 页面地址

- 主应用：`/` 重定向到 `/products/sku-demo-01/workbench`
- 四步：`/products/new` → `/products/sku-demo-01/confirm` → `/products/sku-demo-01/workbench` → `/products/sku-demo-01/review`
- 封面落地页：`/cover/index.html`（纯静态，主应用里没有入口链接，需要单独访问）

## 5. 目录说明

- `app/` `components/` `hooks/` `lib/` `styles/`：应用源码
- `public/cover/`：封面落地页，`index.html` + `assets/`（全部相对路径，整目录可搬）
- `.ui-craft/brief.md`：视觉与版式约定，改样式前先读（token、动效、约束都在里面）
- `scripts/sync-mock.mjs`：`predev` / `prebuild` 会调用，把 `../contracts/examples/*.json` 复制进 mock；目录不存在时只提示并继续，不影响构建

## 6. 本包已排除

`node_modules`、`.next`、`*.tsbuildinfo`、`public/cover/.taste-skill`（浏览器配置，92MB）、`public/cover/shots`（设计过程截图，未被页面引用）。

不要从别处把 Windows 上的 `node_modules` 拷进来，原生二进制不跨平台；解压后本机 `npm ci` 即可。
