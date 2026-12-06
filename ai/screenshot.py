"""Read the visible cells of a supplier table screenshot using macOS Vision."""
import csv
import io
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from .facts import FIELD_ALIASES, HEADER_ALIASES, _norm

TEXT_RECOGNIZER = Path(__file__).with_name("recognize_text.swift")


@dataclass(frozen=True)
class Text:
    text: str
    x: float
    y: float
    height: float


def recognize_text(image, swift):
    data = io.BytesIO()
    image.save(data, format="PNG")
    result = subprocess.run(
        [swift, str(TEXT_RECOGNIZER)], input=data.getvalue(), capture_output=True, timeout=12, check=True
    )
    return [Text(**item) for item in json.loads(result.stdout)]


def _header(lines):
    for field in lines:
        if HEADER_ALIASES.get(_norm(field.text)) != "field":
            continue
        value = next((line for line in sorted(lines, key=lambda item: item.x)
                      if HEADER_ALIASES.get(_norm(line.text)) == "value"
                      and field.x < line.x and abs(field.y - line.y) < field.height * 0.6), None)
        if value:
            return field, value
    return None


def _table_area(image, header, lines):
    field, value = header
    spacing = value.x - field.x
    left = max(0, field.x - spacing * 0.12)
    top = max(0, field.y - field.height * 0.7)
    right = min(1, value.x + spacing * 2)
    last_label = max(
        (line.y for line in lines if abs(line.x - field.x) <= spacing * 0.25
         and _norm(line.text) in FIELD_ALIASES and field.y < line.y < field.y + 30 * field.height),
        default=field.y + 7 * field.height,
    )
    bottom = min(1, last_label + field.height * 3)
    return image.crop((round(left * image.width), round(top * image.height),
                       round(right * image.width), round(bottom * image.height)))


def _table_csv(lines):
    header = _header(lines)
    if not header:
        return None
    field_header, value_header = header
    spacing = value_header.x - field_header.x
    rows = []
    for label in sorted(lines, key=lambda line: line.y):
        if label.y <= field_header.y + field_header.height or abs(label.x - field_header.x) > spacing * 0.25:
            continue
        text = _norm(label.text).strip(":：")
        field = FIELD_ALIASES.get(text)
        embedded = ""
        if field is None:
            # Vision may read adjacent Chinese cells as one observation.
            joined = re.fullmatch(r"(?:是否需(?:要)?电[池洲y])\s*(否|不|无|不需要|是|需要)", text)
            if not joined:
                continue
            field = "battery_required"
            embedded = joined[1]
        if field == "product_id":
            continue
        cells = sorted(
            (line for line in lines if value_header.x - spacing * 0.12 <= line.x
             and abs(line.y - label.y) <= field_header.height * 0.44),
            key=lambda line: line.x,
        )
        rows.append((field, embedded or " ".join(cell.text.strip() for cell in cells)))

    if len(rows) < 2 or not any(value for _, value in rows):
        return None
    data = io.StringIO()
    writer = csv.writer(data)
    writer.writerow(["field", "value", "source_location"])
    for row, (field, value) in enumerate(rows, start=1):
        writer.writerow([field, value, f"表格截图·第 {row} 条规格"])
    return data.getvalue().encode("utf-8")


def screenshot_csv(content: bytes) -> bytes | None:
    if sys.platform != "darwin" or not (swift := shutil.which("swift")):
        return None
    with Image.open(io.BytesIO(content)) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    image.thumbnail((3500, 3500), Image.Resampling.LANCZOS)
    lines = recognize_text(image, swift)
    header = _header(lines)
    if not header:
        return None
    area = _table_area(image, header, lines)
    scale = max(1, min(3, 1900 / max(area.size)))
    if scale > 1:
        area = area.resize((round(area.width * scale), round(area.height * scale)), Image.Resampling.LANCZOS)
    return _table_csv(recognize_text(area, swift)) or _table_csv(lines)
