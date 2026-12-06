# 洞察卡（种子）

**当前 6 张：3 张 `real`（公开可读来源，URL 能点开）+ 3 张 `simulated`（明确标注的模拟样本）。`validated_by` 全部是空数组，没有任何一张被真实买家评论验证。**

## 为什么有 mock

已经跑过两轮检索想抓真实评论（`bamboo desk organizer` on Amazon US、`卓上ラック 竹製` on Amazon JP），返回的**全是商品页营销文案、导购稿、价格聚合页**，一句评论正文都没拿到（Amazon 评论页反爬，搜索引擎索引里也不落正文）。按"公开可读 + mock 兜底"的口径：能给真实链接的就给真实链接，给不出的明确写成模拟样本，**绝不把 mock 伪装成评论**。

## 实际底子

| 卡片 | 来源 | 性质 |
| --- | --- | --- |
| `ins-01` 小空间桌面的竖向收纳 | thegreenmadhouse.com 家居编辑稿 | 编辑观点，非用户评论 |
| `ins-02` 显示器下方那块空地 | wfhkit.co.uk 选购编辑稿 | 编辑观点，非用户评论 |
| `ins-03` 日本站商品名的字数预算 | Amazon JP 商品名要求页 | 平台规则，不是用户洞察 |
| `ins-04` 组装难度 | `https://example.local/ins-04` | **mock**，摘录前缀"【模拟样本，非真实评论】" |
| `ins-05` 竹材气味与做工 | `https://example.local/ins-05` | **mock** |
| `ins-06` 承重预期 | `https://example.local/ins-06` | **mock** |

`ins-04`~`ins-06` 的唯一用途是**演示排除机制**：它们躺在库里，跑一次 `run_text_chain.py` 就能看到简报 `uncertainties` 出现"有 3 张模拟洞察卡被排除，未进入简报"。真实评论补上后应删除，不是升级。

## 红线（已由代码守住）

- 摘录 >100 字会被 `InsightExcerpt.text` 直接拒绝。
- `data_label=simulated` 的卡会被 `build_brief` 丢弃，并在 `uncertainties` 里记"有 N 张被排除"。
- `region_applicability=direct` 但没有 `validated_by` 的卡，只会被降级成 `hypothesis` 场景，进不了正文当事实。
- 中国用户经验迁移到美/日只能填 `hypothesis`；要升 `direct` 必须补目标市场证据。

## 还要做的（P0，演示前最值得补）

1. 补 **Amazon US / JP 同类商品的真实评论**（bamboo desk organizer / 卓上収納ラック），每张卡 2–3 条 ≤100 字原文，`validated_by` 填 `us_reviews` / `jp_reviews`，同时删掉 `ins-04`~`ins-06`。
2. 目标 8–10 张卡，覆盖：小桌面、显示器下方、玄关/厨房收纳、价格敏感度。
3. 存快照到 `data/insights/snapshots/`（JSON 或截图），现场断网也能展示。

## 演示里怎么用

- 讲**排除**：打开 `insights.json` 指一下三条前缀"【模拟样本，非真实评论】"，再切到 `data/demo/us.json` 的 `brief.uncertainties`，证明假卡进不了简报。
- 讲**降级**：点开"省スペース"能看到它指向 `ins-03`、状态 `hypothesis`——先有假设、再用目标市场证据验证，这是评委最可能追问的点。
