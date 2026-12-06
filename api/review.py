from typing import Literal, Optional

import csv
import io
import json
import re
from collections import Counter
import zipfile

from fastapi import APIRouter, Request
from fastapi.responses import Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, StrictInt

from . import provider
from .db import connect, facts_for, insights_for, new_id, rules_for
from .workflow import ApiError, blocked, missing, product_for, stale

router = APIRouter()


class RevisionFields(BaseModel):
    title: str
    bullets: list[str]
    description: str
    keywords: list[str]
    script: Optional[str] = None


class Revision(BaseModel):
    fields: RevisionFields


class Approval(BaseModel):
    version: StrictInt = Field(gt=0)


def draft_view(row):
    return {**row["data"], "status": row["status"], "version": row["version"]}


def artifact_for(db, tenant, artifact_id):
    row = db.execute("""
        SELECT * FROM artifacts WHERE tenant_id=%s AND artifact_id=%s ORDER BY version DESC LIMIT 1
    """, (tenant, artifact_id)).fetchone()
    if not row:
        raise missing()
    return row


def checks_for(db, tenant, artifact_id, version):
    rows = db.execute("""
        SELECT data FROM checks WHERE tenant_id=%s AND artifact_id=%s AND version=%s ORDER BY check_id
    """, (tenant, artifact_id, version))
    return [row["data"] for row in rows]


def save_artifact(db, tenant, job_id, draft, brief, checks, rules):
    draft["status"] = "needs_review"
    versions = {rule["rule_id"]: rule["version"] for rule in rules}
    db.execute("""
        INSERT INTO artifacts (tenant_id, artifact_id, version, product_id, job_id, status, data, brief, rule_versions)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (tenant, draft["artifact_id"], draft["version"], draft["product_id"], job_id, draft["status"],
          Jsonb(draft), Jsonb(brief), Jsonb(versions)))
    with db.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO checks (tenant_id, artifact_id, version, check_id, data) VALUES (%s,%s,%s,%s,%s)
        """, [(tenant, draft["artifact_id"], draft["version"], check["check_id"],
               Jsonb({**check, "target_id": draft["artifact_id"]})) for check in checks])


@router.get("/jobs/{job_id}/artifacts")
def get_artifacts(request: Request, job_id: str, scope: Literal["job", "product"] = "job"):
    tenant = request.state.tenant_id
    with connect() as db:
        job = db.execute("SELECT product_id FROM jobs WHERE tenant_id=%s AND job_id=%s", (tenant, job_id)).fetchone()
        if not job:
            raise missing()
        if scope == "product":
            rows = db.execute("""
                SELECT DISTINCT ON (a.data->>'platform', a.data->>'market') a.*
                FROM artifacts a JOIN jobs j USING (tenant_id, job_id)
                WHERE a.tenant_id=%s AND a.product_id=%s
                ORDER BY a.data->>'platform', a.data->>'market', j.product_version DESC,
                         j.created_at DESC, j.job_id DESC, a.version DESC
            """, (tenant, job["product_id"])).fetchall()
        else:
            rows = db.execute("""
                SELECT DISTINCT ON (artifact_id) * FROM artifacts WHERE tenant_id=%s AND job_id=%s
                ORDER BY artifact_id, version DESC
            """, (tenant, job_id)).fetchall()
        checks = [check for row in rows for check in checks_for(db, tenant, row["artifact_id"], row["version"])]
        return dict(artifacts=[draft_view(row) for row in rows], checks=checks,
                    briefs=[row["brief"] for row in rows], insights=insights_for(db, tenant))


