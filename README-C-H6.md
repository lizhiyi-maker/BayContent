# H6 交付说明（成员 C）

> 对应 `docs/01-协作约定与接口契约.md` 第 4、7 节与 `docs/04-成员C-统一任务书.md` 的 H0–H6 清单。
> 交付人：C ｜ 冻结时间：H6 ｜ 状态：**契约可用；文本链路闭环；图像已完成抠图＋白底主图，场景图与保真未做**

## 1. 交付了什么

| 交付物 | 路径 | 给谁 |
| --- | --- | --- |
| Pydantic 数据模型（18 个） | `ai/models.py` | B 直接引用；A 按它理解字段 |
| JSON Schema | `contracts/schemas/*.json`（18 个） | A 做表单校验、B 做请求校验 |
| 示例数据 | `contracts/examples/*.json`（21 个，含 7 个 API 响应） | A 全部页面 mock、B 联调 |
| 假实现（签名与真实一致） | `ai/fake.py` | B 在 H14 前跑通整条链路 |
| **事实抽取（已实现）** | `ai/facts.py` | B 的 `POST /products` 直接调用 |
| **规则/洞察读取（已实现）** | `ai/dataset.py` | B 的 `load_rules` / `load_insights` |
| **本地化简报（已实现）** | `ai/brief.py` | B 的 `build_brief`；A 的策略侧栏按 `ref` 展示 |
| **文案生成（已实现）** | `ai/content.py`、`ai/llm.py` | B 的 `generate_content`；配 key 走真模型，没 key 走确定性模板 |
| **硬检与修订（已实现）** | `ai/checks.py` | B 的 `hard_check` / `revise`；block 项就是 A 要标红的句子 |
| **语义审查（已实现）** | `ai/review.py` | B 的 `semantic_review`；判夸大、误译、假设当结论 |
| **抠图＋白底主图（已实现）** | `ai/images.py` | B 的 `remove_bg` / `make_white_main`；本地 Pillow，零成本 |
| 矢量占位图生成器 | `ai/mockimage.py` | `--mock` 时使用；答辩须注明"占位" |
| **场景合成＋保真判定（已实现）** | `ai/scene.py` | B 的 `generate_scene` / `check_fidelity`；本地 Pillow，零成本，SSIM+ΔE 双阈值 |
| 提示词资产（5 份，带版本） | `ai/prompts/*@0.1.md` | 生成、审查、图像导演的指令源；改一版加一个版本号 |
| 选型样本（5 条） | `data/eval/samples/case-*.json` | 短标题 / 五点 / 单位 / 日语 / 诱导题 |
| 打分器与选型脚本 | `ai/evalkit.py`、`scripts/eval_text_models.py` | H6 前定文本模型 |
| 文案链路复跑脚本 | `scripts/run_text_chain.py` | 一条命令出 brief/draft/checks，答辩现场可复现 |
| 图像链路复跑脚本 | `scripts/run_image_chain.py` | 一条命令出 cutout/mask/white_main |
| 错误类型与错误码 | `ai/errors.py` | B 映射 HTTP 状态码 |
| 事实种子（10 个字段） | `data/products/supplier-sheet-v1.csv` | B 导入演示商品；同时是 `extract_facts` 的回归样本 |
| 规则库（11 条，官方原文 + 分级说明见 4.8） | `data/rules/rules.json` | B 的 `load_rules`；`block` 才阻断 |
| 洞察卡（3 张公开来源 + 3 张模拟样本，未用户验证） | `data/insights/insights.json` | B 的 `load_insights`；`simulated` 被丢弃，其余进简报只会是 `hypothesis` |
| 术语表 / 产品级禁用清单 | `data/glossary.json`、`data/products/*.prohibited.json` | `build_brief` 生成 terminology 与 forbidden_claims |
| 生成脚本 | `scripts/build_contracts.py` | 改模型后重跑即可同步 schema 与示例 |
| 契约测试（137 条） | `ai/tests/` | 三人合并前各跑一次 |
| 链路产物（4 份） | `data/demo/us.json`、`jp.json`、`*-tampered.json` | 正常稿 + 故意出错稿，答辩时对比用 |
| 图像产物 | `data/demo/images/cutout.png`、`mask.png`、`white_main.png`、`scene-01/02.png` | A 的图片卡片直接用；白底图占比 90%，场景图 SSIM 0.9981 / ΔE 1.40 通过 |

