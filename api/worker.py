import base64
import logging
import time
from threading import Event, Thread

from psycopg.types.json import Jsonb

from . import provider
from .db import connect, insights_for, new_id, rules_for
from .review import save_artifact
from .workflow import ApiError, product_for

log = logging.getLogger(__name__)
MAX_NODE_ATTEMPTS = 3


class ClaimLost(Exception):
    pass


def claim():
    with connect() as db:
        db.execute("""
            UPDATE jobs SET status='queued', claim_id=NULL
            WHERE status='running' AND heartbeat_at < now() - interval '60 seconds'
        """)
        return db.execute("""
            UPDATE jobs SET status='running', claim_id=%s, heartbeat_at=now()
            WHERE (tenant_id, job_id) = (
                SELECT tenant_id, job_id FROM jobs WHERE status='queued'
                ORDER BY created_at, job_id LIMIT 1 FOR UPDATE SKIP LOCKED
            )
            RETURNING *
        """, (new_id("claim"),)).fetchone()


def owns(db, job):
    return db.execute("""
        SELECT 1 FROM jobs WHERE tenant_id=%s AND job_id=%s AND claim_id=%s AND status='running' FOR UPDATE
    """, (job["tenant_id"], job["job_id"], job["claim_id"])).fetchone()


def status(db, job, value):
    db.execute("UPDATE jobs SET status=%s, claim_id=NULL WHERE tenant_id=%s AND job_id=%s AND claim_id=%s",
               (value, job["tenant_id"], job["job_id"], job["claim_id"]))


def pulse(job, stop):
    while not stop.wait(10):
        try:
            with connect() as db:
                db.execute("""
                    UPDATE jobs SET heartbeat_at=now()
                    WHERE tenant_id=%s AND job_id=%s AND claim_id=%s AND status='running'
                """, (job["tenant_id"], job["job_id"], job["claim_id"]))
        except Exception as error:
            log.warning("Heartbeat failed for %s (%s)", job["job_id"], type(error).__name__)


def node(db, job, target, name, position):
    db.execute("""
        INSERT INTO job_nodes (tenant_id, job_id, target, name, position) VALUES (%s,%s,%s,%s,%s)
        ON CONFLICT DO NOTHING
    """, (job["tenant_id"], job["job_id"], target, name, position))
    return db.execute("""
        SELECT * FROM job_nodes WHERE tenant_id=%s AND job_id=%s AND target=%s AND name=%s
    """, (job["tenant_id"], job["job_id"], target, name)).fetchone()


def step(job, target, name, position, run):
    keys = (job["tenant_id"], job["job_id"], target, name)
    while True:
        with connect() as db:
            if not owns(db, job):
                raise ClaimLost()
            item = node(db, job, target, name, position)
            if item["status"] == "done":
                return item["result"]
            if item["attempts"] >= MAX_NODE_ATTEMPTS:
                error = ApiError(503, "NODE_ATTEMPTS_EXHAUSTED", "节点重试次数已用完", "检查配置后重试任务")
                db.execute("""
                    UPDATE job_nodes SET status='failed', error=%s
                    WHERE (tenant_id, job_id, target, name)=(%s,%s,%s,%s)
                """, (Jsonb(error.body), *keys))
            else:
                error = None
                db.execute("""
                    UPDATE job_nodes SET status='running', attempts=attempts+1, error=NULL
                    WHERE (tenant_id, job_id, target, name)=(%s,%s,%s,%s)
                """, keys)
        if error:
            raise error
        started = time.monotonic()
        try:
            result = run()
        except Exception as error:
            body = getattr(error, "body", None) or {
                "code": getattr(error, "code", "NODE_FAILED"),
                "message": "模型调用超时" if getattr(error, "code", None) == "MODEL_TIMEOUT" else "执行步骤失败",
                "action": "检查模型或输入配置后重试",
            }
            retry = getattr(error, "retryable", False) and item["attempts"] + 1 < MAX_NODE_ATTEMPTS
            log.warning("%s %s %s failed after %.2fs (%s)", job["job_id"], target, name,
                        time.monotonic() - started, body["code"])
            with connect() as db:
                if not owns(db, job):
                    raise ClaimLost()
                db.execute("""
                    UPDATE job_nodes SET status=%s, error=%s WHERE (tenant_id, job_id, target, name)=(%s,%s,%s,%s)
                """, ("pending" if retry else "failed", Jsonb(body), *keys))
            if retry:
                continue
            raise
        with connect() as db:
            if not owns(db, job):
                raise ClaimLost()
            db.execute("""
                UPDATE job_nodes SET status='done', result=%s
                WHERE (tenant_id, job_id, target, name)=(%s,%s,%s,%s)
            """, (Jsonb(result), *keys))
        log.info("%s %s %s finished in %.2fs", job["job_id"], target, name, time.monotonic() - started)
        return result


