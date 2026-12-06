"""图像链路测试：抠图要真的透明、白底要真的白、占比要过规则线。"""

from __future__ import annotations

import json
from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from ai.errors import AIError
from ai.images import fill_ratio, make_white_main, remove_bg
from ai.mockimage import mock_product_photo
from ai.models import Rule

ROOT = Path(__file__).resolve().parents[2]


def rule(check_type: str, params: dict | None = None, severity: str = "warn") -> Rule:
    return Rule(
        rule_id=f"test-{check_type}", platform="amazon", marketplace="US",
        category="home_storage", locale="en-US", source_url="https://example.test/rule",
        source_excerpt="测试用规则", effective_at="unknown", retrieved_at=date(2026, 12, 2),
        version=1, severity=severity, check_type=check_type, params=params,
    )


@pytest.fixture(scope="module")
def photo():
    return mock_product_photo(800)


@pytest.fixture(scope="module")
def cutout(photo):
    return remove_bg(photo)


def test_remove_bg_makes_background_transparent(photo, cutout):
    image = Image.open(BytesIO(cutout.png)).convert("RGBA")
    assert cutout.width == cutout.height == 800
    assert image.size == (800, 800)
    assert image.getpixel((8, 8))[3] == 0          # 四角背景
    assert image.getpixel((400, 430))[3] == 0      # 两层之间的内腔也要去掉
    opaque = image.getchannel("A").histogram()[255]
    assert 0 < opaque < 800 * 800 * 0.6


def test_mask_matches_alpha(cutout):
    cut = Image.open(BytesIO(cutout.png)).convert("RGBA")
    mask = Image.open(BytesIO(cutout.mask)).convert("L")
    assert mask.size == cut.size
    assert mask.getpixel((8, 8)) == 0
    assert mask.getpixel((10, 400)) == 0


def test_white_main_is_pure_white_and_centered(cutout):
    main = make_white_main(cutout, [rule("image_bg_white", {"background": "pure_white"}),
                                    rule("image_fill_ratio", {"min_ratio": 0.85})])
    image = Image.open(BytesIO(main.png)).convert("RGB")
    assert image.size == (1000, 1000)
    for corner in [(2, 2), (997, 2), (2, 997), (997, 997), (500, 20)]:
        assert image.getpixel(corner) == (255, 255, 255)
    assert main.kind == "white_main" and main.provider == "pillow"
    assert main.cost_usd == 0.0 and main.latency_ms >= 0
    assert "no text" in main.negative_prompt
    assert fill_ratio(main.png) >= 0.85


def test_fill_ratio_follows_rule(cutout):
    main = make_white_main(cutout, [rule("image_fill_ratio", {"min_ratio": 0.92})])
    assert fill_ratio(main.png) >= 0.92


def test_reject_non_pure_white_background(cutout):
    with pytest.raises(AIError) as exc:
        make_white_main(cutout, [rule("image_bg_white", {"background": "transparent"})])
    assert exc.value.code == "UNSUPPORTED_TARGET"


def test_jpeg_source_is_accepted(photo):
    jpeg = BytesIO()
    Image.open(BytesIO(photo)).convert("RGB").save(jpeg, format="JPEG", quality=92)
    out = remove_bg(jpeg.getvalue())
    assert out.width == 800 and len(out.png) > 0


def test_empty_or_garbage_input_is_rejected():
    with pytest.raises(AIError) as exc:
        remove_bg(b"")
    assert exc.value.code == "BAD_IMAGE"
    with pytest.raises(AIError) as exc:
        remove_bg(b"not an image at all")
    assert exc.value.code == "BAD_IMAGE"
