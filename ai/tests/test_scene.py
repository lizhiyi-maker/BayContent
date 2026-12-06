"""场景合成与保真检查：本地 Pillow 路径的行为边界。"""
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from ai import build_brief, extract_facts, load_insights, load_rules
from ai.errors import AIError
from ai.images import make_white_main, remove_bg
from ai.mockimage import mock_product_photo
from ai.models import SourceFile
from ai.scene import LOCAL_PROVIDERS, check_fidelity, generate_scene

CSV = (
    "字段,值,单位,来源位置\n"
    "商品ID,sku-demo-01,,\n"
    "材质,竹,,\n"
    "颜色,原木色,,\n"
    "宽度,24,cm,\n"
    "深度,12,cm,\n"
    "高度,18,cm,\n"
    "层数,2,层,\n"
    "重量,0.9,kg,\n"
    "包装内容,\"本体1台、説明書1枚\",,\n"
)


@pytest.fixture(scope="module")
def rules():
    return load_rules("amazon", "US", "home_storage")


@pytest.fixture(scope="module")
def cutout():
    return remove_bg(mock_product_photo())


@pytest.fixture(scope="module")
def brief(rules):
    facts = extract_facts([SourceFile(filename="s.csv", content=CSV.encode(), media_type="text/csv")])
    return build_brief(facts, "amazon", "US", load_insights([]), rules)


@pytest.fixture(scope="module")
def scenes(cutout, brief):
    return generate_scene(cutout, brief, ["pillow"], 2, seed=11)


def test_local_providers_declared():
    assert LOCAL_PROVIDERS == ("pillow", "local")


def test_generate_scene_shape_and_metrics(scenes, brief):
    assert len(scenes) == 2
    for i, item in enumerate(scenes):
        assert item.seed == 11 + i
        assert item.provider == "pillow"
        assert item.cost_usd == 0.0
        assert item.kind == "scene"
        assert item.prompt == brief.image_scene_prompt
        assert item.prompt.endswith(
            "only the background and environment change, the product itself stays unchanged"
        )
        image = Image.open(BytesIO(item.png))
        assert image.size == (1000, 1000)
        assert item.fidelity.passed is True
        assert item.fidelity.ssim >= 0.95
        assert item.fidelity.delta_e <= 3


def test_same_seed_is_deterministic(scenes, cutout, brief):
    again = generate_scene(cutout, brief, ["pillow"], 1, seed=11)
    assert again[0].png == scenes[0].png


def test_rejects_non_local_provider(cutout, brief):
    with pytest.raises(AIError) as exc:
        generate_scene(cutout, brief, ["openai"], 1, seed=1)
    assert exc.value.code == "UNSUPPORTED_TARGET"


def test_rejects_zero_count(cutout, brief):
    with pytest.raises(AIError) as exc:
        generate_scene(cutout, brief, ["pillow"], 0, seed=1)
    assert exc.value.code == "BAD_REQUEST"


def test_white_main_passes_fidelity(cutout, rules):
    result = make_white_main(cutout, rules)
    assert check_fidelity(result.png, cutout).passed is True


def test_blank_canvas_fails_fidelity(cutout):
    blank = Image.new("RGB", (1000, 1000), (236, 228, 214))
    buf = BytesIO()
    blank.save(buf, format="PNG")
    fidelity = check_fidelity(buf.getvalue(), cutout)
    assert fidelity.passed is False
    assert fidelity.delta_e > 3


def test_repainted_product_fails_fidelity(scenes, cutout):
    scene = Image.open(BytesIO(scenes[0].png)).convert("RGB")
    draw = ImageDraw.Draw(scene)
    draw.rectangle((250, 330, 750, 730), fill=(40, 60, 130))
    buf = BytesIO()
    scene.save(buf, format="PNG")
    fidelity = check_fidelity(buf.getvalue(), cutout)
    assert fidelity.passed is False


def test_empty_bytes_rejected(cutout):
    with pytest.raises(AIError) as exc:
        check_fidelity(b"", cutout)
    assert exc.value.code == "BAD_IMAGE"