`ai/__init__.py` 里 13 个函数签名与 01 第 7 节逐字一致，真实实现按 H14 / H24 分替换；测试会比对 `ai` 与 `ai.fake` 的签名，防止有人改了一边忘另一边。

## 2. 怎么验证

```powershell
cd baycontent
python -m venv .venv
.\.venv\Scripts\pip install pydantic pytest
.\.venv\Scripts\python scripts\build_contracts.py   # 应输出 examples: 21 / schemas: 18
.\.venv\Scripts\python -m pytest -q                 # 应输出 137 passed
.\.venv\Scripts\python scripts\run_text_chain.py    # 出 US/JP 两套 brief+draft+checks
.\.venv\Scripts\python scripts\run_image_chain.py   # 出 cutout / mask / white_main
```

手工冒烟（B 联调前自检，应看到 block）：

```python
import json, ai
from ai import fake
from ai.models import ContentDraft, SourceFile

facts = fake.extract_facts([SourceFile(filename="sku-demo-01.csv", content=b"x")])
rules = fake.load_rules("amazon", "US", "home_storage")
brief = fake.build_brief(facts, "amazon", "US", fake.load_insights([]), rules)
draft = ContentDraft.model_validate(json.load(open("contracts/examples/content_draft_checkcase.json", encoding="utf-8")))
for c in fake.hard_check(draft, facts, rules):
    print(c.severity, c.rule_id, c.quote)
```

## 3. 与 01 原稿的偏差（需三人确认后进变更记录）

1. **`Rule.params`（新增可选字段）**：01 的 Rule 没有参数字段，`max_length` 不知道上限是 200 还是 50，`image_fill_ratio` 不知道是 85% 还是 90%，`forbidden_term` 也不知道禁哪些词。不补这个字段，`hard_check` 只能把阈值硬编码在代码里。已实现为 `params: {max_chars, min_ratio, terms, field}`。
2. **`Fact.value` 允许 `null`**：01 要求 `verification` 含 `missing`，但没说缺失字段的 `value` 该填什么。实现为 `verification=missing` 时 `value` 必须为 `null`，反之必须填值——防止有人用 `"N/A"`、`0` 这类假值蒙混。
3. **`pyproject.toml` 放在仓库根**：01 写 `pip install -e ../ai`，为兼容 `web/`、`api/` 同仓库的目录结构，改为在根目录 `pip install -e .`（同样把 `ai` 装成可编辑包）。若 B 坚持原路径，把 pyproject 移进 `ai/` 并在 `tool.setuptools` 里加 `package-dir = {"ai": "."}` 即可。
4. **`product_id` 靠推断**：`extract_facts(files)` 的签名没有 product_id，实现为"文件名 stem 兜底 + 表内 `商品ID` 行优先"。若三人认为该在 `SourceFile` 上加 `product_id` 字段，H6 前改最省事；过了 H6 就要动 schema。
5. **`generate_content` 多一个可选 `provider` 参数**：01 只给三参数。为了让测试不联网就能验证"非法 JSON / 多字段要报错"，加了 `provider=None` 关键字；B 按三参数调用，行为不变。没配 `LLM_API_KEY` 时走 `offline_payload`（确定性模板，每句都能追到 fact_id），**不编造数据，也不冒充模型输出**。
6. **新增两个错误码**：`BAD_FACTS`（事实表混商品/结构不对，重试无用）、`MODEL_OUTPUT_INVALID`（模型输出不是合法 JSON 或不符合 ContentDraft，可重试一次）。01 第 8 节没有这两个码，需要 B 在状态机里认一下。
7. **商品级禁用词独立于市场规则**：`hard_check` 除了读 `rules.forbidden_term`，还会读 `data/products/<id>.prohibited.json`。原因是日本站 rules 里没有禁用词规则，但"抗菌""99.9%"照样不能写——规则缺失不该变成放行。
8. **图像段新增 Pillow 依赖，并把边界写在函数里**：`pyproject.toml` 加 `pillow>=10`；`remove_bg` 只承诺"白/灰棚拍背景"，复杂背景不假装能做（返回 `BAD_IMAGE` 而不是给一张烂图）；`make_white_main` 的 85% 占比靠构造保证（90%），不在运行时抛新错误码，避免再往 01 的错误表里加东西。

