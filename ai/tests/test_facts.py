"""extract_facts 的真实解析测试（H14 第一块）。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import ai
from ai.facts import extract_facts, has_conflict
from ai.models import SourceFile

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "data" / "products" / "supplier-sheet-v1.csv"


def seed_facts():
    return extract_facts([SourceFile(filename=SEED.name, content=SEED.read_bytes())])


def test_seed_sheet_is_parsed_completely():
    facts = seed_facts()
    assert len(facts) == 10
    by_field = {f.field: f for f in facts}
    assert by_field["width_cm"].value == 24 and by_field["width_cm"].unit == "cm"
    assert by_field["weight_g"].value == 900 and by_field["weight_g"].unit == "g"  # 0.9 kg 已换算
    assert by_field["layers"].value == 2 and by_field["layers"].unit is None
    assert by_field["battery_required"].value is False
    assert by_field["material"].value == "竹"
    assert by_field["width_cm"].fact_id == "fact-17"  # 演示脚本引用的编号不能变
    assert {f.product_id for f in facts} == {"sku-demo-01"}
    assert {f.source_id for f in facts} == {"supplier-sheet-v1"}
    assert {f.verification for f in facts if f.field != "load_capacity_kg"} == {"extracted"}


def test_missing_field_stays_missing():
    by_field = {f.field: f for f in seed_facts()}
    cap = by_field["load_capacity_kg"]
    assert cap.verification == "missing"
    assert cap.value is None
    assert cap.fact_id == "fact-26"


def test_parsed_facts_match_contract_examples():
    """示例 JSON 与真解析必须一致，否则 A 的 mock 和真实链路会分叉。"""
    payload = json.loads((ROOT / "contracts" / "examples" / "api_product_create.json").read_text(encoding="utf-8"))
    got = [f.model_dump(mode="json") for f in seed_facts()]
    for expected, actual in zip(payload["facts"], got):
        if expected["verification"] == "seller_confirmed":
            expected = {**expected, "verification": "extracted"}
        assert expected == actual, f"{actual['field']} 与示例不一致"


@pytest.mark.parametrize("raw,header,field,expect_value,expect_unit", [
    ("9.4 in", "宽度", "width_cm", 23.88, "cm"),
    ("240mm", "宽度", "width_cm", 24, "cm"),
    ("1.5", "高度", "height_cm", 1.5, "cm"),
    ("2", "层数", "layers", 2, None),
])
def test_unit_conversion(raw, header, field, expect_value, expect_unit):
    csv_text = f"字段,值,单位\n{header},{raw},\n"
    facts = extract_facts([SourceFile(filename="p1.csv", content=csv_text.encode("utf-8"))])
    assert len(facts) == 1
    fact = facts[0]
    assert fact.field == field
    assert fact.value == expect_value
    assert fact.unit == expect_unit


def test_conflict_is_not_silently_resolved():
    csv_text = (
        "字段,值,单位,来源位置\n"
        "材质,竹,,row:2\n"
        "材质,木,,row:5\n"
    )
    facts = extract_facts([SourceFile(filename="p2.csv", content=csv_text.encode("utf-8"))])
    assert len(facts) == 1
    fact = facts[0]
    assert fact.verification == "conflict"
    assert "row:2" in fact.source_location and "row:5" in fact.source_location
    assert "竹" in fact.source_location and "木" in fact.source_location
    assert has_conflict(facts)


def test_english_header_and_inferred_product_id():
    csv_text = "field,value,unit\nmaterial,bamboo,\nwidth,9.4,in\n"
    facts = extract_facts([SourceFile(filename="prod-77.csv", content=csv_text.encode("utf-8"))])
    assert {f.product_id for f in facts} == {"prod-77"}
    by_field = {f.field: f for f in facts}
    assert by_field["width_cm"].value == 23.88


def test_gbk_encoded_sheet():
    csv_text = "字段,值\n材质,竹\n"
    facts = extract_facts([SourceFile(filename="p3.csv", content=csv_text.encode("gbk"))])
    assert facts[0].value == "竹"


def test_bad_table_and_unsupported_file():
    with pytest.raises(ai.AIError) as exc:
        extract_facts([SourceFile(filename="x.csv", content="a,b\n1,2\n".encode())])
    assert exc.value.code == "BAD_TABLE"

    with pytest.raises(ai.AIError) as exc:
        extract_facts([SourceFile(filename="x.pdf", content=b"%PDF-1.4")])
    assert exc.value.code == "UNSUPPORTED_FILE"


def test_empty_input_and_empty_sheet():
    with pytest.raises(ai.AIError) as exc:
        extract_facts([])
    assert exc.value.code == "NEEDS_INPUT_MISSING_FACT"

    with pytest.raises(ai.AIError) as exc:
        extract_facts([SourceFile(filename="p.csv", content="字段,值\n".encode())])
    assert exc.value.code == "NEEDS_INPUT_MISSING_FACT"


def test_real_loaders_filter_by_market_and_reject_de():
    us = ai.load_rules("amazon", "US", "home_storage")
    jp = ai.load_rules("amazon", "JP", "home_storage")
    assert us and jp
    assert {r.marketplace for r in us} == {"US"}
    assert {r.marketplace for r in jp} == {"JP"}
    with pytest.raises(ai.AIError) as exc:
        ai.load_rules("amazon", "DE", "home_storage")
    assert exc.value.code == "UNSUPPORTED_TARGET"


def test_real_insights_loader_by_tag():
    all_cards = ai.load_insights([])
    assert len(all_cards) == 6
    jp = ai.load_insights(["日本"])
    assert len(jp) == 1 and jp[0].insight_id == "ins-03"
    # 3 张公开可读来源 + 3 张明确标注的模拟样本
    assert [c.data_label for c in all_cards] == ["real"] * 3 + ["simulated"] * 3
    assert all(c.data_label != "simulated" or "模拟样本" in c.excerpts[0].author for c in all_cards)


def test_xlsx_supplier_table_reads_numbers_and_empty_cells():
    from io import BytesIO
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "供应商规格"
    sheet.append(["字段", "值", "单位"])
    sheet.append(["材质", "木"])
    sheet.append(["宽度", 100, "mm"])
    sheet.append(["重量", 100, "g"])
    sheet.append(["包装内容"])
    sheet.append(["是否需电池", "不"])
    buffer = BytesIO()
    workbook.save(buffer)

    facts = {fact.field: fact for fact in extract_facts([
        SourceFile(filename="supplier.xlsx", content=buffer.getvalue()),
    ])}
    assert facts["material"].value == "木"
    assert facts["width_cm"].value == 10 and facts["width_cm"].unit == "cm"
    assert facts["width_cm"].source_location == "供应商规格!row:3,column:width_cm"
    assert facts["weight_g"].value == 100
    assert facts["package_contents"].verification == "missing"
    assert facts["battery_required"].value is False
