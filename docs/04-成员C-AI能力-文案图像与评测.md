# 04 成员 C：AI 能力、文案图像与评测

> 先读 [01-协作约定与接口契约.md](01-协作约定与接口契约.md)。产品背景见 [00-产品方案-v2.md](00-产品方案-v2.md) 的第 3、4、4.1、9 节。

## 1. 你负责什么

- **负责的目录**：`ai/`（Python 包）、`data/`、`contracts/schemas/`、`contracts/examples/`
- 文案：事实抽取、本地化简报、平台文案生成、硬校验、语义审查、定向修订
- 图片：图像模型适配层、抠图、白底主图、场景生成与合成、保真校验、信息图
- 数据：商品资料包、规则库、知乎洞察快照、测试集
- 评测：与直译基线对比，以及保真拦截率；为路演提供数字

**不负责**：数据库、队列、HTTP 接口（B），界面（A）。`ai/` 中**不访问数据库，不读写全局状态**。

## 2. 依赖关系

| 别人依赖你 | 给谁 | 何时 |
| --- | --- | --- |
| `ai/models.py` 和导出的 `contracts/schemas/` | A 和 B | **H6** |
| `contracts/examples/`（每个对象和每个 API 响应） | A | **H6** |
| `ai/fake.py`（签名与真实函数一致） | B | **H6** |
| `data/rules`、`data/insights` 种子数据 | B | **H6** |
| 真实的文案函数，以及抠图加白底主图 | B | H14 |
| 场景图（2 个模型）和保真校验 | B | H24 |
| 直译基线结果（供 A 做对照显示） | A | H24 |
| 评测数字 | A（放进 PPT） | H40 |

| 你依赖 | 来自 | 何时 |
| --- | --- | --- |
| 演示商品的实拍图（自己拍或向商家要授权） | 团队 | H3 |
| 日语评审（线上即可） | 团队 | 赛前约好 |

## 3. 任务清单与验收标准

### H0–H6：契约、数据、选型
- [ ] `ai/models.py`：用 Pydantic 定义 01 第 4 节的全部对象，导出 JSON Schema 到 `contracts/schemas/`
- [ ] `contracts/examples/`：每个对象一份示例，每个 API 响应一份示例（A 用来做 mock）
- [ ] `ai/fake.py`：签名与 01 第 7 节完全一致，返回 examples 中的数据
- [ ] `data/products/`：5–10 个 SKU 资料包（CSV 加图片），演示商品为竹制两层收纳架，宽 24 cm；每份标注 real、anonymized 或 simulated
- [ ] `data/rules/`：20–40 条人工核对过的规则摘录（YAML 或 JSON，附 source_url 和原文摘录），包含“功效声明需要证据”、Amazon 主图背景等图片规则
- [ ] **知乎快照**：用知乎检索获取“小户型桌面整理、显示器下方空间、日本居家收纳”等主题，整理成 20–30 张洞察卡存入 `data/insights/`，记下检索时间，摘录 ≤100 字
- [ ] **模型选型**：文本模型用 5 个样例比较中英日质量和结构化输出的稳定性；图像模型用 5 张样图试 2–3 家，比较背景替换和局部重绘效果、耗时、单价、商用条款；把结论写进 `data/eval/model_selection.md`

**验收**：B 用 `ai.fake` 能跑通，A 用 examples 能渲染全部页面。

### H6–H14：文案主链路，抠图加白底主图
- [ ] `extract_facts`：CSV 用 csv 库解析；PDF（P1）用 pypdf；对每个字段标注 `source_location`；冲突标为 `conflict`，缺失标为 `missing`；**不推断证书和功能**
- [ ] `build_brief`：从洞察卡和规则生成简报，每条策略标注 `basis` 和 `ref`；来自知乎的场景在目标市场一律标为 `hypothesis`；同时产出 `image_scene_prompt`（只描述背景和环境）
- [ ] `generate_content`：使用结构化输出；每个声明都在 `claim_evidence` 中绑定 fact_id；单位换算**在代码中完成**，再把结果交给模型使用
- [ ] `remove_bg`：开源抠图模型（如 BiRefNet、rembg）或云端 API，输出 RGBA 和蒙版
- [ ] `make_white_main`：纯白背景，按规则调整商品占比和边距，输出合规尺寸，**全程不调用生成模型**
- [ ] 提示词资产放在 `ai/prompts/`，带版本号：`product-fact-extractor`、`market-localizer`、`platform-content-writer`

**验收**：用演示商品跑出的美国和日本两份文案，所有数字和材质都能在 fact 中找到；白底主图背景检查结果为纯白。

