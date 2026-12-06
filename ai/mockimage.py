"""演示用 mock 实拍图：没有真机照片时，用 Pillow 画一张"能用"的白背景产品图。

注意：这是**演示占位**，不是实拍。答辩时必须说明"图像链路已跑通，主体素材待替换为实拍图"，
不能拿它冒充真实商品照片。画的内容严格按事实表：两层、宽高比 24:18、竹色、原木色。
"""

from __future__ import annotations

from io import BytesIO

BAMBOO = (214, 178, 128)
BAMBOO_DARK = (188, 150, 100)
BACKGROUND = (241, 241, 241)
SHADOW = (226, 226, 226)


def mock_product_photo(size: int = 800) -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (size, size), BACKGROUND)
    draw = ImageDraw.Draw(image)

    # 产品比例：宽 24 : 高 18 ≈ 4 : 3，居中留白，方便 flood fill
    width = int(size * 0.62)
    height = int(width * 18 / 24)
    left = (size - width) // 2
    top = (size - height) // 2 + int(size * 0.04)
    right, bottom = left + width, top + height

    # 地面软影（故意画得很淡，抠图后允许留一点点边缘）
    draw.rounded_rectangle([left - 8, bottom - 6, right + 8, bottom + 10],
                       radius=14, fill=SHADOW)

    # 两根立柱
    post = max(6, width // 26)
    for x in (left + post, right - post * 2):
        draw.rectangle([x, top, x + post, bottom], fill=BAMBOO_DARK)

    # 两层横板（厚 1/12 高）
    slab = max(10, height // 12)
    for y in (top, top + height // 2):
        draw.rounded_rectangle([left, y, right, y + slab], radius=6, fill=BAMBOO)
        # 竹条纹理
        step = max(16, width // 14)
        for x in range(left + step, right - step // 2, step):
            draw.line([(x, y + 4), (x, y + slab - 4)], fill=BAMBOO_DARK, width=2)

    # 上层放两支笔、一张便签，交代"收纳"用途（不写字，避免被当文案）
    pen_y = top - max(4, slab // 2)
    draw.rounded_rectangle([left + width // 5, pen_y - 10, left + width // 5 + 8, pen_y + 12],
                           radius=4, fill=(70, 90, 120))
    draw.rounded_rectangle([left + width // 3, pen_y - 8, left + width // 3 + 8, pen_y + 12],
                           radius=4, fill=(160, 90, 80))
    note = (left + width * 2 // 3, pen_y - 18, left + width * 2 // 3 + 70, pen_y + 12)
    draw.rectangle(note, fill=(246, 232, 150))

    out = BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


__all__ = ["mock_product_photo"]
