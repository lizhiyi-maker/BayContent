# BayContent C 集成本地版

本地工作台使用 http://127.0.0.1:3001，API 使用 http://127.0.0.1:8001。数据库使用独立的 `baycontent_c`。

在仓库根目录安装 Python 3.11+ 与前端依赖。先启动本地 PostgreSQL，再执行：

```sh
python3 -m venv .venv
.venv/bin/pip install -e . -r api/requirements-dev.txt
createdb baycontent_c
cp .env.example .env
set -a
source .env
set +a
.venv/bin/python -m api.db
.venv/bin/python -m api.seed --demo
.venv/bin/python -m uvicorn api.main:app --host 127.0.0.1 --port 8001
```

在另一个终端的仓库根目录加载同一份 `.env`，执行 `.venv/bin/python -m api.worker`。再开一个终端，加载 `.env` 后执行 `cd web && npm ci && npm run build && npm run start -- --hostname 127.0.0.1 --port 3001`。

当前文本走 C 的离线模板和规则审查。图片走 Pillow 抠图、白底图和场景合成，输入适合浅色纯背景。样例商品原图为 C 提供的生成示意图。商品规格可从纵向或横向 CSV 导入，也可上传 XLSX 的原始工作簿。XLSX 读取首个可见工作表，第一行放表头。图片作为商品原图。macOS 版使用 Swift 和系统 Vision 离线识别带「字段、值」表头的清晰表格截图，识别结果需人工确认。PDF 和信息图渲染仍待接入。