@router.post("/artifacts/{artifact_id}/revisions", status_code=201)
def revise_artifact(request: Request, artifact_id: str, body: Revision):
    tenant = request.state.tenant_id
    with connect() as db:
        row = artifact_for(db, tenant, artifact_id)
        if row["status"] == "stale":
            raise stale()
        product = product_for(db, tenant, row["product_id"])
        draft = draft_view(row)
        original = db.execute("""
            SELECT data FROM artifacts WHERE tenant_id=%s AND artifact_id=%s ORDER BY version LIMIT 1
        """, (tenant, artifact_id)).fetchone()["data"]
        facts = [f for f in facts_for(db, tenant, row["product_id"], product["version"])
                 if f["verification"] == "seller_confirmed"]
        rules = rules_for(db, tenant, draft, product["category"])
        initial_facts = facts_for(db, tenant, row["product_id"], original["product_version"])
    fields = body.fields.model_dump()
    current_values = {fact["fact_id"]: fact["value"] for fact in facts}
    valid_fact_ids = {fact["fact_id"] for fact in initial_facts
                      if fact["fact_id"] in current_values and current_values[fact["fact_id"]] == fact["value"]
                      and type(current_values[fact["fact_id"]]) is type(fact["value"])}
    draft["fields"] = fields
    draft["claim_evidence"] = [
        item for item in original["claim_evidence"]
        if set(item["fact_ids"]) <= valid_fact_ids and span_present(fields, item)
    ]
    draft["product_version"] = product["version"]
    draft["version"] += 1
    checks = provider.check_content(draft, facts, rules, row["brief"])
    checks += provider.check_content(draft, facts, rules, row["brief"], semantic=True)
    if provider.local_fixture():
        checks.extend(numeric_revision_checks(draft, original))
    with connect() as db:
        current = product_for(db, tenant, row["product_id"], lock=True)
        latest = artifact_for(db, tenant, artifact_id)
        if current["version"] != product["version"] or latest["version"] != row["version"] or latest["status"] == "stale":
            raise stale()
        db.execute("UPDATE artifacts SET status='stale' WHERE tenant_id=%s AND artifact_id=%s AND version=%s",
                   (tenant, artifact_id, row["version"]))
        revoke(db, tenant, "artifact", artifact_id)
        db.execute("""
            UPDATE jobs SET status='needs_review'
            WHERE tenant_id=%s AND job_id=%s AND status IN ('approved','exported')
        """, (tenant, row["job_id"]))
        save_artifact(db, tenant, row["job_id"], draft, row["brief"], checks, rules)
    return draft


NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def numeric_revision_checks(draft, original):
    """The local fixture can verify copied numeric claims against generated evidence."""
    checks = []
    for field, value in draft["fields"].items():
        entries = enumerate(value) if isinstance(value, list) else [(None, value)]
        for index, text in entries:
            if not text:
                continue
            location = field if index is None else f"{field}[{index}]"
            supported = Counter(
                number
                for item in draft["claim_evidence"] if item["field"] == location and item["fact_ids"]
                for number in NUMBER.findall(item["span"])
            )
            prior = original["fields"][field]
            original_text = prior[index] if index is not None and index < len(prior) else prior if index is None else None
            original_claims = [item for item in original["claim_evidence"] if item["field"] == location]
            evidence_lost = any(item not in draft["claim_evidence"] for item in original_claims)
            if (text != original_text or evidence_lost) and Counter(NUMBER.findall(text)) - supported:
                checks.append(dict(
                    check_id=new_id("chk"), target_type="artifact", target_id=draft["artifact_id"], layer="hard",
                    rule_id="claim-evidence-edited", severity="block", field=location, quote=text,
                    problem="修改后的数字缺少商品事实依据", missing_evidence="对应的规格或检测资料",
                    suggestion="先更新并确认商品事实，再定向重新生成内容。",
                ))
    return checks


def span_present(fields, item):
    field = item["field"]
    if "[" in field:
        field, _, index = field.rstrip("]").partition("[")
        values = fields.get(field)
        if not isinstance(values, list) or not index.isdecimal() or int(index) >= len(values):
            return False
        value = values[int(index)]
    else:
        value = fields.get(field)
    return isinstance(value, str) and item["span"] in value


