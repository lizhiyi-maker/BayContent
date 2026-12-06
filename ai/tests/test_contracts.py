"""H6 契约测试：示例可校验、签名一致、红线不被绕过。"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import ai
from ai import fake
from ai.errors import AIError
from ai.models import (
    MODELS,
    SUPPORT_MATRIX,
    Brief,
    CheckResult,
    ContentDraft,
    Fact,
    FidelityResult,
    ImageCandidate,
    ImagesResponse,
    Insight,
    Job,
    JobArtifactsResponse,
    JobCreateResponse,
    PatchFactsResponse,
    ProductCreateResponse,
    ProductGetResponse,
    Rule,
    Target,
    resolve_locale,
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "contracts" / "examples"
SCHEMAS = ROOT / "contracts" / "schemas"

EXAMPLE_MODELS = {
    "fact.json": Fact,
    "rule.json": Rule,
    "insight.json": Insight,
    "brief_us.json": Brief,
    "brief_jp.json": Brief,
    "content_draft_us.json": ContentDraft,
    "content_draft_jp.json": ContentDraft,
    "content_draft_checkcase.json": ContentDraft,
    "check_result_block.json": CheckResult,
    "check_result_pass.json": CheckResult,
    "image_candidate_white_main.json": ImageCandidate,
    "image_candidate_scene_blocked.json": ImageCandidate,
    "job_content.json": Job,
    "job_image.json": Job,
    "api_product_create.json": ProductCreateResponse,
    "api_product_get.json": ProductGetResponse,
    "api_patch_facts.json": PatchFactsResponse,
    "api_job_create.json": JobCreateResponse,
    "api_job_artifacts.json": JobArtifactsResponse,
    "api_images.json": ImagesResponse,
}


@pytest.mark.parametrize("filename,model", list(EXAMPLE_MODELS.items()))
def test_examples_validate(filename: str, model):
    payload = json.loads((EXAMPLES / filename).read_text(encoding="utf-8"))
    model.model_validate(payload)


@pytest.mark.parametrize("model", MODELS)
def test_schema_exported(model):
    name = model.__name__
    snake = "".join("_" + c.lower() if c.isupper() else c for c in name).lstrip("_")
    path = SCHEMAS / f"{snake}.json"
    assert path.exists(), f"缺少 {path.name}，跑 scripts/build_contracts.py"
    schema = json.loads(path.read_text(encoding="utf-8"))
    assert schema["title"] == name


@pytest.mark.parametrize("name", [
    "extract_facts", "build_brief", "generate_content", "hard_check", "semantic_review", "revise",
    "remove_bg", "make_white_main", "generate_scene", "check_fidelity", "render_infographic",
    "load_rules", "load_insights",
])
def test_fake_signature_matches(name: str):
    assert inspect.signature(getattr(fake, name)) == inspect.signature(getattr(ai, name))


def test_support_matrix_only_us_jp():
    assert set(SUPPORT_MATRIX) == {("amazon", "US"), ("amazon", "JP"), ("tiktok_shop", "US")}
    assert "de-DE" not in SUPPORT_MATRIX.values()


@pytest.mark.parametrize("platform,market", [("amazon", "DE"), ("shopify", "US"), ("amazon", "GB")])
def test_unsupported_target_raises(platform: str, market: str):
    with pytest.raises(AIError) as exc:
        resolve_locale(platform, market)
    assert exc.value.code == "UNSUPPORTED_TARGET"


def test_target_model_rejects_unsupported():
    with pytest.raises(ValidationError):
        Target(platform="amazon", market="DE")


def test_fact_requires_value_or_missing():
    base = dict(fact_id="f1", product_id="p", field="width_cm", source_id="s",
                source_location="row:2", verification="seller_confirmed", product_version=1)
    with pytest.raises(ValidationError):
        Fact(**base)
    with pytest.raises(ValidationError):
        Fact(**{**base, "value": "  "})
    assert Fact(**{**base, "value": None, "verification": "missing"}).value is None


def test_fidelity_pass_flag_cannot_be_faked():
    with pytest.raises(ValidationError):
        FidelityResult(ssim=0.90, delta_e=1.0, passed=True)


def test_blocked_image_requires_blocked_status():
    payload = json.loads((EXAMPLES / "image_candidate_scene_blocked.json").read_text(encoding="utf-8"))
    payload["status"] = "selected"
    with pytest.raises(ValidationError):
        ImageCandidate.model_validate(payload)


def test_pipeline_blocks_and_revises():
    """演示第 4 步：抗菌 99.9% 必须被硬校验拦下，修订后不再出现。"""
    files = [ai.SourceFile(filename="sku-demo-01.csv", content=b"field,value\n")]
    facts = fake.extract_facts(files)
    us_rules = fake.load_rules("amazon", "US", "home_storage")
    brief = fake.build_brief(facts, "amazon", "US", fake.load_insights([]), us_rules)
    draft = ContentDraft.model_validate(
        json.loads((EXAMPLES / "content_draft_checkcase.json").read_text(encoding="utf-8")))
    checks = fake.hard_check(draft, facts, us_rules)
    blocked = [c for c in checks if c.severity == "block"]
    assert blocked, "抗菌 99.9% 应被判 block"
    assert any("99.9" in (c.quote or "") for c in blocked)

    fixed = fake.revise(draft, checks, facts)
    assert fixed.version == draft.version + 1
    assert all("99.9" not in b for b in fixed.fields.bullets)
    assert fixed.status == "needs_review"


def test_jp_brief_marks_zhihu_scenario_as_hypothesis():
    facts = fake.extract_facts([ai.SourceFile(filename="sku-demo-01.csv", content=b"x")])
    jp_rules = fake.load_rules("amazon", "JP", "home_storage")
    brief = fake.build_brief(facts, "amazon", "JP", fake.load_insights(["日本"]), jp_rules)
    hypotheses = [s for s in brief.scenarios if s.status == "hypothesis"]
    assert hypotheses, "来自知乎的场景在目标市场必须是 hypothesis"


def test_scene_returns_one_per_provider_and_seed():
    cutout = fake.remove_bg(_sample_png())
    facts = fake.extract_facts([ai.SourceFile(filename="sku-demo-01.csv", content=b"x")])
    brief = fake.build_brief(facts, "amazon", "JP", fake.load_insights([]), [])
    results = fake.generate_scene(cutout, brief, ["provider_a", "provider_b"], n=2, seed=1234)
    assert len(results) == 4
    assert {r.provider for r in results} == {"provider_a", "provider_b"}
    assert all(r.market == "JP" for r in results)


def test_infographic_declares_every_dimension_fact():
    facts = fake.extract_facts([ai.SourceFile(filename="sku-demo-01.csv", content=b"x")])
    result = fake.render_infographic(_sample_png(), facts, "en-US")
    ids = set(result.depends_on_facts)
    assert {"fact-17", "fact-18", "fact-19"}.issubset(ids)


def _sample_png() -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
