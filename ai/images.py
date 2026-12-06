"""图像链路第一段：抠图 + 白底主图（本地 Pillow，不依赖外部 API）。

定位：
- `remove_bg` 做**近纯色背景**的抠图（flood fill 从边缘长进去），适合我们自己的 mock 实拍图和
  影棚白背景照片；复杂背景（室内杂物、木纹桌面）需要 rembg / 商用 API，属 P1，不在本函数里假装能做。
- `make_white_main` 只做构图与背景：纯白底、居中、按 `image_fill_ratio` 规则放大到占比 ≥ 85%、
  不画任何文字和阴影。

两条都是纯函数：bytes 进、bytes 出，不读写磁盘、不碰数据库。落库由 B 负责。
"""

from __future__ import annotations

import time
from io import BytesIO

from .errors import AIError
from .models import Cutout, ImageResult, Rule

WHITE = (255, 255, 255)
FILL_TARGET = 0.90          # 比规则的 0.85 留一点余量，避免压线
CANVAS = 1000
BG_DISTANCE = 40            # flood fill 的颜色容差（每通道绝对差之和）
NEUTRAL_SPREAD = 14         # 通道极差 ≤14 视为"灰/白"的中性背景
NEUTRAL_MIN_LEVEL = 185     # 亮度下限，避免误删深色产品
WHITE_MAIN_PROMPT = ("pure white background (#FFFFFF), product centered and upright, "
                     "no text, no watermark, no shadow")


def _pillow():
    try:
        from PIL import Image, ImageDraw  # noqa: F401
    except ImportError:  # pragma: no cover
        raise AIError("MISSING_DEPENDENCY", "需要 Pillow：pip install pillow", retryable=False) from None
    return Image, ImageDraw


def _open_rgba(photo: bytes):
    Image, _ = _pillow()
    if not photo:
        raise AIError("BAD_IMAGE", "图片为空", retryable=False)
    try:
        return Image.open(BytesIO(photo)).convert("RGBA")
    except Exception as exc:  # noqa: BLE001  Pillow 的异常类型很杂
        raise AIError("BAD_IMAGE", f"无法解析图片：{exc}", retryable=False) from None


