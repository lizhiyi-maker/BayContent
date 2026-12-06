"""图像链路：mock 实拍图 → 抠图 → 白底主图 → 场景图 + 保真检查。

用法：
    python scripts/run_image_chain.py                     # 用内置 mock 产品图
    python scripts/run_image_chain.py --source photo.jpg  # 用自己的照片（近纯色背景）
    python scripts/run_image_chain.py --scenes 2          # 多出一张场景图，换 seed

产物写到 data/demo/images/：cutout.png、mask.png、white_main.png、scene-01.png…、image_chain.json。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai import (  # noqa: E402
    build_brief,
    extract_facts,
    generate_scene,
    load_insights,
    load_rules,
    make_white_main,
    remove_bg,
)
from ai.images import fill_ratio  # noqa: E402
from ai.mockimage import mock_product_photo  # noqa: E402
from ai.models import SourceFile  # noqa: E402

OUT_DIR = ROOT / "data" / "demo" / "images"
MOCK_PATH = ROOT / "data" / "products" / "photo-01.png"
SHEET = ROOT / "data" / "products" / "supplier-sheet-v1.csv"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=None,
                        help="实拍图路径；不给就用 data/products/photo-01.png（存在时）")
    parser.add_argument("--mock", action="store_true", help="强制用矢量占位图，覆盖 photo-01.png")
    parser.add_argument("--market", default="US", choices=["US", "JP"])
    parser.add_argument("--scenes", type=int, default=1, help="生成几张场景图（本地 Pillow）")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.source:
        source_bytes = args.source.read_bytes()
        source_name = args.source.name
        is_mock = False
    elif args.mock or not MOCK_PATH.exists():
        source_bytes = mock_product_photo()
        source_name = "photo-01.png (矢量占位)"
        is_mock = True
        MOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
        MOCK_PATH.write_bytes(source_bytes)
    else:
        source_bytes = MOCK_PATH.read_bytes()
        source_name = f"{MOCK_PATH.name}（商品图）"
        is_mock = False

    rules = load_rules("amazon", args.market, "home_storage")
    facts = extract_facts([SourceFile(filename=SHEET.name, content=SHEET.read_bytes(),
                                     media_type="text/csv")])
    brief = build_brief(facts, "amazon", args.market, load_insights([]), rules)

    cutout = remove_bg(source_bytes)
    main = make_white_main(cutout, rules)
    ratio = fill_ratio(main.png)
    scenes = generate_scene(cutout, brief, ["pillow"], max(1, args.scenes), seed=args.seed)

    (OUT_DIR / "cutout.png").write_bytes(cutout.png)
    (OUT_DIR / "mask.png").write_bytes(cutout.mask)
    (OUT_DIR / "white_main.png").write_bytes(main.png)
    for i, item in enumerate(scenes, start=1):
        (OUT_DIR / f"scene-{i:02d}.png").write_bytes(item.png)

    meta = {
        "source": source_name,
        "source_is_mock": is_mock,
        "market": args.market,
        "cutout": {"width": cutout.width, "height": cutout.height,
                   "png_bytes": len(cutout.png), "mask_bytes": len(cutout.mask)},
        "white_main": {
            "provider": main.provider,
            "model_version": main.model_version,
            "latency_ms": main.latency_ms,
            "fill_ratio": ratio,
            "prompt": main.prompt,
            "png_bytes": len(main.png),
        },
        "scenes": [
            {
                "file": f"scene-{i:02d}.png",
                "seed": item.seed,
                "provider": item.provider,
                "latency_ms": item.latency_ms,
                "cost_usd": item.cost_usd,
                "prompt": item.prompt,
                "fidelity": {
                    "ssim": item.fidelity.ssim,
                    "delta_e": item.fidelity.delta_e,
                    "passed": item.fidelity.passed,
                    "findings": item.fidelity.vlm_findings,
                },
            }
            for i, item in enumerate(scenes, start=1)
        ],
    }
    (OUT_DIR / "image_chain.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"源图：{source_name}（{'mock' if is_mock else '实拍'}）{cutout.width}×{cutout.height}")
    print(f"抠图：主体像素已置透明，mask {len(cutout.mask)} bytes")
    print(f"白底主图：1000×1000，主体占比 {ratio:.1%}（规则下限 85%），耗时 {main.latency_ms} ms")
    for i, item in enumerate(scenes, start=1):
        f = item.fidelity
        print(f"场景图 {i}：seed={item.seed}  SSIM {f.ssim:.4f}  ΔE {f.delta_e:.2f}  "
              f"{'通过' if f.passed else '未通过'}  耗时 {item.latency_ms} ms")
    print(f"已写入 {OUT_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
