"""事实抽取：把供应商的 CSV 或 XLSX 变成 Fact[]（01 第 7 节 extract_facts）。

设计取舍：
- `extract_facts(files)` 签名里没有 product_id，按文件名 stem 推断（sku-demo-01.csv -> sku-demo-01），
  也支持表里写一行「商品ID,sku-demo-01」覆盖。
- 抽取结果一律 verification="extracted"，人工确认后再由 PATCH 改成 seller_confirmed。
- 同一字段出现两个不同值 -> 一条 verification="conflict" 的 Fact，两处来源都写进 source_location，
  不替用户选一个。
- 单位换算在这里做完，模型后面只能引用，不能重算。
"""

from __future__ import annotations

import csv
from math import isfinite
import hashlib
import io
import re
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .errors import (
    NEEDS_INPUT_FACT_CONFLICT,
    NEEDS_INPUT_MISSING_FACT,
    AIError,
)
from .models import Fact, SourceFile

# 表头别名：中文模板和英文模板都能吃
HEADER_ALIASES = {
    "字段": "field", "字段名": "field", "属性": "field", "field": "field", "key": "field",
    "值": "value", "数值": "value", "内容": "value", "value": "value",
    "单位": "unit", "unit": "unit",
    "来源位置": "source_location", "位置": "source_location", "单元格": "source_location",
    "source_location": "source_location", "location": "source_location",
}

# 中文表头 -> 规范字段名。规范字段名沿用 01 示例里的命名（宽度用 width_cm）
FIELD_ALIASES = {
    "材质": "material", "材料": "material", "material": "material",
    "颜色": "color", "colour": "color", "color": "color",
    "宽度": "width_cm", "宽": "width_cm", "width": "width_cm", "width_cm": "width_cm",
    "深度": "depth_cm", "进深": "depth_cm", "depth": "depth_cm", "depth_cm": "depth_cm",
    "高度": "height_cm", "高": "height_cm", "height": "height_cm", "height_cm": "height_cm",
    "长度": "length_cm", "长": "length_cm", "length": "length_cm", "length_cm": "length_cm",
    "层数": "layers", "层": "layers", "layers": "layers", "tiers": "layers",
    "重量": "weight_g", "净重": "weight_g", "weight": "weight_g", "weight_g": "weight_g",
    "包装内容": "package_contents", "包装清单": "package_contents", "套装内容": "package_contents",
    "package_contents": "package_contents", "package": "package_contents",
    "是否需电池": "battery_required", "电池": "battery_required", "battery": "battery_required",
    "承重": "load_capacity_kg", "载重": "load_capacity_kg", "load_capacity": "load_capacity_kg",
    "产地": "origin", "origin": "origin",
    "型号": "model", "model": "model",
    "品牌": "brand", "brand": "brand",
    "商品id": "product_id", "product_id": "product_id", "sku": "product_id",
}

# 规范字段 -> (量纲, 目标单位)
FIELD_TARGET_UNIT = {
    "width_cm": ("length", "cm"),
    "depth_cm": ("length", "cm"),
    "height_cm": ("length", "cm"),
    "length_cm": ("length", "cm"),
    "weight_g": ("mass", "g"),
    "load_capacity_kg": ("mass", "kg"),
}

UNIT_TABLE = {
    "length": {"cm": 1.0, "厘米": 1.0, "mm": 0.1, "毫米": 0.1, "m": 100.0, "米": 100.0,
               "in": 2.54, "英寸": 2.54, "寸": 2.54, "ft": 30.48, "英尺": 30.48},
    "mass": {"g": 1.0, "克": 1.0, "kg": 1000.0, "千克": 1000.0, "公斤": 1000.0,
             "lb": 453.592, "磅": 453.592, "oz": 28.3495, "盎司": 28.3495},
}

MISSING_TOKENS = {"", "待确认", "未知", "无", "无数据", "n/a", "na", "tbd", "unknown", "null", "-"}
TRUE_TOKENS = {"是", "有", "需要", "true", "yes", "y", "1"}
FALSE_TOKENS = {"否", "不", "无", "不需要", "false", "no", "n", "0"}
UNITLESS_FIELDS = {"layers", "material", "color", "package_contents", "battery_required",
                   "origin", "model", "brand"}

# 演示商品的 fact_id 固定，保证 00 文档、示例数据、演示脚本里引用的 fact-17 始终指同一个宽度。
# 其他字段或别的商品用哈希生成，避免与固定号段撞车。
DEMO_FACT_IDS = {
    "material": "fact-05", "color": "fact-06", "width_cm": "fact-17", "depth_cm": "fact-18",
    "height_cm": "fact-19", "layers": "fact-20", "weight_g": "fact-21",
    "package_contents": "fact-23", "battery_required": "fact-24", "load_capacity_kg": "fact-26",
}

_NUM_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def _norm(text: str) -> str:
    return (text or "").strip().lower().replace("　", " ")


