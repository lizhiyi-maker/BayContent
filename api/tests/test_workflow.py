from concurrent.futures import ThreadPoolExecutor
import io
import os
import time
from uuid import uuid4
import zipfile

import httpx
import pytest


@pytest.fixture
def client():
    with httpx.Client(base_url=os.getenv("BAYCONTENT_TEST_URL", "http://127.0.0.1:8000"), headers={"Authorization": "Bearer demo-token"}
                      ) as client:
        yield client


@pytest.fixture
def product(client):
    body = b"name,material,tiers,width_cm,depth_cm,height_cm\nBamboo Rack,bamboo,2,24,12,18\n"
    created = client.post("/products", data={"name": "Integration test rack", "category": "home_storage"},
                          files={"files[]": ("supplier.csv", body, "text/csv")})
    assert created.status_code == 201, created.text
    item = created.json()
    changes = [{**{key: fact[key] for key in ("fact_id", "value")}, "verification": "seller_confirmed"}
               for fact in item["facts"]]
    patched = client.patch(f"/products/{item['product_id']}/facts", json={"facts": changes})
    assert patched.status_code == 200, patched.text
    return item["product_id"], patched.json()["product_version"], changes


def request_body(product, **alternatives):
    product_id, version, _ = product
    return {
        "product_id": product_id, "product_version": version, "kind": "content",
        "targets": [{"platform": "amazon", "market": "US"}, {"platform": "amazon", "market": "JP"}],
        "idempotency_key": str(uuid4()), **alternatives,
    }


def generate(client, body):
    received = client.post("/jobs", json=body)
    assert received.status_code == 202, received.text
    job_id = received.json()["job_id"]
    for _ in range(40):
        job = client.get(f"/jobs/{job_id}").json()
        if job["status"] not in {"queued", "running"}:
            assert job["status"] == "needs_review", job
            assert all(node["status"] == "done" for node in job["nodes"])
            return job_id, client.get(f"/jobs/{job_id}/artifacts").json()["artifacts"]
        time.sleep(0.15)
    pytest.fail(f"Worker timed out on {job_id}")


def test_concurrent_idempotent_enqueue(client, product):
    body = request_body(product)
    with ThreadPoolExecutor(max_workers=4) as executor:
        responses = list(executor.map(lambda _: client.post("/jobs", json=body), range(8)))
    assert {response.status_code for response in responses} == {202}
    assert len({response.json()["job_id"] for response in responses}) == 1

    response = client.post("/jobs", json={**body, "targets": body["targets"][:1]})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_KEY_CONFLICT"


def test_auth_target_and_stale_product(client, product):
    assert httpx.post(client.base_url.join("/jobs"), json=request_body(product)).status_code == 401
    response = client.post("/jobs", json=request_body(product, targets=[{"platform": "tiktok_shop", "market": "JP"}]))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNSUPPORTED_TARGET"
    response = client.post("/jobs", json=request_body(product, product_version=1))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "STALE_VERSION"


def test_revision_approval_export_and_invalidation(client, product):
    product_id, version, changes = product
    _, artifacts = generate(client, request_body(product))
    assert len(artifacts) == 2
    us = next(draft for draft in artifacts if draft["market"] == "US")
    jp = next(draft for draft in artifacts if draft["market"] == "JP")
    assert "9.4 in (24 cm)" in us["fields"]["title"]
    assert "幅24cm" in jp["fields"]["title"]

    us_url = f"/artifacts/{us['artifact_id']}"
    bad = {**us["fields"], "description": "Antibacterial rate 99.9%"}
    revision = client.post(f"{us_url}/revisions", json={"fields": bad})
    assert revision.status_code == 201, revision.text
    response = client.post(f"{us_url}/approve", json={"version": 2})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "BLOCKING_ISSUES_UNRESOLVED"

    response = client.post(f"{us_url}/revisions", json={"fields": us["fields"]})
    assert response.status_code == 201, response.text
    assert client.post(f"{us_url}/approve", json={"version": 3}).status_code == 200
    response = client.get(f"/products/{product_id}/export.zip")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as exported:
        assert set(exported.namelist()) == {
            "content/amazon-US.json", "content/amazon-US.md", "risk-report.json", "AI_GENERATED.md",
        }

    width = next(fact for fact in changes if fact["value"] == 24)
    response = client.patch(f"/products/{product_id}/facts", json={"facts": [{**width, "value": 26}]})
    assert response.status_code == 200, response.text
    assert set(response.json()["stale_artifacts"]) == {draft["artifact_id"] for draft in artifacts}
    assert response.json()["product_version"] == version + 1
    assert client.get(f"{us_url}/export").json()["error"]["code"] == "STALE_VERSION"
    assert client.get(f"/products/{product_id}/export.zip").status_code == 409
    _, drafts = generate(client, request_body(product, product_version=version + 1, targets=[{
        "platform": "amazon", "market": "JP",
    }]))
    assert "幅26cm" in drafts[0]["fields"]["title"]