def ensure_local_revision_supported(db, tenant, row):
    # Older approved rows may predate the numeric revision check.
    if row["version"] <= 1 or row["data"]["model"] != "local-fixture":
        return
    original = db.execute("""
        SELECT data FROM artifacts WHERE tenant_id=%s AND artifact_id=%s ORDER BY version LIMIT 1
    """, (tenant, row["artifact_id"])).fetchone()["data"]
    if numeric_revision_checks(draft_view(row), original):
        raise blocked()


def revoke(db, tenant, kind, target_id):
    db.execute("""
        UPDATE approvals SET revoked_at=now()
        WHERE tenant_id=%s AND target_type=%s AND target_id=%s AND revoked_at IS NULL
    """, (tenant, kind, target_id))


def record_approval(db, tenant, row, kind, target_id, version):
    db.execute("""
        INSERT INTO approvals (tenant_id, approval_id, product_id, target_type, target_id, version,
                               approved_by, rule_versions)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
    """, (tenant, new_id("approval"), row["product_id"], kind, target_id, version, tenant, Jsonb(row["rule_versions"])))


@router.post("/artifacts/{artifact_id}/approve")
def approve_artifact(request: Request, artifact_id: str, body: Approval):
    tenant = request.state.tenant_id
    with connect() as db:
        row = artifact_for(db, tenant, artifact_id)
        product_for(db, tenant, row["product_id"], lock=True)
        row = artifact_for(db, tenant, artifact_id)
        if row["version"] != body.version or row["status"] == "stale":
            raise stale()
        issues = checks_for(db, tenant, artifact_id, body.version)
        if any(issue["severity"] == "block" for issue in issues):
            raise blocked()
        ensure_local_revision_supported(db, tenant, row)
        record_approval(db, tenant, row, "artifact", artifact_id, body.version)
        db.execute("UPDATE artifacts SET status='approved' WHERE tenant_id=%s AND artifact_id=%s AND version=%s",
                   (tenant, artifact_id, body.version))
        db.execute("""
            UPDATE jobs SET status='approved' WHERE tenant_id=%s AND job_id=%s AND status='needs_review'
              AND NOT EXISTS (
                SELECT 1 FROM artifacts a WHERE a.tenant_id=jobs.tenant_id AND a.job_id=jobs.job_id
                AND a.status NOT IN ('approved','stale','exported')
              )
        """, (tenant, row["job_id"]))
    return {"status": "approved"}


def image_for(db, tenant, image_id):
    row = db.execute("SELECT * FROM image_candidates WHERE tenant_id=%s AND image_id=%s",
                     (tenant, image_id)).fetchone()
    if not row:
        raise missing()
    return row


def decide_image(request, image_id, status):
    tenant = request.state.tenant_id
    with connect() as db:
        row = image_for(db, tenant, image_id)
        product_for(db, tenant, row["product_id"], lock=True)
        row = image_for(db, tenant, image_id)
        if row["status"] == "blocked":
            raise ApiError(409, "FIDELITY_BLOCKED", "生成图未通过保真检查", "重新生成或选择其他候选图")
        if row["status"] == "stale":
            raise stale()
        if status == "approved":
            if row["status"] not in {"selected", "approved"}:
                raise ApiError(409, "IMAGE_NOT_SELECTED", "请先选择候选图", "选择图片后重新审批")
            record_approval(db, tenant, row, "image", image_id, row["data"]["product_version"])
        if row["status"] != "approved":
            db.execute("UPDATE image_candidates SET status=%s WHERE tenant_id=%s AND image_id=%s",
                       (status, tenant, image_id))
        else:
            status = "approved"
    return {"status": status}


@router.post("/images/{image_id}/select")
def select_image(request: Request, image_id: str):
    return decide_image(request, image_id, "selected")


@router.post("/images/{image_id}/approve")
def approve_image(request: Request, image_id: str):
    return decide_image(request, image_id, "approved")


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode()


def as_markdown(draft):
    fields = draft["fields"]
    lines = [f"# {fields['title']}", "", *[f"- {line}" for line in fields["bullets"]], "", fields["description"],
             "", ", ".join(fields["keywords"])]
    if fields["script"]:
        lines.extend(["", fields["script"]])
    return "\n".join(lines).encode()


