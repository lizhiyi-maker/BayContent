import os
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5)


def migrate():
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(84267412)")
        db.execute("""
            CREATE TABLE IF NOT EXISTS baycontent_migrations (
                name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        applied = {row["name"] for row in db.execute("SELECT name FROM baycontent_migrations")}
        for path in sorted((Path(__file__).parent / "migrations").glob("*.sql")):
            if path.name not in applied:
                db.execute(path.read_text(encoding="utf-8"))
                db.execute("INSERT INTO baycontent_migrations (name) VALUES (%s)", (path.name,))


def new_id(prefix):
    return f"{prefix}-{uuid4().hex}"


def facts_for(db, tenant, product_id, version):
    rows = db.execute("""
        SELECT data FROM product_facts WHERE tenant_id=%s AND product_id=%s AND version=%s
        ORDER BY fact_id
    """, (tenant, product_id, version))
    return [row["data"] for row in rows]


def save_facts(db, tenant, product_id, version, facts):
    with db.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO product_facts (tenant_id, product_id, fact_id, version, data)
            VALUES (%s,%s,%s,%s,%s)
        """, [(tenant, product_id, fact["fact_id"], version, Jsonb(fact)) for fact in facts])


def rules_for(db, tenant, target, category):
    rows = db.execute("""
        SELECT DISTINCT ON (rule_id) data FROM rules WHERE tenant_id=%s
          AND data->>'platform'=%s AND data->>'marketplace'=%s AND data->>'category'=%s
        ORDER BY rule_id, version DESC
    """, (tenant, target["platform"], target["market"], category))
    return [row["data"] for row in rows]


def insights_for(db, tenant):
    return [row["data"] for row in db.execute(
        "SELECT data FROM insights WHERE tenant_id=%s ORDER BY insight_id", (tenant,)
    )]


if __name__ == "__main__":
    migrate()