def test_new_numeric_claim_is_blocked_and_original_can_be_restored(client, product):
    _, drafts = generate(client, request_body(product))
    us = next(item for item in drafts if item["market"] == "US")
    artifact_url = f"/artifacts/{us['artifact_id']}"
    incorrect = {**us["fields"], "title": "Desk Organizer 10.2 in (26 cm) Wide"}
    revised = client.post(f"{artifact_url}/revisions", json={"fields": incorrect})
    assert revised.status_code == 201, revised.text
    denied = client.post(f"{artifact_url}/approve", json={"version": revised.json()["version"]})
    assert denied.status_code == 409
    assert denied.json()["error"]["code"] == "BLOCKING_ISSUES_UNRESOLVED"
    restored = client.post(f"{artifact_url}/revisions", json={"fields": us["fields"]})
    assert restored.status_code == 201, restored.text
    assert restored.json()["claim_evidence"] == us["claim_evidence"]


def test_targeted_generation_keeps_other_markets_visible(client, product):
    _, original = generate(client, request_body(product))
    jp = next(item for item in original if item["market"] == "JP")
    job_id, generated = generate(client, request_body(product, targets=[{"platform": "amazon", "market": "US"}]))
    assert [draft["market"] for draft in generated] == ["US"]
    response = client.get(f"/jobs/{job_id}/artifacts", params={"scope": "product"})
    assert response.status_code == 200, response.text
    visible = {item["market"]: item for item in response.json()["artifacts"]}
    assert visible["JP"]["artifact_id"] == jp["artifact_id"]
    assert visible["US"]["artifact_id"] == generated[0]["artifact_id"]


def test_upload_rejects_invalid_csv_and_large_stream(client):
    upload = client.post("/products", data={"name": "Test", "category": "home_storage"},
                         files={"files[]": ("supplier.csv", b"width_cm\n24,unexpected\n", "text/csv")})
    assert upload.status_code == 422
    assert upload.json()["error"]["code"] == "INVALID_UPLOAD"
    body = (b" " * (512 * 1024) for _ in range(3))
    response = client.post("/jobs", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 413, response.text
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_explicit_retry_does_not_duplicate_failed_job(client, product):
    product_id, version, _ = product
    path = f"/products/{product_id}/images/jobs"
    body = {"product_version": version, "kinds": ["scene"], "markets": ["US"],
            "providers": [], "n": 1, "idempotency_key": str(uuid4())}
    accepted = client.post(path, json=body)
    assert accepted.status_code == 202, accepted.text
    job_id = accepted.json()["job_id"]
    for _ in range(40):
        job = client.get(f"/jobs/{job_id}").json()
        if job["status"] == "failed":
            break
        time.sleep(0.15)
    else:
        pytest.fail("The image job should fail with no source image")
    assert client.post(path, json=body).json() == {"job_id": job_id}
    retry = client.post(f"/jobs/{job_id}/retry")
    assert retry.status_code == 202, retry.text
    assert retry.json() == {"job_id": job_id}


def test_model_deadline_stops_slow_call(tmp_path, monkeypatch):
    from api import provider

    (tmp_path / "ai.py").write_text("import time\ndef slow():\n    time.sleep(10)\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("USE_FAKE_AI", "false")
    monkeypatch.setenv("AI_CALL_TIMEOUT_SECONDS", "0.25")
    with pytest.raises(provider.ProviderError) as failure:
        provider.invoke("slow")
    assert failure.value.code == "MODEL_TIMEOUT"
    assert failure.value.retryable