### H14–H24：校验、修订、场景图、保真
- [ ] `hard_check`（代码实现）：长度、必填项、数值与单位跟 fact 一致（反向换算核对）、fact_id 是否存在、禁用词
- [ ] `semantic_review`（模型实现）：夸大、误译、场景不当、**证据不足以支持结论**；输出包含原句、规则 ID、所缺证据、建议；提示词资产为 `content-risk-reviewer`
- [ ] `revise`：只改失败的字段，修订后再次核对数值类事实是否被改动
- [ ] `ImageProvider` 适配层：`ai/image/providers/*.py`，接口为 `name / capabilities / run(task)`；每个 provider 记录 model_version、prompt、seed、cost、latency；可重试的错误抛 `AIError(retryable=True)`
- [ ] `generate_scene`：用蒙版做背景替换或局部重绘，生成后**把原商品像素合成回去**，再统一边缘和阴影；提示词资产为 `product-image-director`（只描述环境，禁止描述或改动商品）
- [ ] `check_fidelity`：比较蒙版区域的 SSIM、色差 ΔE、感知哈希；再用视觉模型检查是否多出部件、层数或数量是否变化、比例是否失真；**超过阈值即 `passed=false`**
- [ ] 准备约 10 张“故意改动商品”的反例图（改层数、改颜色、加配件），用来校准阈值
- [ ] 跑一遍直译基线（同一模型，直接翻译加单次生成），结果放进 `contracts/examples/baseline_*.json`

**验收**：“抗菌 99.9%”用例被 `hard_check` 或 `semantic_review` 判为 block，并给出安全改写；10 张反例中被拦截的比例达到预期，误报情况有记录；美日两个市场的场景图各有 2 个模型的候选结果。

### H24–H32：信息图与评测
- [ ] `render_infographic`：用 Pillow 和 Noto Sans CJK 绘制尺寸线和卖点文字，**所有文字由代码渲染**；`depends_on_facts` 列出图上全部数字对应的 fact
- [ ] 评测：10 SKU × 2 个市场，外加约 20 条注入的错误样例，模型和资料与基线保持一致：
  - 事实篡改数（目标为 0）、证据覆盖率、风险检测的召回率和误报率
  - 本地化质量盲评（请日语评审；没有评审就在报告中注明）
  - 图片：保真拦截率和误报率，按模型统计可用率、每张耗时、每张成本
- [ ] 把结果写进 `data/eval/report.md`，标注是否为实测，并给出样本量

**验收**：报告中每个数字都能对应到原始结果文件。H32 之后只修 bug。

### H32–H48
- [ ] 协助 B 跑演示商品的预生成结果（每个场景固定 seed）
- [ ] H40 前把评测数字交给 A 放进 PPT
- [ ] 准备答辩问答：为什么不是套壳翻译？AI 图算不算虚假宣传？知乎内容能不能代表日本用户？数据从哪来？

## 4. 红线

- **事实不能被模型改动**：数值和材质只能来自 fact；单位换算在代码中完成
- **商品像素不能被重画**：生成模型只负责背景和环境；保真校验未通过的一律阻断
- **图上文字不交给模型生成**，一律由代码渲染
- **知乎内容**：只做带出处的摘要，摘录 ≤100 字，不复制全文，不用于训练；中国用户的经验迁移到日本或美国时，只能作为假设，不能写成“日本消费者普遍喜欢……”
- **关键词**：没有真实搜索数据时，只能叫“建议”，不能编造搜索量
- **规则**：`effective_at` 不清楚就填 `unknown`；没有核验到官方原文的规则（例如 TikTok Shop）不能作为阻断依据
- 场景图中不出现可识别的第三方品牌和真人肖像；接入各图像模型前，核对其商用授权条款

## 5. 给 AI 编码助手的启动提示词

```text
你在 baycontent 仓库中工作，只能修改 ai/、data/、contracts/schemas/、contracts/examples/。
先完整阅读 docs/01-协作约定与接口契约.md 和 docs/04-成员C-AI能力-文案图像与评测.md。

目标：实现 Python 包 ai/，以纯函数提供 BayContent 的文案和图像能力，函数签名严格按 01 第 7 节。
约束：
- 不访问数据库，不读写全局状态；图片以 bytes 传入传出；出错时抛出 ai.errors.AIError(code, message, retryable)
- 所有对象使用 ai/models.py 中的 Pydantic 模型，并导出 JSON Schema 到 contracts/schemas/
- 数值和单位换算在代码中完成，模型不能改动 fact 中的值；每个声明都要在 claim_evidence 中绑定 fact_id
- 图像生成只改背景，最后要把原商品像素合成回去；图上的文字用 Pillow 渲染
- 提示词放在 ai/prompts/，带版本号；模型名和密钥从环境变量读取
本轮任务：完成文档中“H0–H6”一节的全部清单（models、schemas、examples、fake、数据目录结构），附 pytest 用例，并说明如何验证验收标准。
```

## 6. 时间不够时本组先砍

PDF 解析 → 信息图 → TikTok 脚本 → 第 2 个图像模型 → 本地化盲评（在报告中注明）
**不砍**：`hard_check` 中的事实一致性检查、保真校验、知乎洞察卡、美日两份文案、直译基线对比。