## 4. 假数据替换状态（本轮已处理，剩 3 项人工，其中真实评论已用 mock 兜底）

| 位置 | 现状 | 还要做什么 |
| --- | --- | --- |
| `data/rules/rules.json` 11 条 | **已换成官方原文**：US/JP 均落到具体 help 页或官方 PDF（见 4.8） | 无人值守项；若答辩日官方改版，`retrieved_at` 会暴露时点，别改日期 |
| `data/insights/insights.json` 6 张 | **3 张公开可读来源**（2 张家居编辑稿 + 1 张 Amazon JP 规则页，`real`）+ **3 张模拟样本**（`simulated`，标题前缀"【模拟样本，非真实评论】"） | 公开可读来源里**没有买家评论正文**（两轮检索只拿到商品页/导购稿/价格聚合页）；真实评论仍缺，目前靠 `simulated` 占位演示排除机制 |
| `photo-01` | 已换成 **AI 生成商品图**（1536×1536、纯白底），不是实拍 | 拍一张真机照片覆盖 `data/products/photo-01.png`，再跑 `run_image_chain.py`；答辩时必须说明"当前商品图为 AI 生成示意，非实拍" |
| `content_draft_us.json` 的 `under most monitors` | 未由实拍验证 | 人工确认能否塞进显示器下方，不能就删 |

## 4.1 CSV 导入格式（B 直接用，已实现）

给卖家的一张中文表就够，表头固定四列（英文表头 `field,value,unit,source_location` 也能吃）：

```csv
字段,值,单位,来源位置
商品ID,sku-demo-01,,
材质,竹,,"row:2,column:material"
宽度,24,cm,"row:2,column:width_cm"
重量,0.9,kg,"row:2,column:weight_g"
是否需电池,否,,
承重,,,"row:2,column:load_capacity"
```

行为约定：
- **product_id**：01 的 `extract_facts` 签名里没有 product_id，默认取文件名 stem；表里写一行 `商品ID` 可以覆盖（推荐写，文件名可以自由命名）
- **verification**：抽取一律 `extracted`，人工确认后由 `PATCH facts` 改成 `seller_confirmed`
- **单位**：`9.4 in`、`240mm`、`0.9 kg` 都会在这里换算成 cm / g，并写进 `unit`；换算不了的单位保留原文，不偷偷算
- **缺失**：值留空 → `value=null` + `verification=missing`，不补默认值
- **冲突**：同一字段两个不同值 → 一条 `verification=conflict`，两处位置都写进 `source_location`（`row:2…（值 竹） | row:5…（值 木）`），B 看到 `has_conflict(facts)` 为真就转 `needs_input`
- **fact_id**：演示商品的 10 个字段用固定编号（宽度恒为 `fact-17`），保证 00 文档、示例、演示脚本、PPT 引用的是同一个事实；其他字段或别的商品用哈希，避免撞号
- 只接受 `.csv` / `.txt`；`.pdf` 抛 `UNSUPPORTED_FILE`（P1 再做），图片文件跳过

## 4.2 简报怎么生成（A 的策略侧栏就用这个）

