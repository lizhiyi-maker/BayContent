"""图像链路第二段：场景图（离线降级版）＋ 保真检查。

`generate_scene` 在没接外部图像模型时，用 Pillow 把抠好的商品贴进一个"桌面场景"里。
背景是**代码画的示意场景**（墙、桌面、窗光、显示器、绿植），不是生成的摄影图；
答辩时必须这么说，不能冒充 AI 生图。

`check_fidelity` 不看 prompt，只看像素：先在结果图里找回商品（按轮廓做归一化互相关），
再在找回的位置上算 SSIM 与 ΔE。阈值与 `FidelityThresholds` 默认一致（SSIM ≥ 0.95，ΔE ≤ 3）。
"""

from __future__ import annotations

import time
from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .errors import AIError
from .models import Brief, Cutout, FidelityResult, FidelityThresholds, ImageResult

LOCAL_PROVIDERS = ("pillow", "local")
CANVAS = 1000
SEARCH_BASE = 200          # 保真定位在 200px 缩略尺度上做，容忍 1–2 px 对齐误差
SEARCH_STEP = 5
SCALES = tuple(round(0.20 + 0.05 * i, 2) for i in range(15))   # 0.20 → 0.90
OFFLINE_NOTE = "离线模式：只做几何与色彩保真，未做 OCR / 视觉语义复核"


# ---------------- 场景合成 ----------------
def _palette(market: str) -> dict:
    if market == "JP":
        return {
            "wall_top": (246, 242, 234), "wall_bottom": (232, 226, 217),
            "desk": (206, 172, 132), "desk_front": (176, 142, 106), "edge": (222, 190, 150),
            "floor": (222, 214, 204), "floor_line": (206, 198, 188),
            "window": (255, 250, 235), "frame": (250, 247, 241), "accent": (86, 92, 104),
            "plant": (96, 122, 92), "note": (240, 226, 158),
        }
    return {
        "wall_top": (241, 236, 229), "wall_bottom": (226, 220, 212),
        "desk": (200, 162, 118), "desk_front": (166, 128, 92), "edge": (226, 192, 150),
        "floor": (218, 210, 200), "floor_line": (202, 194, 184),
        "window": (255, 251, 238), "frame": (252, 249, 244), "accent": (64, 68, 78),
        "plant": (104, 132, 96), "note": (245, 228, 148),
    }


def _wall(size: tuple[int, int], top: tuple, bottom: tuple) -> Image.Image:
    """竖直渐变的墙，避免整张纯色显得像占位图。"""
    height = size[1]
    ramp = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top_arr = np.array(top, dtype=np.float32)[None, None, :]
    bottom_arr = np.array(bottom, dtype=np.float32)[None, None, :]
    column = top_arr * (1 - ramp) + bottom_arr * ramp
    row = np.repeat(column, size[0], axis=1)
    return Image.fromarray(row.astype(np.uint8), "RGB")