def process_content(job, target, product, facts, rules, insights):
    name = f"{target['platform']}/{target['market']}"
    target_id = f"{job['job_id']}-{target['platform']}-{target['market']}"
    brief = step(job, name, "build_brief", 0, lambda: provider.build_brief(facts, product, target, rules, insights))
    brief.update(brief_id=f"brief-{target_id}", product_id=product["product_id"],
                 product_version=product["product_version"], **target)
    identity = dict(artifact_id=f"art-{target_id}", brief_id=brief["brief_id"], version=1,
                    product_id=product["product_id"], product_version=product["product_version"], **target)
    draft = step(job, name, "generate_content", 1, lambda: provider.generate_content(brief, facts, rules))
    draft.update(identity)

    def check(draft, position, suffix=""):
        hard = step(job, name, "hard_check" + suffix, position,
                    lambda: provider.check_content(draft, facts, rules, brief))
        semantic = step(job, name, "semantic_review" + suffix, position + 1,
                        lambda: provider.check_content(draft, facts, rules, brief, semantic=True))
        return hard + semantic

    checks = check(draft, 2)
    if not provider.local_fixture():
        for round_number in range(1, 3):
            if not any(item["severity"] in {"block", "warn"} for item in checks):
                break
            position = 4 + 3 * (round_number - 1)
            draft = step(job, name, f"revise_{round_number}", position,
                         lambda: provider.revise(draft, checks, facts))
            draft.update(identity)
            checks = check(draft, position + 1, f"_{round_number}")
    return draft, brief, checks, rules


def image_step_source(job, target, photo):
    if not photo:
        raise ApiError(422, "IMAGE_SOURCE_MISSING", "该商品没有实拍图", "先上传商品图片")
    if provider.local_fixture():
        raise ApiError(503, "IMAGE_PROVIDER_UNAVAILABLE", "本地模拟模式未接入生图模型", "接入成员 C 的图片模块")
    cutout = provider.invoke("remove_bg", photo["body"])
    # Binary fields stay outside model JSON serialization.
    return {key: {"base64": base64.b64encode(value).decode()} if isinstance(value, bytes) else value
            for key, value in cutout.model_dump().items()}


def image_step_generate(job, photo, cutout, target, product, facts, rules, insights):
    result = []
    payload = job["payload"]
    for kind in payload["kinds"]:
        m = provider.models()
        rule_models = [m.Rule.model_validate(rule) for rule in rules]
        if kind == "white_main":
            candidates = [provider.invoke("make_white_main", cutout, rule_models)]
        elif kind == "scene":
            brief = provider.build_brief(facts, product, target, rules, insights)
            candidates = []
            last_error = None
            for image_provider in payload["providers"]:
                try:
                    candidates.extend(provider.invoke("generate_scene", cutout, m.Brief.model_validate(brief),
                                                       [image_provider], payload["n"], None))
                except Exception as error:
                    if not getattr(error, "retryable", False):
                        raise
                    last_error = error
            if not candidates and last_error:
                raise last_error
        else:
            base = provider.invoke("make_white_main", cutout, rule_models)
            candidates = [provider.invoke("render_infographic", base.png,
                                          [m.Fact.model_validate(fact) for fact in facts],
                                          "ja-JP" if target["market"] == "JP" else "en-US")]
        for candidate in candidates:
            image_id = new_id("img")
            data = candidate.model_dump(mode="json", exclude={"png"})
            data.update(image_id=image_id, product_id=product["product_id"], product_version=product["product_version"],
                        source_image_id=photo["source_id"], kind=kind, storage_path=f"images/{image_id}.png", **target)
            result.append({"data": data, "png": base64.b64encode(candidate.png).decode()})
    return result


def process_images(job, target, product, facts, rules, insights, photo):
    name = f"{target['platform']}/{target['market']}"
    cutout_data = step(job, name, "remove_bg", 0, lambda: image_step_source(job, target, photo))
    cutout = provider.models().Cutout.model_validate({
        key: base64.b64decode(value["base64"]) if isinstance(value, dict) and "base64" in value else value
        for key, value in cutout_data.items()
    })
    results = step(job, name, "generate_scene", 1,
                   lambda: image_step_generate(job, photo, cutout, target, product, facts, rules, insights))

    def check():
        for result in results:
            fidelity = provider.invoke("check_fidelity", base64.b64decode(result["png"]), cutout)
            result["data"]["fidelity"] = fidelity.model_dump(mode="json")
        return results

    checked = step(job, name, "check_fidelity", 2, check)
    return checked, rules