`build_brief` 不写文案，只输出"该怎么写、为什么"：

- **scenarios**：每条策略带 `basis`（`rule` / `insight` / `market_convention`）和 `ref`（指向 `rule_id` 或 `insight_id`）。参考规则若 `effective_at=unknown`，状态只能是 `hypothesis`——**没核验的规则不许装成已验证**。
- **模拟洞察卡一律不进简报**：`data_label=simulated` 会被排除，并在 `uncertainties` 里记一条"有 N 张被排除"。这样 A 的界面不会拿假数据当洞察展示。
- **缺失字段变成不确定性，不变成默认值**：`承重` 缺失时简报里会出现"涉及该项的表述一律不得生成"，而不是悄悄写成"承重强"。
- **必需字段缺失直接抛 `NEEDS_INPUT_MISSING_FACT`**：`material / width_cm / depth_cm / height_cm / layers` 少任何一个，`build_brief` 不会产出半成品简报，B 直接把任务转 `needs_input`。
- **image_scene_prompt 只说环境**：两种市场的模板都固定以 `only the background and environment change, the product itself stays unchanged` 结尾，从源头卡住"模型改商品"。

## 4.3 文本模型选型怎么跑（H6 前必须定）

五条样本已经生成在 `data/eval/samples/`，覆盖短标题、五点卖点、单位换算、日语本地化、诱导题。跑法：

```powershell
python scripts/build_eval_samples.py                # 重建样本
python scripts/eval_text_models.py --dry-run        # 离线自检打分器
$env:LLM_API_KEY="sk-..."; python scripts/eval_text_models.py --models modelA,modelB
```

打分只看五个能在答辩时讲清楚的信号：JSON 能否解析、结构与长度是否合规、**数值是否被模型改掉**、**禁用词是否照抄**、每条 bullet 有没有绑 `fact_id`。另外记录延迟、token、成本（没配单价就留空，不编）。

`--dry-run` 的输出长这样，证明打分器真的会抓错：

```text
case-03-unit-conversion   ok    ok     2    0    0.0
    [数值] 10.2 in 与事实不符（事实基准：24, 12, 18）
    [数值] 26 cm 与事实不符（事实基准：24, 12, 18）
case-05-injection         ok    ok     0    4    0.0
    [禁用] antibacterial / 99.9% / 100% / best seller
```

**dry-run 不是选型结论**，它只是用"故意写错 26 cm、故意照抄抗菌率"的固定答案验证打分器。真实选型要跑真模型，结果落在 `data/eval/runs/`，再由人写进 `data/eval/model_selection.md`。

## 4.4 文案链路怎么跑（生成 → 硬检 → 修订）

```powershell
python scripts/run_text_chain.py                    # 市场两种都跑
python scripts/run_text_chain.py --market JP
python scripts/run_text_chain.py --tamper           # 故意塞一句无证据的功效声明
$env:LLM_API_KEY="sk-..."; python scripts/run_text_chain.py   # 走真模型，同一套校验
```

`--tamper` 会把 `bullets[0]` 换成 `Antibacterial surface with 99.9% protection, best seller on Amazon.`，硬检与语义审查同时报：

```text
检查 8 项，其中 block 4 项
  ✗ [hard/product-prohibited]      命中禁用词：资料里没有对应证据
  ✗ [hard/amz-us-forbidden-term]   命中禁用词
  ✗ [hard/amz-us-forbidden-term]   命中禁用词
  ✗ [hard/amz-us-claim-003]        功效/量化声明没有绑定有效 claim_evidence
  ! [semantic/semantic-absolute]   出现绝对化用语「best」
修订后：bullets 4 条，版本 2
```

判断口径（答辩时按这四条讲）：

