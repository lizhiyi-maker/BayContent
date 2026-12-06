# 规则库（种子）

**当前 11 条，全部落到具体官方页面或官方 PDF，`source_excerpt` 是原文摘录（≤200 字符），不再有【占位】。**

但不等于"11 条都是硬要求"：`amz-us-unit-format` 是**市场惯例**（`params.note` 已写明"官方没强制英制"），`amz-us-title-len` 来自类目风格指南（**建议** ≤200，硬上限 250）。演示时按这两档分开说。

## 字段约定

- `severity`：`block` 给有原文依据的硬规则；`warn` 给平台建议或市场惯例；`info` 给提示
- `check_type` 只能是 01 第 4 节列出的 8 种
- `params`：`max_length` 用 `{"field": "title", "max_chars": 200}`；`image_fill_ratio` 用 `{"min_ratio": 0.85}`；`forbidden_term` 用 `{"terms": [...]}`；`unit_format` 用 `{"primary_unit": "imperial", "note": "..."}`
- `Rule` 模型是 `extra="forbid"`，**不要往里塞 `basis` 之类的分析字段**，要分级就写进本文件或 README-C-H6 的 4.8 表

## 每个来源怎么用

| 页面 | 覆盖到哪条 |
| --- | --- |
| [G1881 图片指南](https://sellercentral.amazon.com/help/hub/reference/external/G1881) | 主图纯白底、85% 占比、无文字/logo（US + JP 共用，横线三条） |
| [GYTR6SYGFA5E3EQC 标题要求](https://sellercentral.amazon.com/help/hub/reference/external/GYTR6SYGFA5E3EQC) | 促销语禁用（US）；日本站 75 字符与「無料配送/ベストセラー」 |
| [G202115120 农药与农药器械](https://sellercentral.amazon.com/help/hub/reference/external/GLX9EJX844SNJX7J) | 抗菌/抗微生物声明要 EPA 注册号 → 家居类目直接拦 |
| [G200898440 被抑制 listing](https://sellercentral.amazon.in/help/hub/reference/external/G200898440) | Best seller / Amazon's Choice 等徽章词 |

## 还没做的

- 目标 20 条：A+ 内容、五点卖点结构、日本站表记（全角/半角）、变体命名规则
- `effective_at` 全部是 `unknown`：官方页不标生效日，别自己编日期
- 日本站的「薬機法/景表法」类功效限制还没独立成条（现在靠商品级 `prohibited.json` 兜）

## 一条经验

日本站和美国站的规则必须分开写（`marketplace` 不同）：日本站标题硬限 75 字符、促销词是日文原词；美国站靠类目风格指南给 200。合并成一条"Amazon 通用"以后，没法解释为什么同一句英文只在日本站被拦。
