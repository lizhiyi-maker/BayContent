import csv
import hashlib
import hmac
import logging
import os
from math import isfinite
from pathlib import Path
from time import time
from typing import Annotated, Literal, Optional, Union
from urllib.parse import urlencode

import psycopg
from fastapi import FastAPI, File, Form, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, StrictBool, StrictFloat, StrictInt, StrictStr, field_validator
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException

from . import provider
from .db import connect, facts_for, insights_for, new_id, save_facts
from .workflow import ApiError, enqueue, job_view, missing, product_for, product_view, stale

app = FastAPI(title="BayContent API", version="0.1.0")
log = logging.getLogger(__name__)
ASSET_SECRET = os.getenv("ASSET_SIGNING_KEY") or os.urandom(32).hex()
WEB_ORIGINS = os.getenv("WEB_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
MEDIA_TYPES = {".csv": "text/csv", ".xlsx": provider.XLSX_MEDIA_TYPE, ".pdf": "application/pdf", ".jpg": "image/jpeg",
               ".jpeg": "image/jpeg", ".png": "image/png"}
FILE_LIMIT = 10 * 1024 * 1024
TOTAL_UPLOAD_LIMIT = 32 * 1024 * 1024


def error_response(error):
    return JSONResponse({"error": error.body}, status_code=error.status)


@app.middleware("http")
async def demo_auth(request: Request, call_next):
    path = request.url.path
    public = path in {"/health", "/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"} or path.startswith("/assets/")
    if request.method in {"POST", "PATCH"}:
        origin = request.headers.get("Origin")
        if request.headers.get("Sec-Fetch-Site") == "cross-site" or (origin and origin not in WEB_ORIGINS):
            return error_response(ApiError(403, "ORIGIN_NOT_ALLOWED", "此来源无法修改商品", "从工作台页面重新操作"))
    if not public:
        expected = os.getenv("DEMO_USER_TOKEN")
        header = request.headers.get("Authorization", "")
        if not expected or not hmac.compare_digest(header.encode(), f"Bearer {expected}".encode()):
            return error_response(ApiError(401, "UNAUTHORIZED", "需要有效的演示令牌", "检查演示账号配置"))
        request.state.tenant_id = "demo"
    return await call_next(request)


class RequestBodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PATCH"}:
            await self.app(scope, receive, send)
            return

        limit = TOTAL_UPLOAD_LIMIT + 64 * 1024 if scope["path"] == "/products" else 1024 * 1024
        length = Headers(scope=scope).get("content-length")
        if length is not None and (not length.isdecimal() or len(length) > 10 or int(length) > limit):
            await request_too_large()(scope, receive, send)
            return

        size = 0
        too_large = False

        async def limited_receive():
            nonlocal size, too_large
            message = await receive()
            size += len(message.get("body", b""))
            if size > limit:
                too_large = True
                raise HTTPException(413, "请求体超过大小限制")
            return message

        async def limited_send(message):
            if not too_large:
                await send(message)
            elif message["type"] == "http.response.start":
                # FastAPI may translate a stream error into a generic body parsing error.
                await request_too_large()(scope, receive, send)

        await self.app(scope, limited_receive, limited_send)


app.add_middleware(RequestBodyLimit)
app.add_middleware(CORSMiddleware, allow_origins=WEB_ORIGINS, allow_methods=["GET", "POST", "PATCH"],
                   allow_headers=["Authorization", "Content-Type"])


def request_too_large():
    return error_response(ApiError(413, "PAYLOAD_TOO_LARGE", "请求体超过大小限制", "减少上传文件或缩小附件"))


@app.exception_handler(provider.ProviderError)
async def on_provider_error(request, error):
    timed_out = error.code == "MODEL_TIMEOUT"
    return error_response(ApiError(
        504 if timed_out else 502, error.code, "模型调用超时" if timed_out else "暂时无法处理模型请求", "稍后重试"
    ))


@app.exception_handler(ApiError)
async def on_api_error(request, error):
    return error_response(error)


@app.exception_handler(RequestValidationError)
async def on_validation_error(request, error):
    return error_response(ApiError(422, "INVALID_REQUEST", "请求字段缺失或格式不正确", "检查接口参数"))


@app.exception_handler(HTTPException)
async def on_http_error(request, error):
    if error.status_code == 413:
        return request_too_large()
    return error_response(ApiError(error.status_code, f"HTTP_{error.status_code}", str(error.detail), "检查请求地址和方法"))


@app.exception_handler(psycopg.OperationalError)
async def on_database_error(request, error):
    return error_response(ApiError(503, "DATABASE_UNAVAILABLE", "暂时无法连接数据库", "稍后重试"))


@app.exception_handler(Exception)
async def on_unexpected_error(request, error):
    log.error("Request failed with %s", type(error).__name__)
    return error_response(ApiError(500, "INTERNAL_ERROR", "处理请求时出现错误", "稍后重试"))


class Target(BaseModel):
    platform: str
    market: str


class JobSubmission(BaseModel):
    product_id: str = Field(min_length=1, max_length=128)
    product_version: StrictInt = Field(gt=0)
    kind: Literal["content"]
    targets: list[Target] = Field(min_length=1, max_length=3)
    idempotency_key: str = Field(min_length=1, max_length=512)


class ImageSubmission(BaseModel):
    product_version: StrictInt = Field(gt=0)
    kinds: list[Literal["white_main", "scene", "infographic"]] = Field(min_length=1, max_length=3)
    markets: list[str] = Field(min_length=1, max_length=2)
    providers: list[str] = Field(max_length=4)
    n: StrictInt = Field(ge=1, le=4)
    idempotency_key: str = Field(min_length=1, max_length=512)


class FactChange(BaseModel):
    fact_id: str
    value: Optional[Union[StrictStr, StrictInt, StrictFloat, StrictBool]]
    verification: Literal["extracted", "seller_confirmed", "conflict", "missing"]

    @field_validator("value")
    @classmethod
    def finite_number(cls, value):
        if isinstance(value, float) and not isfinite(value):
            raise ValueError("Fact values must be finite")
        return value


class FactChanges(BaseModel):
    facts: list[FactChange]


class JobAccepted(BaseModel):
    job_id: str


@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT 1")
    return {"status": "ok"}


@app.post("/jobs", status_code=202, response_model=JobAccepted)
def create_job(request: Request, body: JobSubmission):
    with connect() as db:
        job_id = enqueue(db, request.state.tenant_id, body.product_id, body.product_version, body.kind,
                         [target.model_dump() for target in body.targets], body.idempotency_key, {})
    return {"job_id": job_id}


@app.post("/jobs/{job_id}/retry", status_code=202, response_model=JobAccepted)
def retry_job(request: Request, job_id: str):
    tenant = request.state.tenant_id
    with connect() as db:
        job = db.execute("SELECT * FROM jobs WHERE tenant_id=%s AND job_id=%s", (tenant, job_id)).fetchone()
        if not job:
            raise missing()
        product = product_for(db, tenant, job["product_id"], lock=True)
        job = db.execute("SELECT * FROM jobs WHERE tenant_id=%s AND job_id=%s FOR UPDATE", (tenant, job_id)).fetchone()
        if job["product_version"] != product["version"]:
            raise stale()
        if job["status"] in {"queued", "running"}:
            return {"job_id": job_id}
        if job["status"] != "failed":
            raise ApiError(409, "JOB_NOT_RETRYABLE", "只有失败的任务可以重试", "查看任务状态")
        db.execute("""
            UPDATE job_nodes SET status='pending', attempts=0, error=NULL
            WHERE tenant_id=%s AND job_id=%s AND status<>'done'
        """, (tenant, job_id))
        db.execute("""
            UPDATE jobs SET status='queued', claim_id=NULL, heartbeat_at=now()
            WHERE tenant_id=%s AND job_id=%s
        """, (tenant, job_id))
    return {"job_id": job_id}


@app.get("/jobs/{job_id}")
def get_job(request: Request, job_id: str):
    with connect() as db:
        job = db.execute("SELECT * FROM jobs WHERE tenant_id=%s AND job_id=%s",
                         (request.state.tenant_id, job_id)).fetchone()
        if not job:
            raise missing()
        return job_view(db, job)


@app.post("/products", status_code=201)
def create_product(request: Request, name: Annotated[str, Form(min_length=1, max_length=160)],
                   category: Annotated[str, Form(min_length=1, max_length=80)],
                   files: Annotated[list[UploadFile], File(alias="files[]")]):
    if len(files) > 12:
        raise ApiError(422, "TOO_MANY_FILES", "一次最多上传 12 个文件", "减少上传文件")
    if sum(upload.size or 0 for upload in files) > TOTAL_UPLOAD_LIMIT:
        raise ApiError(413, "PAYLOAD_TOO_LARGE", "附件合计超过 32 MB", "减少上传文件或缩小附件")
    sources = []
    for upload in files:
        filename = Path(upload.filename or "").name
        media_type = MEDIA_TYPES.get(Path(filename).suffix.lower())
        body = upload.file.read(FILE_LIMIT + 1)
        if not media_type or not body or len(body) > FILE_LIMIT:
            raise ApiError(422, "INVALID_UPLOAD", "请上传 10 MB 以内的 XLSX、CSV、PNG 或 JPEG 文件", "检查附件")
        if media_type.startswith("image/"):
            from PIL import Image, UnidentifiedImageError
            from io import BytesIO

            try:
                with Image.open(BytesIO(body)) as image:
                    if image.get_format_mimetype() != media_type:
                        raise ValueError("Unexpected image format")
                    image.verify()
            except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
                raise ApiError(422, "INVALID_UPLOAD", "上传的图像格式不匹配或文件已损坏", "检查图片")
        if media_type == "application/pdf" and not body.startswith(b"%PDF-"):
            raise ApiError(422, "INVALID_UPLOAD", "PDF 文件格式不正确", "检查附件")
        if media_type == "application/pdf":
            raise ApiError(422, "UNSUPPORTED_FILE", "请使用规格表原文件提取规格", "请上传 XLSX 或 CSV")
        sources.append(dict(source_id=new_id("src"), filename=filename, media_type=media_type, body=body))
    product_id = new_id("sku")
    screenshot_tables = provider.recognize_screenshot_tables(sources)
    screenshot_ids = {table["source_id"] for table in screenshot_tables}
    try:
        facts = provider.extract_facts([*sources, *screenshot_tables], product_id, 1)
    except provider.ProviderError as error:
        if error.code in {"BAD_TABLE", "BAD_FACTS", "NEEDS_INPUT_MISSING_FACT"}:
            raise ApiError(422, "INVALID_UPLOAD", "无法读取供应商资料", "检查 XLSX 或 CSV 的表头、数据行及文件格式") from error
        raise
    except (csv.Error, ValueError):
        raise ApiError(422, "INVALID_UPLOAD", "无法读取供应商资料", "检查 XLSX 或 CSV 的表头和文件格式")
    tenant = request.state.tenant_id
    with connect() as db:
        db.execute("INSERT INTO products (tenant_id, product_id, name, category) VALUES (%s,%s,%s,%s)",
                   (tenant, product_id, name, category))
        for source in sources:
            db.execute("""
                INSERT INTO sources (tenant_id, source_id, product_id, filename, media_type, body)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (tenant, source["source_id"], product_id, source["filename"], source["media_type"], source["body"]))
            if source["media_type"].startswith("image/") and source["source_id"] not in screenshot_ids:
                db.execute("INSERT INTO product_images (tenant_id, source_image_id, product_id) VALUES (%s,%s,%s)",
                           (tenant, source["source_id"], product_id))
        save_facts(db, tenant, product_id, 1, facts)
    return {"product_id": product_id, "product_version": 1, "facts": facts}


def asset_signature(tenant, kind, identifier, expires):
    return hmac.new(ASSET_SECRET.encode(), f"{tenant}/{kind}/{identifier}/{expires}".encode(), hashlib.sha256).hexdigest()


def asset_url(tenant, kind, identifier):
    expires = int(time()) + 3600
    base = os.getenv("API_PUBLIC_URL", "http://localhost:8000").rstrip("/")
    query = urlencode({"expires": expires, "sig": asset_signature(tenant, kind, identifier, expires)})
    return f"{base}/assets/{kind}/{identifier}?{query}"


def originals_for(db, tenant, product_id):
    originals = db.execute("SELECT source_image_id FROM product_images WHERE tenant_id=%s AND product_id=%s",
                           (tenant, product_id)).fetchall()
    return [{**row, "url": asset_url(tenant, "source", row["source_image_id"])} for row in originals]


@app.get("/assets/{kind}/{identifier}", include_in_schema=False)
def get_asset(kind: Literal["source", "candidate"], identifier: str, expires: int, sig: str):
    tenant = "demo"
    if expires < int(time()) or not hmac.compare_digest(
        sig.encode(), asset_signature(tenant, kind, identifier, expires).encode()
    ):
        raise missing()
    with connect() as db:
        if kind == "source":
            row = db.execute("""
                SELECT sources.body, sources.media_type FROM sources
                JOIN product_images ON (product_images.tenant_id, product_images.source_image_id)
                                      = (sources.tenant_id, sources.source_id)
                WHERE sources.tenant_id=%s AND sources.source_id=%s
            """, (tenant, identifier)).fetchone()
        else:
            row = db.execute("SELECT body, 'image/png' AS media_type FROM image_candidates WHERE tenant_id=%s AND image_id=%s",
                             (tenant, identifier)).fetchone()
        if not row:
            raise missing()
        return Response(row["body"], media_type=row["media_type"],
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=60"})


@app.get("/products")
def list_products(request: Request, limit: Annotated[int, Query(ge=1, le=100)] = 50):
    with connect() as db:
        products = db.execute("""
            SELECT * FROM products WHERE tenant_id=%s ORDER BY created_at DESC, product_id DESC LIMIT %s
        """, (request.state.tenant_id, limit)).fetchall()
    return {"products": [product_view(product) for product in products]}


@app.get("/products/{product_id}")
def get_product(request: Request, product_id: str):
    tenant = request.state.tenant_id
    with connect() as db:
        product = product_for(db, tenant, product_id)
        jobs = db.execute("""
            SELECT * FROM jobs WHERE tenant_id=%s AND product_id=%s ORDER BY created_at DESC, job_id DESC LIMIT 20
        """, (tenant, product_id)).fetchall()
        return dict(product=product_view(product), facts=facts_for(db, tenant, product_id, product["version"]),
                    images=originals_for(db, tenant, product_id), latest_jobs=[job_view(db, job) for job in jobs])


def invalidate(db, tenant, product_id, changed):
    artifacts = db.execute("""
        UPDATE artifacts SET status='stale'
        WHERE tenant_id=%s AND product_id=%s AND status<>'stale'
          AND EXISTS (
            SELECT 1 FROM jsonb_array_elements(data->'claim_evidence') AS claim
            WHERE (claim->'fact_ids') ?| %s
          ) RETURNING artifact_id, version
    """, (tenant, product_id, changed)).fetchall()
    images = db.execute("""
        UPDATE image_candidates SET status='stale'
        WHERE tenant_id=%s AND product_id=%s AND status NOT IN ('stale','blocked')
          AND (data->'depends_on_facts') ?| %s
        RETURNING image_id, (data->>'product_version')::integer AS version
    """, (tenant, product_id, changed)).fetchall()
    for kind, rows, key in (("artifact", artifacts, "artifact_id"), ("image", images, "image_id")):
        with db.cursor() as cursor:
            cursor.executemany("""
                UPDATE approvals SET revoked_at=now()
                WHERE tenant_id=%s AND target_type=%s AND target_id=%s AND version=%s AND revoked_at IS NULL
            """, [(tenant, kind, row[key], row["version"]) for row in rows])
    return sorted({row["artifact_id"] for row in artifacts}), sorted({row["image_id"] for row in images})


@app.patch("/products/{product_id}/facts")
def patch_facts(request: Request, product_id: str, body: FactChanges):
    tenant = request.state.tenant_id
    changes = {item.fact_id: item for item in body.facts}
    if len(changes) != len(body.facts):
        raise ApiError(422, "INVALID_REQUEST", "事实字段重复", "每个事实只提交一次")
    with connect() as db:
        product = product_for(db, tenant, product_id, lock=True)
        version = product["version"]
        facts = facts_for(db, tenant, product_id, version)
        if not changes.keys() <= {fact["fact_id"] for fact in facts}:
            raise missing()
        changed = []
        for fact in facts:
            patch = changes.get(fact["fact_id"])
            if patch and (type(fact["value"]) is not type(patch.value)
                          or (fact["value"], fact["verification"]) != (patch.value, patch.verification)):
                from ai.facts import validate_fact_value

                next_value = patch.value
                if patch.verification == "missing":
                    next_value = None
                try:
                    next_value, unit = validate_fact_value(
                        fact["field"], next_value, fact["unit"], required=patch.verification != "missing"
                    )
                except ValueError as error:
                    raise ApiError(422, "INVALID_FACT_VALUE", str(error), "按字段所示单位输入规格") from error
                fact.update(value=next_value, unit=unit, verification=patch.verification)
                changed.append(patch.fact_id)
        stale_artifacts, stale_images = [], []
        if changed:
            version += 1
            db.execute("UPDATE products SET version=%s WHERE tenant_id=%s AND product_id=%s",
                       (version, tenant, product_id))
            for fact in facts:
                fact["product_version"] = version
            save_facts(db, tenant, product_id, version, facts)
            stale_artifacts, stale_images = invalidate(db, tenant, product_id, changed)
        return dict(product_version=version, stale_artifacts=stale_artifacts, stale_images=stale_images)


@app.post("/products/{product_id}/images/jobs", status_code=202, response_model=JobAccepted)
def create_image_job(request: Request, product_id: str, body: ImageSubmission):
    targets = [{"platform": "amazon", "market": market} for market in body.markets]
    payload = {"kinds": sorted(set(body.kinds)), "providers": body.providers, "n": body.n}
    with connect() as db:
        job_id = enqueue(db, request.state.tenant_id, product_id, body.product_version, "image", targets,
                         body.idempotency_key, payload)
    return {"job_id": job_id}


@app.get("/products/{product_id}/images")
def get_images(request: Request, product_id: str):
    tenant = request.state.tenant_id
    with connect() as db:
        product_for(db, tenant, product_id)
        rows = db.execute("""
            SELECT image_id, data, status FROM image_candidates WHERE tenant_id=%s AND product_id=%s
            ORDER BY created_at, image_id
        """, (tenant, product_id)).fetchall()
        return dict(originals=originals_for(db, tenant, product_id),
                    candidates=[{**row["data"], "status": row["status"],
                                 "url": asset_url(tenant, "candidate", row["image_id"])} for row in rows])


from .review import router as review_router

app.include_router(review_router)