def publish(db, job, tenant, outputs):
    for output in outputs:
        if job["kind"] == "content":
            save_artifact(db, tenant, job["job_id"], *output)
            continue
        candidates, rules = output
        versions = {rule["rule_id"]: rule["version"] for rule in rules}
        for candidate in candidates:
            data = candidate["data"]
            data["status"] = "candidate" if data["fidelity"]["passed"] else "blocked"
            db.execute("""
                INSERT INTO image_candidates (tenant_id, image_id, product_id, job_id, status, data, body, rule_versions)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            """, (tenant, data["image_id"], job["product_id"], job["job_id"], data["status"],
                  Jsonb(data), base64.b64decode(candidate["png"]), Jsonb(versions)))


def process(job):
    tenant, product_id = job["tenant_id"], job["product_id"]
    facts = [fact for fact in job["facts"] if fact["verification"] == "seller_confirmed" and fact["value"] is not None]
    with connect() as db:
        current = product_for(db, tenant, product_id, lock=True)
        if current["version"] != job["product_version"]:
            if owns(db, job):
                status(db, job, "cancelled")
            return
        product = dict(product_id=product_id, product_version=job["product_version"], category=current["category"])
        bundles = [(target, rules_for(db, tenant, target, current["category"])) for target in job["targets"]]
        insights = insights_for(db, tenant)
        photo = None
        if job["kind"] == "image":
            photo = db.execute("""
                SELECT s.source_id, s.body FROM sources s JOIN product_images i
                ON (s.tenant_id, s.source_id)=(i.tenant_id, i.source_image_id)
                WHERE i.tenant_id=%s AND i.product_id=%s ORDER BY i.created_at,i.source_image_id LIMIT 1
            """, (tenant, product_id)).fetchone()
    conflict = any(fact["verification"] == "conflict" for fact in job["facts"])
    missing_fields = []
    if job["kind"] == "content" and not provider.local_fixture():
        from ai.brief import REQUIRED_FIELDS

        confirmed_fields = {fact["field"] for fact in facts}
        missing_fields = [field for field in REQUIRED_FIELDS if field not in confirmed_fields]
    if job["kind"] == "content" and (not facts or conflict or missing_fields):
        message = "请先确认供应商事实"
        if conflict:
            message = "供应商资料存在冲突"
        elif missing_fields:
            message = f"请补充并确认这些字段：{', '.join(missing_fields)}"
        error = {
            "code": "NEEDS_INPUT_FACT_CONFLICT" if conflict else "NEEDS_INPUT_MISSING_FACT",
            "message": message,
            "action": "回到事实确认页更新资料后重新生成",
        }
        with connect() as db:
            if owns(db, job):
                db.execute("""
                    UPDATE job_nodes SET status='needs_input', error=%s
                    WHERE tenant_id=%s AND job_id=%s AND name='build_brief'
                """, (Jsonb(error), tenant, job["job_id"]))
                status(db, job, "needs_input")
        return

    if job["kind"] == "content":
        outputs = [process_content(job, target, product, facts, rules, insights) for target, rules in bundles]
    else:
        outputs = [process_images(job, target, product, facts, rules, insights, photo) for target, rules in bundles]

    with connect() as db:
        current = product_for(db, tenant, product_id, lock=True)
        if not owns(db, job):
            raise ClaimLost()
        if current["version"] != job["product_version"]:
            status(db, job, "cancelled")
            return
        publish(db, job, tenant, outputs)
        status(db, job, "needs_review")


def run_once():
    job = claim()
    if not job:
        return False
    stop = Event()
    heartbeat = Thread(target=pulse, args=(job, stop), daemon=True)
    heartbeat.start()
    try:
        process(job)
    except ClaimLost:
        log.info("Claim expired for %s", job["job_id"])
    except Exception as error:
        log.warning("Job %s failed (%s)", job["job_id"], type(error).__name__)
        with connect() as db:
            if owns(db, job):
                status(db, job, "failed")
    finally:
        stop.set()
        heartbeat.join()
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            if not run_once():
                time.sleep(0.5)
        except KeyboardInterrupt:
            break
        except Exception as error:
            log.warning("Worker iteration failed (%s)", type(error).__name__)
            time.sleep(2)