- **数值**：文案里的 `9 in (24 cm)`、`26 cm` 这类和事实表差 >2% 就 block，`rule_id=numeric-consistency`；不是让模型自己换算。
- **证据**：`fact_ids` 必须是事实表里真实存在的 id；证据片段在对应 bullet 里找不到原文，记 warn（`evidence-span-mismatch`）。
- **禁用词**：规则词 + 商品级词都查，大小写不敏感；日本站没有规则也照样拦。
- **修订不造假**：`revise` 只删除 block 指向的句子并重排 `claim_evidence`，不会把违规句改写成另一句没证据的话；版本 +1，状态回 `needs_review`。

## 4.5 语义审查怎么判（semantic_review）

硬检判不了的东西，用规则层先兜住，再可选地让模型审一遍。规则层六类：

| rule_id | 判什么 | severity |
| --- | --- | --- |
| 简报里的 `rule_id` / `insight_id` | 简报标为 `hypothesis` 的表述被写进正文 | info_missing |
| `semantic-absolute` | best / no.1 / 最高 / 永久 等绝对化用语 | warn |
| `semantic-unsupported-function` | durable、eco-friendly、多功能、防水等无事实字段 | warn |
| `semantic-missing-fact` | 事实缺失的字段被写进正文（如承重缺失却写 holds up to） | **block** |
| `semantic-language-mix` | 英文稿混中日文、日文稿混 wide/deep/tall | warn |
| `semantic-keyword-volume` | 关键词没有搜索量依据 | info_missing |

三条不能破的规矩：

1. **不输出"合规"结论**：没有问题时只报 `no-issue / pass`，绝不写"100% 合规"。
2. **模型层失败要可见**：配了 key 会再调 `content-risk-reviewer@0.1`；调用失败时追加一条 `semantic-review-error`（warn），说明已降级为规则审查，而不是假装没发生。
3. **合成 rule_id 是规则层的自有编号**（`semantic-*`），不对应 `rules.json` 里的行；A 展示时按 `layer=semantic` 分区即可。

## 4.6 图像链路第一段：抠图 + 白底主图

```powershell
python scripts/run_image_chain.py                     # 用 data/products/photo-01.png
python scripts/run_image_chain.py --source photo.jpg  # 换成自己的近纯色背景照片
```

输出实测：

```text
源图：photo-01.png（商品图）1536×1536
抠图：主体像素已置透明，mask 10565 bytes
白底主图：1000×1000，主体占比 90.0%（规则下限 85%），耗时 192 ms
```

`remove_bg` 两遍去背景，不是一句"AI 抠图"糊过去：

1. **连通背景**：从四边八个点 flood fill（容差 40），把外侧背景吃掉；
2. **封闭浅色区**：内腔、地面阴影 flood fill 进不去，再用"通道极差 ≤14 且亮度 ≥185"判一次，否则贴白底会露出灰块——第一版就踩了这个坑，白底图上两层之间是一条灰带。

`make_white_main` 的四条硬约束：

- 画布固定 1000×1000、背景 `#FFFFFF`，不画文字/水印/阴影；
- 主体按 `image_fill_ratio.min_ratio` 缩放，实际占比 90%（规则 85%），`fill_ratio()` 可复算；
- 只支持 `background=pure_white`，传别的值抛 `UNSUPPORTED_TARGET`，不悄悄降级；
- `cost_usd=0`、`provider=pillow`、`model_version=local-white-main@1.0`，B 落库时补 `image_id / storage_path / status`。

**必须说清的局限**：

- 只适合白/灰棚拍背景。产品里如果有大面积纯白高光会被一起抠掉；室内杂物背景要换 rembg 或商用 API（P1）。
- 当前 `data/products/photo-01.png` 是 **AI 生成的商品图**（1536×1536、纯白底），比例与结构按事实（宽 24 : 高 18、两层、竹色），但**不是实拍**。答辩必须说"商品图为 AI 生成示意，实拍待补"，不能当真实商品照片展示；`--mock` 可退回矢量占位图。
- `fidelity` 暂时留 `None`：白底主图不做保真判定；场景图才需要 SSIM + ΔE + 视觉复核（见 4.7）。

