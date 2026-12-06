# 提示词资产

每个文件带版本号，正文第一行写 `version:`、`input_schema:`、`output_schema:`，并附至少 1 个正例、1 个反例。运行时只加载通过审核版本的提示词。

| 资产 | 作用 | 状态 |
| --- | --- | --- |
| `product-fact-extractor` | 抽取字段并标位置，识别冲突，禁止推断证书与功能 | 待建（H6–H14） |
| `market-localizer` | 结合洞察卡与市场资料做本地化，每条策略标 basis / hypothesis | 待建（H6–H14） |
| `platform-content-writer` | 按平台 schema 写作，每条声明绑 fact_id | 待建（H6–H14） |
| `content-risk-reviewer` | 按 rule_id 输出原句、所缺证据、改写建议 | 待建（H14–H24） |
| `product-image-director` | 只描述背景与环境，禁止描述或改动商品；输出保真审查清单 | 待建（H14–H24） |

约定：
- 文件名形如 `product-fact-extractor@0.1.md`，`ContentDraft.prompt_version` 必须与文件名一致
- 数值与单位换算**不写进提示词**，在代码里做完再把结果喂给模型——否则模型会把 24 cm 算成 9.45 in
- 反例比正例重要：每个资产至少一条"看起来合理但违反红线"的样本，用于回归
