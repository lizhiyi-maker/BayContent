import argparse
from pathlib import Path

import yaml
from psycopg.types.json import Jsonb

from .db import connect, save_facts

DEMO_CSV = b"name,material,tiers,width_cm,depth_cm,height_cm,weight_g\nBamboo Desk Organizer,bamboo,2,24,14,30,680\n"


def import_seeds(db, tenant, root):
    for kind, key in (("rules", "rule_id"), ("insights", "insight_id")):
        folder = root / kind
        for path in sorted(folder.rglob("*")):
            if path.suffix not in {".json", ".yml", ".yaml"}:
                continue
            for document in yaml.safe_load_all(path.read_text(encoding="utf-8")):
                if document is None:
                    continue
                items = document if isinstance(document, list) else document.get(kind, [document])
                for item in items:
                    if kind == "rules":
                        db.execute("""
                            INSERT INTO rules (tenant_id, rule_id, version, data) VALUES (%s,%s,%s,%s)
                            ON CONFLICT (tenant_id, rule_id, version) DO UPDATE SET data=excluded.data
                        """, (tenant, item[key], item["version"], Jsonb(item)))
                    else:
                        db.execute("""
                            INSERT INTO insights (tenant_id, insight_id, data) VALUES (%s,%s,%s)
                            ON CONFLICT (tenant_id, insight_id) DO UPDATE SET data=excluded.data
                        """, (tenant, item[key], Jsonb(item)))


def seed_demo(db, tenant, data_root=Path("data")):
    from .provider import extract_facts

    product_id = "sku-demo-01"
    inserted = db.execute("""
        INSERT INTO products (tenant_id, product_id, name, category)
        VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING product_id
    """, (tenant, product_id, "竹制桌面收纳架（2 层）", "home_storage")).fetchone()
    if not inserted:
        return
    sample = data_root / "products" / "supplier-sheet-v1.csv"
    source = dict(source_id="supplier-sheet-v1", filename="supplier-sheet-v1.csv",
                  media_type="text/csv", body=sample.read_bytes() if sample.is_file() else DEMO_CSV)
    db.execute("""
        INSERT INTO sources (tenant_id, source_id, product_id, filename, media_type, body)
        VALUES (%s,%s,%s,%s,%s,%s)
    """, (tenant, source["source_id"], product_id, source["filename"], source["media_type"], source["body"]))
    facts = extract_facts([source], product_id, 1)
    for fact in facts:
        if fact["verification"] == "extracted":
            fact["verification"] = "seller_confirmed"
        if fact["field"] == "width_cm":
            fact["fact_id"] = "fact-17"
    save_facts(db, tenant, product_id, 1, facts)
    photo = data_root / "products" / "photo-01.png"
    if photo.is_file():
        db.execute("""
            INSERT INTO sources (tenant_id, source_id, product_id, filename, media_type, body)
            VALUES (%s,'photo-01',%s,%s,'image/png',%s)
        """, (tenant, product_id, photo.name, photo.read_bytes()))
        db.execute("""
            INSERT INTO product_images (tenant_id, source_image_id, product_id)
            VALUES (%s,'photo-01',%s)
        """, (tenant, product_id))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    with connect() as db:
        import_seeds(db, "demo", args.data)
        if args.demo:
            seed_demo(db, "demo", args.data)