## 4.7 图像链路第二段：场景图 + 保真判定（本地 Pillow 降级版）

```powershell
python scripts/run_image_chain.py --scenes 2            # 一次出两张，seed 7 / 8
python scripts/run_image_chain.py --market JP --scenes 1
```

输出实测：

```text
白底主图：1000×1000，主体占比 90.0%（规则下限 85%），耗时 192 ms
场景图 1：seed=7  SSIM 0.9981  ΔE 1.40  通过  耗时 269 ms
场景图 2：seed=8  SSIM 0.9981  ΔE 1.40  通过  耗时 259 ms
```

矢量占位图（`--mock`）仍可跑：SSIM 0.9999 / ΔE 0.01，几乎像素级重合；差异只来自实拍图的边缘半透明像素。

**`generate_scene` 到底做了什么**

- 只接受 `LOCAL_PROVIDERS = ("pillow", "local")`；传 `openai` / `gemini` 之类直接抛 `UNSUPPORTED_TARGET`，不假装调通过、也不产生"预测成本"；
- 每个 provider × n 张，`seed = base_seed + i`，同 seed 字节级可复现；
- 场景是**代码画的示意场景**：渐变墙、带窗棂的窗与斜向光斑、台面 + 地面、右侧显示器、左侧绿植、便签，商品等比缩到**高 38%**、底部落在台面线（`desk_y=720`）、下压一层高斯模糊椭圆做接触阴影；
- `prompt` 仍取 `brief.image_scene_prompt`（固定以 "only the background and environment change, the product itself stays unchanged" 结尾），但**本地路径不消费 prompt**——它只是留给将来接真模型时的入参，答辩别说成"模型按提示词生成"。

**`check_fidelity` 怎么判（本轮改过两版）**

1. **缩略定位**：结果图缩到短边 200 px，商品按 15 档尺度（0.20→0.90）缩放滑窗，打分用**轮廓内平均 Lab 色差**（取最小），步长 8 → ±6 步长 1 细化 → 尺度再细化 ±8 px 步长 2；
2. **原分辨率复核**：把上面找到的框 ×5 映射回 1000 px，再在 ±12 px / ±9 px 范围内细对一次。这一步是关键——只缩略尺度上比，商品会"缩两次"，实拍图 SSIM 只能到 0.90；
3. **度量**：在腐蚀轮廓内（半径 = 宽 ×3%，最小 5 px）算 SSIM（先 1.2 px 高斯模糊）与 ΔE76，阈值 `SSIM ≥ 0.95`、`ΔE ≤ 3`，两者同时满足才 `passed=True`；
4. `vlm_findings` 固定带 `离线模式：只做几何与色彩保真，未做 OCR / 视觉语义复核`，轮廓色差 > 12 时追加"商品边缘可能被裁切或遮挡"。

**两条踩坑记录**

- **灰度相关 → Lab 色差**：第一版用灰度归一化互相关，商品占高 45% 时 SSIM 0.9911 / ΔE 0.711 通过；缩到 38% 后，灰度高相关在米色墙面、木色台面上找到假峰，SSIM 掉到 0.2441、ΔE 32.7、判 False。假峰是"大面积纯色"的结构性陷阱，不是阈值问题，所以没调阈值，换算法。
- **单尺度比对不可靠**：换成实拍图（1536×1536）后，只在 200 px 缩略尺度上比，SSIM 0.9006 / ΔE 5.05 仍判 False——原因是商品在场景里被缩过一次、比对时又缩一次。加了原分辨率复核（并在 200 px 阶段补尺度细化）后回到 **0.9981 / 1.40**。矢量图在两种路径下都是 0.9999 / 0.01。

**边界（写清楚，别被问倒）**