def _compose(cutout: Cutout, brief: Brief, seed: int) -> bytes:
    palette = _palette(brief.market)
    image = _wall((CANVAS, CANVAS), palette["wall_top"], palette["wall_bottom"])
    draw = ImageDraw.Draw(image)

    shift = (seed % 6) * 14
    desk_y = 720

    # 窗：框、内窗、竖梃，加一道斜向光斑落在墙上
    wx0, wy0, wx1, wy1 = 60 + shift, 60, 340 + shift, 320
    draw.rectangle([wx0 - 10, wy0 - 10, wx1 + 10, wy1 + 10], fill=palette["frame"])
    draw.rectangle([wx0, wy0, wx1, wy1], fill=palette["window"])
    draw.line([(wx0, wy0 + (wy1 - wy0) // 2), (wx1, wy0 + (wy1 - wy0) // 2)],
              fill=palette["frame"], width=6)
    draw.line([(wx0 + (wx1 - wx0) // 2, wy0), (wx0 + (wx1 - wx0) // 2, wy1)],
              fill=palette["frame"], width=6)

    glow = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    ImageDraw.Draw(glow).polygon(
        [(wx1, wy1), (wx1 + 250, wy1), (wx1 + 430, desk_y), (wx1 - 40, desk_y)],
        fill=(255, 248, 228, 22))
    image = Image.alpha_composite(image.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(14))).convert("RGB")
    draw = ImageDraw.Draw(image)

    # 桌面：台面 + 高光边；台面以下接地面，不做整块木色挡板
    draw.rectangle([0, desk_y, CANVAS, desk_y + 32], fill=palette["desk"])
    draw.rectangle([0, desk_y, CANVAS, desk_y + 5], fill=palette["edge"])
    draw.rectangle([0, desk_y + 32, CANVAS, CANVAS], fill=palette["floor"])
    image.paste(_wall((CANVAS, CANVAS - desk_y - 32),
                      palette["floor"], palette["floor_line"]), (0, desk_y + 32))
    draw = ImageDraw.Draw(image)
    draw.line([(0, desk_y + 33), (CANVAS, desk_y + 33)], fill=palette["floor_line"], width=2)

    # 显示器：靠右、矮一些，不抢主体
    draw.rounded_rectangle([790, 452, 966, 612], radius=8, fill=palette["accent"])
    draw.rounded_rectangle([804, 466, 952, 598], radius=5, fill=(238, 242, 246))
    draw.rectangle([868, 612, 890, desk_y + 4], fill=palette["accent"])
    draw.rectangle([836, desk_y - 6, 922, desk_y + 8], fill=palette["accent"])

    # 绿植与便签
    pot_x = 120 + (seed % 4) * 8
    draw.rectangle([pot_x, desk_y - 66, pot_x + 58, desk_y + 2], fill=(198, 166, 138))
    for dx, dy in ((10, -38), (30, -48), (48, -32)):
        draw.ellipse([pot_x + dx - 14, desk_y - 66 + dy, pot_x + dx + 14, desk_y - 26 + dy],
                     fill=palette["plant"])
    draw.rectangle([880, desk_y - 26, 946, desk_y], fill=palette["note"])

    # 商品：等比缩放到高 38%，底部落在台面上
    product = Image.open(BytesIO(cutout.png)).convert("RGBA")
    bbox = product.getchannel("A").getbbox()
    if bbox is None:
        raise AIError("BAD_IMAGE", "cutout 全透明，不能合成场景", retryable=False)
    product = product.crop(bbox)
    target_h = int(CANVAS * 0.38)
    scale = target_h / product.height
    product = product.resize((max(1, int(product.width * scale)), target_h), Image.LANCZOS)
    px = (CANVAS - product.width) // 2
    py = desk_y - product.height + 6

    # 接触阴影：让商品"落在"台面上而不是飘着
    shadow = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse(
        [px + 24, desk_y - 10, px + product.width - 24, desk_y + 12],
        fill=(48, 34, 22, 66))
    image = Image.alpha_composite(image.convert("RGBA"),
                                  shadow.filter(ImageFilter.GaussianBlur(14))).convert("RGB")
    image.paste(product, (px, py), product)

    out = BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def generate_scene(cutout: Cutout, brief: Brief, providers: list[str],
                   n: int, seed: int | None = None) -> list[ImageResult]:
    """每个 provider × n 张；离线只支持 pillow/local，其余名字直接拒绝，不假装调通。"""
    if n < 1:
        raise AIError("BAD_REQUEST", "n 至少为 1", retryable=False)
    if not providers:
        raise AIError("UNSUPPORTED_TARGET", "未指定图像供应商", retryable=False)
    unsupported = [p for p in providers if p not in LOCAL_PROVIDERS]
    if unsupported:
        raise AIError("UNSUPPORTED_TARGET",
                      f"本地降级模式只支持 {LOCAL_PROVIDERS}；{unsupported} 需要外部 API 与商用条款",
                      retryable=False)

    base_seed = 1234 if seed is None else seed
    out: list[ImageResult] = []
    for provider in providers:
        for i in range(n):
            started = time.monotonic()
            image_seed = base_seed + i
            png = _compose(cutout, brief, image_seed)
            latency_ms = int((time.monotonic() - started) * 1000)
            fidelity = check_fidelity(png, cutout)
            out.append(ImageResult(
                png=png,
                product_id=brief.product_id,
                product_version=brief.product_version,
                kind="scene",
                platform=brief.platform,
                market=brief.market,
                source_image_id="photo-01",
                mask_id="mask-01",
                provider=provider,
                model_version="local-scene@1.0",
                prompt=brief.image_scene_prompt,
                negative_prompt="no text, no logo, no extra products, no people",
                seed=image_seed,
                cost_usd=0.0,
                latency_ms=latency_ms,
                fidelity=fidelity,
                depends_on_facts=[],
            ))
    return out


# ---------------- 保真检查 ----------------
def _gray_array(image: Image.Image) -> np.ndarray:
    return np.asarray(image.convert("RGB").convert("L"), dtype=np.float32)


def _masked_product(product_rgba: Image.Image, width: int, height: int,
                    cache: dict) -> tuple[np.ndarray, np.ndarray]:
    """按尺寸缓存缩放后的商品 Lab 与掩膜：同一尺度会被上千个候选位置复用，不能每次重算。"""
    key = (width, height)
    if key not in cache:
        mask = np.asarray(product_rgba.getchannel("A").resize((width, height), Image.NEAREST),
                          dtype=np.uint8) > 128
        p_img = product_rgba.resize((width, height), Image.LANCZOS).convert("RGB")
        cache[key] = (_lab(np.asarray(p_img, dtype=np.float32))[mask], mask)
    return cache[key]


def _delta_at(scene_lab: np.ndarray, p_lab: np.ndarray, mask: np.ndarray,
              x: int, y: int, width: int, height: int) -> float:
    region = scene_lab[y:y + height, x:x + width][mask]
    return float(np.mean(np.linalg.norm(region - p_lab, axis=-1)))


def _locate(product_rgba: Image.Image, scene_rgb: np.ndarray) -> tuple[float, int, int, tuple[int, int]]:
    """用 Lab 颜色差在结果图里找商品：取"轮廓内平均 ΔE 最小"的位置与尺寸。

    比灰度相关稳：墙面、桌面、窗光都是大面积纯色，灰度相关容易在纯色块上出现假峰；
    商品是竹色＋深色立柱，颜色分布独特，ΔE 能一票否决错位。
    三步：粗扫（尺度 × 位置，步长 8）→ 位置细化（±6，步长 1）→ 尺度细化（±8 px，步长 2），
    尺度细化是必需的：粗网格 0.05 档会把 4% 的尺寸误差变成 SSIM 0.93。
    """
    scene_lab = _lab(scene_rgb)
    scene_h, scene_w = scene_rgb.shape[:2]
    aspect = product_rgba.height / product_rgba.width
    cache: dict = {}
    best = (float("inf"), 0, 0, (0, 0))
    for ratio in SCALES:
        width = max(8, int(scene_w * ratio))
        height = max(8, int(width * aspect))
        if width >= scene_w or height >= scene_h:
            continue
        p_lab, mask = _masked_product(product_rgba, width, height, cache)
        if mask.sum() < 32:
            continue
        for y in range(0, scene_h - height + 1, SEARCH_STEP):
            for x in range(0, scene_w - width + 1, SEARCH_STEP):
                delta = _delta_at(scene_lab, p_lab, mask, x, y, width, height)
                if delta < best[0]:
                    best = (delta, x, y, (width, height))

    delta, x, y, (width, height) = best
    p_lab, mask = _masked_product(product_rgba, width, height, cache)
    # 位置细化
    for dy in range(-6, 7):
        for dx in range(-6, 7):
            cand_x, cand_y = x + dx, y + dy
            if not (0 <= cand_x <= scene_w - width and 0 <= cand_y <= scene_h - height):
                continue
            cand = _delta_at(scene_lab, p_lab, mask, cand_x, cand_y, width, height)
            if cand < delta:
                delta, x, y = cand, cand_x, cand_y
    # 尺度细化：宽 ±8 px，位置 ±3 跟着重找
    for dw in range(-8, 9, 2):
        w2 = width + dw
        h2 = max(8, int(w2 * aspect))
        if w2 < 8 or h2 >= scene_h or w2 >= scene_w:
            continue
        p_lab2, mask2 = _masked_product(product_rgba, w2, h2, cache)
        for dy in range(-3, 4, 2):
            for dx in range(-3, 4, 2):
                cand_x, cand_y = x + dx, y + dy
                if not (0 <= cand_x <= scene_w - w2 and 0 <= cand_y <= scene_h - h2):
                    continue
                cand = _delta_at(scene_lab, p_lab2, mask2, cand_x, cand_y, w2, h2)
                if cand < delta:
                    delta, x, y, width, height = cand, cand_x, cand_y, w2, h2
    return delta, x, y, (width, height)


def _lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB(0–255) → CIE Lab（D65），用于 ΔE76。"""
    rgb = rgb / 255.0
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    matrix = np.array([[0.4124, 0.3576, 0.1805],
                       [0.2126, 0.7152, 0.0722],
                       [0.0193, 0.1192, 0.9505]], dtype=np.float32)
    xyz = linear @ matrix.T / 1.0
    xyz = xyz / np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), (7.787 * xyz) + 16 / 116)
    lab = np.stack([
        116 * f[..., 1] - 16,
        500 * (f[..., 0] - f[..., 1]),
        200 * (f[..., 1] - f[..., 2]),
    ], axis=-1)
    return lab


def _ssim(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    """只在商品轮廓内比，不把轮廓外的背景差异算进来。"""
    va, vb = a[mask], b[mask]
    if va.size < 16:
        return 0.0
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu_a, mu_b = float(va.mean()), float(vb.mean())
    var_a, var_b = float(va.var()), float(vb.var())
    cov = float(((va - mu_a) * (vb - mu_b)).mean())
    numerator = (2 * mu_a * mu_b + c1) * (2 * cov + c2)
    denominator = (mu_a ** 2 + mu_b ** 2 + c1) * (var_a + var_b + c2)
    return numerator / denominator if denominator else 0.0


def _refine_at_full(scene_rgb: np.ndarray, product_rgba: Image.Image,
                    x0: int, y0: int, w0: int, h0: int) -> tuple[float, int, int, tuple[int, int]]:
    """在原分辨率上围绕缩略定位结果再对一次，拿到"一次重采样"的干净对齐。"""
    scene_lab = _lab(scene_rgb)
    scene_h, scene_w = scene_rgb.shape[:2]
    aspect = product_rgba.height / product_rgba.width
    cache: dict = {}
    best = (float("inf"), x0, y0, w0, h0)

    def sweep(offsets, radius: int, step: int) -> None:
        nonlocal best
        for dw in offsets:
            width = max(8, int(best[3] + dw))
            height = max(8, int(width * aspect))
            if width >= scene_w or height >= scene_h:
                continue
            p_lab, mask = _masked_product(product_rgba, width, height, cache)
            for dy in range(-radius, radius + 1, step):
                for dx in range(-radius, radius + 1, step):
                    cand_x, cand_y = best[1] + dx, best[2] + dy
                    if not (0 <= cand_x <= scene_w - width and 0 <= cand_y <= scene_h - height):
                        continue
                    cand = _delta_at(scene_lab, p_lab, mask, cand_x, cand_y, width, height)
                    if cand < best[0]:
                        best = (cand, cand_x, cand_y, width, height)

    sweep(range(-12, 13, 3), 9, 3)
    sweep(range(-2, 3), 2, 1)
    delta, x, y, width, height = best
    return delta, x, y, (width, height)


def check_fidelity(result_png: bytes, cutout: Cutout) -> FidelityResult:
    if not result_png:
        raise AIError("BAD_IMAGE", "结果图为空", retryable=True)
    if not cutout.png:
        raise AIError("BAD_IMAGE", "cutout 为空", retryable=False)

    result = Image.open(BytesIO(result_png)).convert("RGB")
    cut = Image.open(BytesIO(cutout.png)).convert("RGBA")
    box = cut.getchannel("A").getbbox()
    if box is None:
        raise AIError("BAD_IMAGE", "cutout 全透明，无法比对", retryable=False)
    product = cut.crop(box)

    scale = SEARCH_BASE / max(result.size)
    small = result.resize((max(1, int(result.width * scale)), max(1, int(result.height * scale))))
    scene_rgb = np.asarray(small, dtype=np.float32)

    _, x, y, (width, height) = _locate(product, scene_rgb)

    # 缩略尺度只负责定位；度量回到原分辨率，避免"商品在场景里被缩过一次、这里再缩一次"的二次重采样
    factor = result.width / scene_rgb.shape[1]
    delta_fine, x, y, (width, height) = _refine_at_full(
        np.asarray(result, dtype=np.float32), product,
        int(round(x * factor)), int(round(y * factor)),
        max(8, int(round(width * factor))), max(8, int(round(height * factor))),
    )

    product_c = product.resize((width, height), Image.LANCZOS).convert("RGB")
    region = result.crop((x, y, x + width, y + height))

    mask = product.getchannel("A").resize((width, height), Image.NEAREST)
    # 腐蚀半径跟着尺寸走：1536px 实拍图缩到 460px 时边缘半透明像素更宽，要吃到 14px
    pad = max(5, int(round(width * 0.03)))
    if pad % 2 == 0:
        pad += 1
    eroded = mask.filter(ImageFilter.MinFilter(pad))
    if eroded.getbbox() is None:
        eroded = mask

    blur = ImageFilter.GaussianBlur(1.2)
    a = _gray_array(product_c.filter(blur))
    b = _gray_array(region.filter(blur))
    eroded_mask = np.asarray(eroded, dtype=np.uint8) > 128
    ssim = _ssim(a, b, eroded_mask)
    delta = float(np.mean(np.linalg.norm(
        _lab(np.asarray(product_c, dtype=np.float32)) - _lab(np.asarray(region, dtype=np.float32)),
        axis=-1)[eroded_mask]))

    findings = [OFFLINE_NOTE]
    if delta_fine > 12:
        findings.append(f"轮廓附近颜色差过大（ΔE {delta_fine:.1f}），商品边缘可能被裁切或遮挡")
    thresholds = FidelityThresholds()
    passed = ssim >= thresholds.ssim_min and delta <= thresholds.delta_e_max
    return FidelityResult(ssim=round(float(ssim), 4), delta_e=round(delta, 3),
                          vlm_findings=findings, passed=passed, thresholds=thresholds)


__all__ = ["generate_scene", "check_fidelity", "LOCAL_PROVIDERS"]


