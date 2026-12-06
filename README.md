# BayContent 团队部署包

这个版本含 Next.js 前端、FastAPI API、后台 worker、C 的文案与图片模块，以及 PostgreSQL 迁移和样例资料。默认使用离线文案模板和本地图片合成，无需模型 API Key。

## 本机启动

准备 Node.js 22 或 24、npm、Python 3.11+ 和 PostgreSQL。先启动 PostgreSQL。下列命令适用于 macOS 或 Linux 的 Bash/Zsh，Windows 可使用 WSL。

在解压后的项目根目录执行：

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e . -r api/requirements-dev.txt
cp -n .env.example .env
createdb baycontent_c
```

如果已创建数据库，直接使用现有数据库。默认连接使用本地 Unix socket 和当前数据库用户名。如果本机需要密码或使用远程数据库，请在 `.env` 中填写 PostgreSQL 连接串，例如 `postgresql://用户名:密码@127.0.0.1:5432/baycontent_c`。

打开三个终端，都在项目根目录执行以下命令加载配置：

```sh
set -a
source .env
set +a
```

第一个终端初始化并启动 API：

```sh
.venv/bin/python -m api.db
.venv/bin/python -m api.seed --demo
.venv/bin/python -m uvicorn api.main:app --host 127.0.0.1 --port 8001
```

第二个终端启动 worker：

```sh
.venv/bin/python -m api.worker
```

第三个终端构建并启动网页：

```sh
cd web
npm ci
npm run build
npm run start -- --hostname 127.0.0.1 --port 3001
```

首次安装依赖和构建前端需要联网。启动后进入 [商品录入页](http://127.0.0.1:3001/products/new)，点击「载入演示资料」，再走上传、确认、生成、审核和 ZIP 导出。

## 部署配置与平台支持

- 本机端口为网页 `3001` 和 API `8001`。部署到其他地址时，请设置 `WEB_ORIGINS`、`API_PUBLIC_URL` 和 `NEXT_PUBLIC_API_BASE_URL`。修改 `NEXT_PUBLIC_*` 后需要重新构建网页。
- 规格支持 CSV 与 XLSX。表格截图识别依赖 macOS Vision 和 Swift 工具链。Linux 和 Windows/WSL 可使用 CSV、XLSX 或手动补录。商品图片合成适用于浅色纯背景。
- 需要云端文案时，模型配置放在服务端的 `LLM_API_KEY`、`LLM_API_BASE` 和 `LLM_MODEL`。当前交付配置面向本地演示，公开试用前需要商家身份认证和数据隔离。
- 项目方案与协作分工在 [docs/README.md](docs/README.md)，接口契约在 [contracts/openapi.yaml](contracts/openapi.yaml)。
