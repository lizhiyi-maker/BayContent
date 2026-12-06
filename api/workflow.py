from psycopg.types.json import Jsonb

from .db import facts_for, new_id


CONTENT_NODES = ("build_brief", "generate_content", "hard_check", "semantic_review")
TARGETS = {("amazon", "US"), ("amazon", "JP"), ("tiktok_shop", "US")}


class ApiError(Exception):
    def __init__(self, status, code, message, action):
        super().__init__(message)
        self.status = status
        self.body = dict(code=code, message=message, action=action)


def missing():
    return ApiError(404, "NOT_FOUND", "找不到该资源", "返回录入页或刷新页面")


def stale():
    return ApiError(409, "STALE_VERSION", "事实或内容版本已经变更", "刷新后重新生成")


def blocked():
    return ApiError(409, "BLOCKING_ISSUES_UNRESOLVED", "还有阻断问题未解决", "完成检查后重新审批")


def product_for(db, tenant, product_id, lock=False):
    sql = "SELECT * FROM products WHERE tenant_id=%s AND product_id=%s"
    product = db.execute(sql + (" FOR UPDATE" if lock else ""), (tenant, product_id)).fetchone()
    if not product:
        raise missing()
    return product


def product_view(product):
    return dict(product_id=product["product_id"], name=product["name"], category=product["category"],
                product_version=product["version"])


def job_view(db, job):
    nodes = db.execute("""
        SELECT name, target, status, attempts, error FROM job_nodes
        WHERE tenant_id=%s AND job_id=%s ORDER BY target, position
    """, (job["tenant_id"], job["job_id"])).fetchall()
    keys = ("job_id", "kind", "product_id", "product_version", "targets", "status", "idempotency_key",
            "created_at", "heartbeat_at")
    return {**{key: job[key] for key in keys}, "nodes": nodes}


def enqueue(db, tenant, product_id, version, kind, targets, key, payload):
    if any((target["platform"], target["market"]) not in TARGETS for target in targets):
        raise ApiError(422, "UNSUPPORTED_TARGET", "暂不支持该平台和市场的组合", "选择美站或日站的支持组合")
    targets = sorted(targets, key=lambda t: (t["platform"], t["market"]))
    if len({(t["platform"], t["market"]) for t in targets}) != len(targets):
        raise ApiError(422, "INVALID_REQUEST", "目标市场重复", "每个站点只选一次")
    product = product_for(db, tenant, product_id, lock=True)
    existing = db.execute("SELECT * FROM jobs WHERE tenant_id=%s AND idempotency_key=%s",
                          (tenant, key)).fetchone()
    if not existing and version != product["version"]:
        raise stale()

    if not existing:
        job_id = new_id("job")
        facts = facts_for(db, tenant, product_id, version)
        inserted = db.execute("""
            INSERT INTO jobs (tenant_id, job_id, product_id, product_version, kind, targets, payload, facts, idempotency_key)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (tenant_id, idempotency_key) DO NOTHING RETURNING job_id
        """, (tenant, job_id, product_id, version, kind, Jsonb(targets), Jsonb(payload), Jsonb(facts), key)).fetchone()
        if inserted:
            nodes = CONTENT_NODES if kind == "content" else ("remove_bg", "generate_scene", "check_fidelity")
            with db.cursor() as cursor:
                cursor.executemany("""
                    INSERT INTO job_nodes (tenant_id, job_id, target, name, position) VALUES (%s,%s,%s,%s,%s)
                """, [(tenant, job_id, f"{target['platform']}/{target['market']}", name, position)
                      for target in targets for position, name in enumerate(nodes)])
            return job_id
        existing = db.execute("SELECT * FROM jobs WHERE tenant_id=%s AND idempotency_key=%s",
                              (tenant, key)).fetchone()

    if (existing["product_id"], existing["product_version"], existing["kind"], existing["targets"], existing["payload"]
        ) != (product_id, version, kind, targets, payload):
        raise ApiError(409, "IDEMPOTENCY_KEY_CONFLICT", "该幂等键已用于另一份请求", "为不同参数使用新的幂等键")
    return existing["job_id"]