def _decode(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gbk", "big5"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise AIError("BAD_TABLE", "无法识别文件编码，请另存为 UTF-8 CSV")


def _fact_id(product_id: str, field: str) -> str:
    if field in DEMO_FACT_IDS:
        return DEMO_FACT_IDS[field]
    digest = hashlib.sha1(f"{product_id}:{field}".encode()).hexdigest()[:6]
    return f"fact-u{digest}"


def _split_value_unit(value: str, unit: str | None) -> tuple[str, str | None]:
    """「24cm」这种把单位写在值里的写法，拆出来。"""
    if unit:
        return value.strip(), unit.strip().lower()
    match = re.match(r"^([+-]?\d+(?:\.\d+)?)\s*([^\d\s]+)$", value.strip())
    if match:
        return match.group(1), match.group(2).strip().lower()
    return value.strip(), None


def _to_number(value: str, field: str, unit: str | None) -> tuple[int | float | str, str | None]:
    """只在字段有规范单位时做换算；换不了就原样保留字符串，交给 hard_check 报问题。"""
    raw = value.replace(",", "").replace("，", "").strip()
    if not _NUM_RE.match(raw):
        return value.strip(), (unit if field not in UNITLESS_FIELDS else None)
    number = float(raw)
    if not isfinite(number):
        raise AIError("BAD_TABLE", "CSV 数字超出支持范围", retryable=False)
    target = FIELD_TARGET_UNIT.get(field)
    if not target:
        return (int(number) if number.is_integer() else number), None
    dimension, target_unit = target
    if unit and unit in UNIT_TABLE[dimension]:
        number = number * UNIT_TABLE[dimension][unit]
    elif unit and unit not in UNIT_TABLE[dimension] and unit not in ("层", ""):
        # 单位不认识，保留原文，避免悄悄算错
        return value.strip(), unit
    number = round(number, 2)
    return (int(number) if number == int(number) else number), target_unit


def validate_fact_value(field: str, value, unit: str | None, *, required: bool):
    target = FIELD_TARGET_UNIT.get(field)
    if value is None:
        if required:
            raise ValueError(f"{field} 需要填写")
        return None, target[1] if target else unit
    if field == "material" and (not isinstance(value, str) or not value.strip()):
        raise ValueError("请填写材质")
    if target or field == "layers":
        if isinstance(value, str):
            raw, supplied_unit = _split_value_unit(value, None)
            value, unit = _to_number(raw, field, supplied_unit or unit)
        minimum = 0 if field == "load_capacity_kg" else 0.01
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < minimum:
            raise ValueError(f"{field} 需要填写有效的规格数字")
        if field == "layers" and int(value) != value:
            raise ValueError("层数需要填写正整数")
        if target and unit and unit != target[1]:
            raise ValueError(f"{field} 请使用 {target[1]}")
        return value, target[1] if target else None
    return value, unit


def _to_bool(value: str) -> bool | str:
    token = _norm(value)
    if token in TRUE_TOKENS:
        return True
    if token in FALSE_TOKENS:
        return False
    return value.strip()


def _xlsx_rows(content: bytes) -> tuple[str, io.StringIO]:
    stream = io.BytesIO(content)
    try:
        with ZipFile(stream) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(item.file_size for item in entries) > 40 * 1024 * 1024:
                raise AIError("BAD_TABLE", "工作簿过大，请拆成较小的规格表")
        stream.seek(0)
        workbook = load_workbook(stream, read_only=True, data_only=True, keep_links=False)
        try:
            sheet = next((item for item in workbook.worksheets if item.sheet_state == "visible"), None)
            if sheet is None:
                raise AIError("BAD_TABLE", "工作簿没有可读取的工作表")
            sheet_title = sheet.title
            sheet.reset_dimensions()
            grid = []
            column_count = 0
            for index, row in enumerate(sheet.values, start=1):
                if index > 5001 or len(row) > 128:
                    raise AIError("BAD_TABLE", "工作表最多支持 5000 条数据和 128 列")
                cells = tuple(cell if cell is not None else "" for cell in row)
                grid.append(cells)
                column_count = max(column_count, len(cells))
        finally:
            workbook.close()
    except (BadZipFile, DefusedXmlException, InvalidFileException, KeyError, OSError, ParseError, RuntimeError, ValueError) as error:
        raise AIError("BAD_TABLE", "无法读取 Excel 工作簿，请重新保存为 .xlsx 或 CSV") from error

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerows(row + ("",) * (column_count - len(row)) for row in grid)
    output.seek(0)
    return f"{sheet_title}!", output


def _parse_file(file: SourceFile) -> tuple[str | None, list[dict]]:
    suffix = file.suffix
    sheet_prefix = ""
    if suffix == ".xlsx":
        sheet_prefix, rows_stream = _xlsx_rows(file.content)
    elif suffix in (".csv", ".txt"):
        rows_stream = io.StringIO(_decode(file.content))
    else:
        raise AIError("UNSUPPORTED_FILE", f"不支持 {suffix or '无扩展名'}，请上传 XLSX 或 CSV 规格表")

    reader = csv.DictReader(rows_stream, strict=True)
    if not reader.fieldnames:
        raise AIError("BAD_TABLE", "规格表没有表头，至少需要「字段,值」两列", retryable=False)

    header = {name: HEADER_ALIASES.get(_norm(name), _norm(name)) for name in reader.fieldnames}
    if any(not key.strip() for key in header) or len(set(header.values())) != len(reader.fieldnames):
        raise AIError("BAD_TABLE", "CSV 表头必须非空且不能重复", retryable=False)
    if not {"field", "value"} <= set(header.values()):
        if {"field", "value"} & set(header.values()):
            raise AIError("BAD_TABLE", "请同时提供字段和值两列", retryable=False)
        if not any(_norm(key) in FIELD_ALIASES and FIELD_ALIASES[_norm(key)] != "product_id" for key in header):
            raise AIError("BAD_TABLE", "请提供字段和值两列，或使用已知规格作为列名", retryable=False)
        rows = []
        for row_number, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise AIError("BAD_TABLE", "CSV 行的列数与表头不一致", retryable=False)
            for key, value in row.items():
                column = _norm(key)
                if column in {"name", "商品名称"}:
                    continue
                field = FIELD_ALIASES.get(column, column.replace(" ", "_"))
                if field == "product_id":
                    continue
                rows.append(dict(field=field, raw_field=key, value=value.strip(), unit=None,
                                 location=f"{sheet_prefix}row:{row_number if sheet_prefix else reader.line_num},column:{key}"))
        return None, rows

    product_id: str | None = None
    rows: list[dict] = []
    for row_number, row in enumerate(reader, start=2):
        if None in row or any(value is None for value in row.values()):
            raise AIError("BAD_TABLE", "CSV 行的列数与表头不一致", retryable=False)
        record = {header[k]: (v or "") for k, v in row.items() if k in header}
        raw_field = record.get("field", "").strip()
        if not raw_field:
            continue
        field = FIELD_ALIASES.get(_norm(raw_field), _norm(raw_field).replace(" ", "_"))
        if field == "product_id":
            product_id = record.get("value", "").strip() or product_id
            continue
        rows.append({
            "field": field,
            "raw_field": raw_field,
            "value": record.get("value", "").strip(),
            "unit": (record.get("unit") or "").strip().lower() or None,
            "location": (record.get("source_location") or "").strip() or f"{sheet_prefix}row:{row_number},column:{field}",
        })
    return product_id, rows


def extract_facts(files: list[SourceFile]) -> list[Fact]:
    if not files:
        raise AIError(NEEDS_INPUT_MISSING_FACT, "没有收到任何资料文件", retryable=False)

    product_id: str | None = None
    buckets: dict[str, list[dict]] = {}

    for file in files:
        pid, rows = _parse_file(file)
        product_id = product_id or pid
        for row in rows:
            row["source_id"] = file.filename.rsplit(".", 1)[0]
            buckets.setdefault(row["field"], []).append(row)

    if not product_id:
        first = files[0].filename.rsplit(".", 1)[0]
        product_id = first

    if not buckets:
        raise AIError(NEEDS_INPUT_MISSING_FACT, "规格表里没有可识别的事实行", retryable=False)

    facts: list[Fact] = []
    for field, rows in buckets.items():
        present = [r for r in rows if _norm(r["value"]) not in (
            MISSING_TOKENS - {"无"} if field == "battery_required" else MISSING_TOKENS)]
        if not present:
            facts.append(Fact(
                fact_id=_fact_id(product_id, field), product_id=product_id, field=field,
                value=None, unit=None, source_id=rows[0]["source_id"],
                source_location="; ".join(r["location"] for r in rows),
                verification="missing", product_version=1,
            ))
            continue

        values: list[tuple[object, str | None]] = []
        for row in present:
            value, unit = _split_value_unit(row["value"], row["unit"])
            if field == "battery_required":
                parsed = _to_bool(value)
                values.append((parsed, None))
            else:
                number, canonical_unit = _to_number(value, field, unit)
                values.append((number, None if field in UNITLESS_FIELDS else canonical_unit))

        distinct = {str(v[0]) for v in values}
        if len(distinct) > 1:
            facts.append(Fact(
                fact_id=_fact_id(product_id, field), product_id=product_id, field=field,
                value=values[0][0], unit=values[0][1], source_id=present[0]["source_id"],
                source_location=" | ".join(
                    f"{r['location']}（值 {v[0]}）" for r, v in zip(present, values)
                ),
                verification="conflict", product_version=1,
            ))
            continue

        facts.append(Fact(
            fact_id=_fact_id(product_id, field), product_id=product_id, field=field,
            value=values[0][0], unit=values[0][1], source_id=present[0]["source_id"],
            source_location=present[0]["location"],
            verification="extracted", product_version=1,
        ))

    order = list(DEMO_FACT_IDS)
    facts.sort(key=lambda f: (order.index(f.field) if f.field in order else len(order), f.field))
    return facts


def has_conflict(facts: list[Fact]) -> bool:
    """B 在 POST /products 之后调用：有冲突就转 needs_input。"""
    return any(f.verification == "conflict" for f in facts)


__all__ = ["extract_facts", "has_conflict", "NEEDS_INPUT_FACT_CONFLICT"]