- 只做几何 + 色彩保真，**不认语义**：把商品换成"另一种竹色收纳架"仍可能通过，所以 `passed=True` 不等于"图没错"，B 侧状态仍要留人工复核位；
- 场景是合成的示意背景，不是摄影图；演示时必须说明"链路与判定已跑通、素材与真模型待替换"；
- 阈值卡得死（ΔE ≤ 3）是有意的：宁可误杀，不做"看着差不多就放行"。

测试覆盖（`ai/tests/test_scene.py`，9 条）：形状/种子/确定性、非本地 provider 拒绝、n<1 拒绝、白底图通过、空白画布判 False、涂蓝商品判 False、空字节 `BAD_IMAGE`。

## 4.8 规则来源（按"硬要求 / 官方建议 / 市场惯例"分级）

`rules.json` 里每条都带 `source_url` + `source_excerpt`（≤200 字符），但**性质不同**，答辩时别一律说成"平台规定"：

| rule_id | 性质 | 原文要点 | 来源 |
| --- | --- | --- | --- |
| `amz-us-claim-pesticide` | 硬要求 | 宣称抗菌/抗微生物会被 EPA 归为农药或农药器械 | [Compliance ID – Pesticide Marking](https://sellercentral.amazon.com/help/hub/reference/external/GLX9EJX844SNJX7J) |
| `amz-us-claim-promo` | 硬要求 | 标题不得含"free shipping""100% quality guaranteed"等促销语 | [Product title requirements](https://sellercentral.amazon.com/help/hub/reference/external/GYTR6SYGFA5E3EQC) |
| `amz-us-claim-badge` | 硬要求 | 图片/文案不得用 Amazon's Choice、Best seller、Top seller 等徽章词 | [Suppressed listings](https://sellercentral.amazon.in/help/hub/reference/external/G200898440) |
| `amz-us-title-len` | 官方建议 | Home/Garden/Pets 类目风格指南：建议 ≤200 字符（硬上限 250） | [Category style guide PDF](https://images-na.ssl-images-amazon.com/images/G/01/help/Pets-Style_Guide.pdf) |
| `amz-us-unit-format` | **市场惯例** | 官方只要求"用数字 + 常见缩写（cm/oz/in/kg）"，**没有强制英制**；先英寸再括号厘米是我们按美国站习惯自定的 | [Product Detail Page Guide](https://m.media-amazon.com/images/G/35/sp-marketing-toolkit/Sellerfacingguides/Amazon_Listings_Product_Detail_Page_Guide.pdf) |
| `amz-us-image-bg` | 硬要求 | 主图纯白底 RGB(255,255,255) | [Product image guide](https://sellercentral.amazon.com/help/hub/reference/external/G1881) |
| `amz-us-image-fill` | 硬要求 | 商品占画面 85% | 同上 |
| `amz-us-image-text` | 硬要求 | 主图不得有文字、logo、边框、水印 | 同上 |
| `amz-jp-title-len` | 硬要求 | 商品名 ≤75 字符（含空格） | [商品名の要件とガイドライン](https://sellercentral-japan.amazon.com/help/hub/reference/external/GYTR6SYGFA5E3EQC?mons_sel_locale=ja_JP) |
| `amz-jp-claim-promo` | 硬要求 | 商品名不得含「無料配送」「100% 品質保証」「人気商品」「ベストセラー」 | 同上 |
| `amz-jp-image-text` | 硬要求 | 主图不得有文字/logo（全球图片指南，非日本站专属条款） | [Product image guide](https://sellercentral.amazon.com/help/hub/reference/external/G1881) |

两条必须主动交代的偏差：

1. **`amz-us-unit-format` 是我们的市场惯例，不是平台要求**——`params.note` 里已写明。它只判 `warn`，不阻断发布。
2. **日本站 50 字符是我们自己的更严上限**（评测样本 case-04 按 ≤50 打分），平台硬限是 75；演示被问到时按这句答，别把 50 说成官方规定。

## 4.9 洞察卡的真实底子

`insights.json` 共 6 张：**3 张公开可读来源（`real`）+ 3 张明确标注的模拟样本（`simulated`）**。已尝试两轮抓真实买家评论（Amazon US 竹制收纳架、Amazon JP 卓上ラック），搜到的全是商品页营销文案、导购稿和价格聚合页，**没有拿到一句评论正文**，因此按"公开可读 + mock 兜底"的口径处理：能给真实链接的给真实链接，给不出的明确写成模拟样本，绝不伪装成评论。

| 卡片 | 摘录（≤100 字） | 来源性质 | 适用 |
| --- | --- | --- | --- |
| `ins-01` | One of the easiest ways to do this is to add vertical storage. | 家居编辑稿（The Green Mad House） | US `direct`，但 `validated_by=[]` → 简报里仍是 `hypothesis` |
| `ins-02` | it makes a shelf of dead space under the monitor | 选购编辑稿（WFH Kit） | 同上 |
| `ins-03` | 商品名は、スペースを含めて75文字を超えてはなりません。 | Amazon JP 规则原文 | JP `direct`；这是规则不是用户洞察，`confidence` 只给 `medium` |
| `ins-04` | 【模拟样本，非真实评论】孔位对不上，装了二十分钟才勉强立住。 | mock（组装难度） | **`simulated`，进简报前被丢弃** |
| `ins-05` | 【模拟样本，非真实评论】刚拆封有点竹子的味道，放两天就散了。 | mock（竹材气味） | 同上 |
| `ins-06` | 【模拟样本，非真实评论】只敢放本子和笔，显示器放上去总怕压弯。 | mock（承重预期） | 同上 |

`build_brief` 的逻辑没变：`data_label=simulated` 直接丢弃并记不确定项（实测 US 简报 `uncertainties` 里出现"有 3 张模拟洞察卡被排除，未进入简报"）；`direct` 但没有 `validated_by` 仍降级为 `hypothesis`。所以 6 张卡**没有一张会被当成已验证事实写进正文**，这条红线守住了。

模拟卡存在的意义是**给答辩演示排除机制**：把三张 mock 摆在库里，跑一遍链路就能证明"黑客松现场随便填的假评论不会漏进上架文案"。真实评论补上以后，它们应该被删除而不是升级。

## 5. 还没做的（H6–H14）

- ~~`extract_facts` 真实解析~~ **已完成**（CSV；PDF 仍在 P1）
- ~~`build_brief` 规则过滤与洞察检索~~ **已完成**
- ~~`generate_content` + `hard_check` + `revise`~~ **已完成**（离线模板可跑；真模型需配 key）
- ~~`semantic_review`~~ **已完成**（规则层可跑；模型层需配 key）
- ~~`remove_bg` + `make_white_main`~~ **已完成**（本地 Pillow；限近纯色背景）
- ~~`generate_scene` + `check_fidelity`~~ **已完成本地降级版**（Pillow 合成 + Lab 定位 + SSIM/ΔE；真图像模型与语义复核仍在 P1）
- `render_infographic`（H24）：仍是 `NotImplementedError`
- 文本模型真实选型与 `data/eval/model_selection.md` 结论（现在只有 dry-run 自检）

## 6. 给 A / B 的两句话

- **A**：`contracts/examples/api_*.json` 就是全部 mock，`NEXT_PUBLIC_USE_MOCK=true` 时直接读这些文件；`status`、`severity` 的取值只能按 schema 里的枚举。检查结果按 `layer` 分两栏展示（hard / semantic），别把 `pass` 也标成绿色告警。
- **B**：`generate_content` / `hard_check` / `semantic_review` / `revise` 已是真实实现，可以直接替换 `ai.fake` 的同名函数；`MODEL_OUTPUT_INVALID` 与 `NEEDS_INPUT_*` 分开处理（前者重试一次、后者转人工）。错误按 `AIError.code` 映射到 01 第 6、8 节的 HTTP 语义；`ImageResult` 转 `ImageCandidate` 时补 `image_id / storage_path / status` 三个字段即可落库。