def download(body, media_type, filename):
    return Response(body, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/artifacts/{artifact_id}/export")
def export_artifact(request: Request, artifact_id: str, format: str = "json"):
    tenant = request.state.tenant_id
    with connect() as db:
        row = artifact_for(db, tenant, artifact_id)
        product_for(db, tenant, row["product_id"], lock=True)
        row = artifact_for(db, tenant, artifact_id)
        if row["status"] == "stale":
            raise stale()
        if row["status"] not in {"approved", "exported"}:
            raise ApiError(409, "NOT_APPROVED", "请先审批内容", "前往审核页")
        ensure_local_revision_supported(db, tenant, row)
    draft = draft_view(row)
    if format == "json":
        return download(as_json(draft), "application/json", "content.json")
    if format == "md":
        return download(as_markdown(draft), "text/markdown", "content.md")
    if format == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["field", "value"])
        for field, value in draft["fields"].items():
            for cell in value if isinstance(value, list) else [value]:
                if isinstance(cell, str) and cell.lstrip().startswith(("=", "+", "-", "@")):
                    cell = "'" + cell
                writer.writerow([field, cell])
        return download(buffer.getvalue().encode("utf-8-sig"), "text/csv", "content.csv")
    raise ApiError(422, "INVALID_REQUEST", "导出格式可选 json、csv 和 md", "选择另一个格式")


@router.get("/products/{product_id}/export.zip")
def export_zip(request: Request, product_id: str):
    tenant = request.state.tenant_id
    with connect() as db:
        product_for(db, tenant, product_id, lock=True)
        artifacts = db.execute("""
            SELECT DISTINCT ON (a.data->>'platform', a.data->>'market') a.*
            FROM artifacts a JOIN jobs j USING (tenant_id, job_id)
            WHERE a.tenant_id=%s AND a.product_id=%s AND a.status IN ('approved','exported')
            ORDER BY a.data->>'platform', a.data->>'market', j.product_version DESC,
                     j.created_at DESC, j.job_id DESC, a.version DESC
        """, (tenant, product_id)).fetchall()
        images = db.execute("""
            SELECT * FROM image_candidates WHERE tenant_id=%s AND product_id=%s AND status='approved'
        """, (tenant, product_id)).fetchall()
        if not artifacts and not images:
            raise ApiError(409, "NOT_APPROVED", "请先审批至少一份素材", "前往审核页")
        for row in artifacts:
            ensure_local_revision_supported(db, tenant, row)
        checks = [check for row in artifacts for check in checks_for(db, tenant, row["artifact_id"], row["version"])]
        result = io.BytesIO()
        disclosure = ["# AI 生成说明"]
        with zipfile.ZipFile(result, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for row in artifacts:
                draft = draft_view(row)
                target = f"{draft['platform']}-{draft['market']}"
                archive.writestr(f"content/{target}.json", as_json(draft))
                archive.writestr(f"content/{target}.md", as_markdown(draft))
                disclosure.append(f"- {target} · {draft['model']} · {draft['prompt_version']}")
                db.execute("UPDATE artifacts SET status='exported' WHERE tenant_id=%s AND artifact_id=%s AND version=%s",
                           (tenant, row["artifact_id"], row["version"]))
                db.execute("UPDATE jobs SET status='exported' WHERE tenant_id=%s AND job_id=%s AND status='approved'",
                           (tenant, row["job_id"]))
            for row in images:
                data = row["data"]
                archive.writestr(f"images/{row['image_id']}.png", row["body"])
                disclosure.append(f"- {row['image_id']} · {data['model_version']} · 源图 {data['source_image_id']} · {data['prompt']}")
            archive.writestr("risk-report.json", as_json(checks))
            archive.writestr("AI_GENERATED.md", "\n".join(disclosure))
    return download(result.getvalue(), "application/zip", "export.zip")