def remove_bg(photo: bytes) -> Cutout:
    """两遍去背景：① 从四边 flood fill 掉连通背景；② 再去掉封闭的浅灰/白区域（内腔、阴影）。

    局限：只适合白/灰棚拍背景；产品里如果有大面积纯白高光会被一起抠掉，复杂背景要换 rembg。
    """
    Image, ImageDraw = _pillow()
    rgba = _open_rgba(photo)
    width, height = rgba.size
    rgb = rgba.convert("RGB")

    marker = (255, 0, 255)
    seeds = [(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1),
             (width // 2, 0), (width // 2, height - 1), (0, height // 2), (width - 1, height // 2)]
    drawn = 0
    for seed in seeds:
        if rgb.getpixel(seed) == marker:
            continue
        ImageDraw.floodfill(rgb, seed, marker, thresh=BG_DISTANCE)
        drawn += 1
    if not drawn:
        raise AIError("BAD_IMAGE", "图片背景无法识别（四边都是同一标记色）", retryable=False)

    alpha = Image.new("L", (width, height), 255)
    alpha_px = alpha.load()
    rgb_px = rgb.load()
    background_px = 0
    for y in range(height):
        for x in range(width):
            pixel = rgb_px[x, y]
            if pixel == marker:
                alpha_px[x, y] = 0
                background_px += 1
                continue
            # 内侧封闭区域（两层之间）与地面阴影在 flood fill 进不去，
            # 用"低饱和 + 高亮度"再判一次；否则贴白底会露出灰块。
            if (max(pixel) - min(pixel) <= NEUTRAL_SPREAD
                    and sum(pixel) / 3 >= NEUTRAL_MIN_LEVEL):
                alpha_px[x, y] = 0
                background_px += 1
    if background_px < width * height * 0.05:
        raise AIError("BAD_IMAGE", "几乎没抠掉背景，可能不是纯色背景照片", retryable=False)

    cut = rgba.copy()
    cut.putalpha(alpha)

    mask = Image.new("L", (width, height), 255)
    mask.paste(alpha, (0, 0))
    out = BytesIO()
    cut.save(out, format="PNG")
    mask_out = BytesIO()
    mask.save(mask_out, format="PNG")
    return Cutout(png=out.getvalue(), mask=mask_out.getvalue(), width=width, height=height)


def _rule_params(rules: list[Rule], check_type: str) -> dict:
    for rule in rules:
        if rule.check_type == check_type and rule.params:
            return rule.params
    return {}


def make_white_main(cutout: Cutout, rules: list[Rule]) -> ImageResult:
    """把 cutout 放到 1000×1000 纯白画布中央，按 fill_ratio 规则控制占比。"""
    Image, _ = _pillow()
    if not cutout.png:
        raise AIError("BAD_IMAGE", "cutout 为空", retryable=False)
    if cutout.width <= 0 or cutout.height <= 0:
        raise AIError("BAD_IMAGE", "cutout 尺寸不合法", retryable=False)

    started = time.monotonic()
    product = _open_rgba(cutout.png)
    alpha = product.getchannel("A")
    bbox = alpha.getbbox()
    if bbox is None:
        raise AIError("BAD_IMAGE", "cutout 全透明，没有主体", retryable=False)
    product = product.crop(bbox)
    pw, ph = product.size

    min_ratio = float(_rule_params(rules, "image_fill_ratio").get("min_ratio", 0.85))
    target_ratio = max(min_ratio + 0.03, FILL_TARGET)
    scale = (target_ratio * CANVAS) / max(pw, ph)
    new_size = (max(1, int(pw * scale)), max(1, int(ph * scale)))
    product = product.resize(new_size, Image.LANCZOS)

    canvas = Image.new("RGBA", (CANVAS, CANVAS), WHITE + (255,))
    offset = ((CANVAS - new_size[0]) // 2, (CANVAS - new_size[1]) // 2)
    canvas.alpha_composite(product, offset)

    background = _rule_params(rules, "image_bg_white").get("background", "pure_white")
    if background != "pure_white":
        raise AIError("UNSUPPORTED_TARGET", f"暂只支持 pure_white 背景，收到 {background}",
                      retryable=False)

    out = BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    latency_ms = int((time.monotonic() - started) * 1000)
    actual_ratio = round(max(new_size) / CANVAS, 3)

    return ImageResult(
        png=out.getvalue(),
        product_id="sku-demo-01",
        product_version=1,
        kind="white_main",
        platform="amazon",
        market="US",
        source_image_id="photo-01",
        mask_id="mask-01",
        provider="pillow",
        model_version="local-white-main@1.0",
        prompt=f"{WHITE_MAIN_PROMPT}; fill ratio {actual_ratio}",
        negative_prompt="no text, no logo, no props, no shadow",
        seed=None,
        cost_usd=0.0,
        latency_ms=latency_ms,
        fidelity=None,
        depends_on_facts=[],
    )


def fill_ratio(png: bytes, background: tuple[int, int, int] = WHITE) -> float:
    """白底图里主体的占比（最长边 / 画布边长），测试和人工核验共用。"""
    Image, _ = _pillow()
    image = _open_rgba(png).convert("RGB")
    diff = Image.new("L", image.size, 0)
    pixels = image.load()
    diff_px = diff.load()
    width, height = image.size
    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            if abs(r - background[0]) + abs(g - background[1]) + abs(b - background[2]) > 12:
                diff_px[x, y] = 255
    box = diff.getbbox()
    if box is None:
        return 0.0
    return round(max(box[2] - box[0], box[3] - box[1]) / max(width, height), 3)


__all__ = ["remove_bg", "make_white_main", "fill_ratio"]
