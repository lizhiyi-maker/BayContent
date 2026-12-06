# BayContent 本地联调

需要 Node.js 22 或 24、npm、Python 3.9+ 和本地 PostgreSQL，推荐使用独立的本地演示数据库。在项目根目录运行前两段命令。

## 数据库与 API

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r api/requirements-dev.txt

createdb baycontent
cp .env.example .env
set -a
source .env
set +a
python -m api.db
python -m api.seed --demo
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

`DATABASE_URL` 默认使用本机 PostgreSQL Unix socket 和当前系统用户名，可在 `.env` 中替换成你的 Postgres 连接串。`api.seed` 会从项目根目录下的 `data/rules` 和 `data/insights` 导入 JSON 或 YAML。没有数据文件时，`--demo` 会仅创建本地商品和示例事实。

## Worker

另开终端，在项目根目录运行。

```bash
source .venv/bin/activate
set -a
source .env
set +a
python -m api.worker
```

`USE_FAKE_AI=true` 优先调用 C 的 `ai.fake`。当整个 `ai` 包尚未提供时，使用 B 的本地 CSV 和文本联调模拟。模拟模式使用少量确定性模板，并在内容和导出包里标记来源。实拍图可接收和显示，生成图片需要成员 C 的图像模块。加入 C 的目录后按其打包方式安装 `ai`，导入 `data/`，并设置项目所需的模型环境变量。

## 前端

另开终端，在项目根目录运行。

```bash
set -a
source .env
set +a
cd web
npm ci
npm run build
npm run start -- --hostname 127.0.0.1 --port 3000
```

打开 [示例商品确认页](http://127.0.0.1:3000/products/sku-demo-01/confirm)。前端通过 API 读取 Postgres 中的示例商品和任务。前端公开的演示令牌需要与 API 侧设置一致。改动 `NEXT_PUBLIC_*` 后重新构建。

## 验证幂等入队

在第一次生成前，或使用刚初始化的演示数据库，依次运行以下命令。

```bash
export BAYCONTENT_JOB='{"product_id":"sku-demo-01","product_version":1,"kind":"content","targets":[{"platform":"amazon","market":"US"},{"platform":"amazon","market":"JP"}],"idempotency_key":"sku-demo-01:v1:content:amazon-JP,amazon-US"}'

curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8000/jobs \
  -H "Authorization: Bearer ${DEMO_USER_TOKEN:-demo-token}" -H 'Content-Type: application/json' \
  --data-raw "$BAYCONTENT_JOB"

curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8000/jobs \
  -H "Authorization: Bearer ${DEMO_USER_TOKEN:-demo-token}" -H 'Content-Type: application/json' \
  --data-raw "$BAYCONTENT_JOB"
```

两个响应都是 `202`，返回相同的 `job_id`。任务状态通过 `GET /jobs/{job_id}` 查看。

使用默认演示令牌启动 API 和 worker 后，运行以下测试。测试会写入单独的样例商品，适用于本地演示库。

```bash
python -m pytest -q api/tests
openapi-spec-validator contracts/openapi.yaml
```

## 新版接口与配置

- 工作台和审核页通过 `GET /jobs/{job_id}/artifacts?scope=product` 查看各市场的最新文案。省略 `scope` 仍只读取该任务。
- `POST /jobs/{job_id}/retry` 重新排队失败任务，保留已完成节点。商品版本过期时，请按最新事实发起新任务。
- `AI_CALL_TIMEOUT_SECONDS` 设置每次模型调用的超时，默认 90 秒。worker 每个节点最多自动尝试三次。业务失败时，界面提供显式重试。
- 商品上传单文件上限 10 MB，附件合计上限 32 MB。CSV 需使用 UTF-8、唯一列名和等长数据行。
- 当前前端使用浏览器可读取的演示令牌。启动命令将 API 和前端绑定到本机。测试时可以通过 `BAYCONTENT_TEST_URL` 指定本地测试 API。
