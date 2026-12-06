# 商品资料包

## 当前素材状态

- `photo-01.png` 是 **AI 生成的商品图**（1536×1536、纯白底、竹制两层架），用于跑通链路，**不是实拍**；答辩必须说"商品图为 AI 生成示意，实拍待补"。
- 原始矢量占位图仍可由 `python scripts/run_image_chain.py --mock` 复现，但会覆盖 `photo-01.png`，演示前别再跑 `--mock`。
- `photo-ai-render.png` 是同一张生成图的原始文件（保留作来源记录）。

## 文件命名

- 供应商表：`<来源名>.csv`，例如 `supplier-sheet-v1.csv`。文件名只决定 `source_id`，**商品 ID 写在表里的 `商品ID` 行**。
- 商品图：`photo-01.png`，正面、1500 px 以上、背景干净（竹纹和镂空要清楚）。`run_image_chain.py` 不给 `--source` 时默认读它。

## 演示商品

`supplier-sheet-v1.csv` 是竹制两层桌面收纳架，宽度 24 cm。演示脚本第 5 步会把这个宽度改成 26 cm，验证依赖图与过期传播，所以：

- **不要改 `width_cm` 的初始值**，改的是运行时通过 `PATCH /products/{id}/facts` 提交的新值
- `承重` 故意留空，用来演示 `missing` 如何阻断生成
- `是否需电池` 必须保持"否"，这是"无电池类目"选品的依据

## 加一个新 SKU 时

1. 复制一份 CSV，改 `商品ID` 行和字段值
2. 跑 `python -c "import ai; ..."` 或直接在 `scripts/build_contracts.py` 里加一条，确认 `extract_facts` 能解析
3. 若出现同一字段两个值，**不要手改 CSV 让它看起来一致**——保留冲突，`verification=conflict` 本身就是演示亮点
