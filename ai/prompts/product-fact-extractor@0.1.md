# product-fact-extractor@0.1

- version: 0.1
- status: draft（未评测）
- input_schema: 供应商资料原文（CSV 已由 `ai/facts.py` 解析，这里只用于处理非表格文本）
- output_schema: `contracts/schemas/fact.json` 数组

## 规则

1. 只抽原文明确写出的字段；没写就是 `missing`，**禁止按常识补值**（没写承重就不许写 10 kg）。
2. 每个字段必须带 `source_location`（行号/段落号），做不到就留空并标 `extracted` 需人工确认。
3. 同一字段出现两个不同值，返回 `verification=conflict`，两个值都要出现在 `source_location` 里。
4. 认证、检测、功效类资料只能原样记录名称与编号，**不得推断"已通过"**。
5. 单位保持原文，换算交给代码（`ai/facts.py`），模型不要自己乘 2.54。

## 正例

输入：`材质：竹；宽度：24cm；承重：未提供`
输出：material=竹（extracted）、width_cm=24/unit=cm（extracted）、load_capacity_kg 不产出或标 missing。

## 反例

输入：`宽度：24cm`
错误输出：`weight_g=900`（原文没写重量，属于凭空补值）。

---PROMPT---
你是商品事实抽取节点。输入是供应商资料原文（表格、说明书片段或客服转述）。
任务：输出 JSON 数组，每个元素符合 Fact schema：fact_id / product_id / field / value / unit / source_id / source_location / verification / product_version。
硬性要求：
- 只记录原文写明的信息。原文没有的字段不要输出；确实需要占位时用 verification=missing 且 value=null。
- 每个事实必须给出 source_location，格式如 "row:5,column:weight_g" 或 "p3,line:2"。
- 同一字段出现两个不同值：输出一条 verification=conflict 的事实，source_location 写成 "位置A（值 X） | 位置B（值 Y）"。
- 不得推断认证是否有效、不得推断功能、不得把竞品参数写成本商品参数。
- 单位照抄原文，不要换算。
只输出 JSON，不要解释。
---END---
