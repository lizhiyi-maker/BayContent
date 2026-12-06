"""Translate HTTP/storage inputs to member C's AI contract."""
import csv
import logging
import subprocess
import importlib
import importlib.util
import io
import math
import multiprocessing
import os
import re

from .db import new_id

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TABLE_SUFFIXES = {"text/csv": ".csv", XLSX_MEDIA_TYPE: ".xlsx"}
log = logging.getLogger(__name__)


def local_fixture():
    return os.getenv("USE_FAKE_AI", "false").lower() == "true" and importlib.util.find_spec("ai") is None


class ProviderError(Exception):
    def __init__(self, code, retryable):
        super().__init__(code)
        self.code = code
        self.retryable = retryable


def _invoke_child(sender, module, name, args):
    with sender:
        try:
            result = getattr(importlib.import_module(module), name)(*args)
            sender.send((True, result))
        except Exception as error:
            sender.send((False, (getattr(error, "code", "PROVIDER_FAILED"), bool(getattr(error, "retryable", False)))))


def invoke(name, *args):
    module = "ai.fake" if os.getenv("USE_FAKE_AI", "false").lower() == "true" else "ai"
    timeout = float(os.getenv("AI_CALL_TIMEOUT_SECONDS", "90"))
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("AI_CALL_TIMEOUT_SECONDS must be a positive finite number")
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_invoke_child, args=(sender, module, name, args))
    with receiver, sender:
        process.start()
        sender.close()
        try:
            if not receiver.poll(timeout):
                raise ProviderError("MODEL_TIMEOUT", True)
            try:
                success, payload = receiver.recv()
            except EOFError:
                raise ProviderError("PROVIDER_FAILED", True) from None
            if not success:
                raise ProviderError(*payload)
            return payload
        finally:
            process.join(timeout=0.1)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()


def models():
    return importlib.import_module("ai.models")


def recognize_screenshot_tables(sources):
    if local_fixture() or os.getenv("USE_FAKE_AI", "false").lower() == "true":
        return []

    from ai.screenshot import screenshot_csv

    tables = []
    for source in sources:
        if not source["media_type"].startswith("image/"):
            continue
        try:
            content = screenshot_csv(source["body"])
        except (OSError, ValueError, subprocess.SubprocessError):
            log.warning("Screenshot OCR failed for %s", source["source_id"])
            continue
        if content:
            tables.append({**source, "media_type": "text/csv", "body": content})
    return tables


def extract_facts(sources, product_id, version):
    if not local_fixture():
        source_model = models().SourceFile
        inputs = [
            source_model(
                filename=source["source_id"] + TABLE_SUFFIXES[source["media_type"]],
                content=source["body"], media_type=source["media_type"],
            )
            for source in sources if source["media_type"] in TABLE_SUFFIXES
        ]
        from ai.brief import REQUIRED_FIELDS
        from ai.facts import validate_fact_value

        extracted = invoke("extract_facts", inputs) if inputs else []
        facts = [{**fact.model_dump(mode="json"), "product_id": product_id, "product_version": version}
                 for fact in extracted]
        present = {fact["field"] for fact in facts}
        for fact in facts:
            try:
                fact["value"], fact["unit"] = validate_fact_value(
                    fact["field"], fact["value"], fact["unit"], required=False
                )
            except ValueError:
                fact["verification"] = "conflict"
        for field in REQUIRED_FIELDS:
            if field not in present:
                _, unit = validate_fact_value(field, None, None, required=False)
                facts.append(dict(
                    fact_id=new_id("fact"), product_id=product_id, field=field, value=None, unit=unit,
                    source_id="", source_location="", verification="missing", product_version=version,
                ))
        return facts

    facts = {}
    for source in sources:
        if source["media_type"] != "text/csv":
            continue
        reader = csv.DictReader(io.StringIO(source["body"].decode("utf-8-sig")), strict=True)
        headers = reader.fieldnames or []
        if not headers or len(headers) != len(set(headers)) or any(not header.strip() for header in headers):
            raise ValueError("CSV needs unique, nonempty headers")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("CSV row does not match its header")
            for field, value in row.items():
                if not field or field == "name" or not value or not value.strip():
                    continue
                value = value.strip()
                if re.fullmatch(r"-?\d+(?:\.\d+)?", value):
                    value = float(value) if "." in value else int(value)
                    if isinstance(value, float) and not math.isfinite(value):
                        raise ValueError("CSV contains a non-finite number")
                if field in facts:
                    if facts[field]["value"] != value:
                        facts[field]["verification"] = "conflict"
                    continue
                unit = field.rsplit("_", 1)[-1]
                facts[field] = dict(
                    fact_id=new_id("fact"), product_id=product_id, product_version=version,
                    field=field, value=value, unit=unit if unit in {"cm", "g", "kg", "mm"} else None,
                    source_id=source["source_id"], source_location=f"row:{reader.line_num},column:{field}",
                    verification="extracted",
                )
    return list(facts.values())


def build_brief(facts, product, target, rules, insights):
    if not local_fixture():
        m = models()
        return invoke("build_brief", [m.Fact.model_validate(f) for f in facts],
                      target["platform"], target["market"], [m.Insight.model_validate(i) for i in insights],
                      [m.Rule.model_validate(r) for r in rules]).model_dump(mode="json")
    japanese = target["market"] == "JP"
    return dict(
        brief_id=new_id("brief"), product_id=product["product_id"], product_version=product["product_version"],
        **target, locale="ja-JP" if japanese else "en-US",
        audience_hypothesis="桌面收纳", scenarios=[], terminology=[], units="metric" if japanese else "imperial",
        tone="简洁实用", forbidden_claims=[], uncertainties=["本地模拟文案，等待成员 C 的模型和规则数据"],
        image_scene_prompt="",
    )


def generate_content(brief, facts, rules):
    if not local_fixture():
        m = models()
        return invoke("generate_content", m.Brief.model_validate(brief), [m.Fact.model_validate(f) for f in facts],
                      [m.Rule.model_validate(r) for r in rules]).model_dump(mode="json")
    japanese = brief["market"] == "JP"
    spans, evidence = [], []
    for fact in facts:
        field, value = fact["field"], fact["value"]
        if field == "material" and str(value).lower() in {"bamboo", "竹", "竹制", "竹製"}:
            span = "竹製" if japanese else "Bamboo"
        elif field == "tiers" and isinstance(value, int):
            span = f"{value}段" if japanese else f"{value}-Tier"
        elif field == "width_cm" and isinstance(value, (int, float)):
            span = f"幅{value:g}cm" if japanese else f"{value / 2.54:.1f} in ({value:g} cm) Wide"
        else:
            continue
        spans.append(span)
        evidence.append(dict(field="title", span=span, fact_ids=[fact["fact_id"]],
                             derivation="unit_convert" if field == "width_cm" and not japanese else "direct"))
    label = "卓上収納ラック" if japanese else "Desk Organizer"
    title = " ".join([label, *spans])
    return dict(
        **{key: brief[key] for key in ("product_id", "product_version", "brief_id", "platform", "market", "locale")},
        fields=dict(title=title, bullets=[], description=label, keywords=[label],
                    script="Show the desk before and after organizing it." if brief["platform"] == "tiktok_shop" else None),
        claim_evidence=evidence, strategy_notes=[], warnings=["本地模拟结果"], model="local-fixture",
        prompt_version="local-fixture-v1", status="draft", version=1, artifact_id=new_id("art"),
    )


def check_content(draft, facts, rules, brief, semantic=False):
    if not local_fixture():
        m = models()
        args = (m.ContentDraft.model_validate(draft), [m.Fact.model_validate(f) for f in facts],
                [m.Rule.model_validate(r) for r in rules])
        if semantic:
            args += (m.Brief.model_validate(brief),)
        return [item.model_dump(mode="json") for item in invoke("semantic_review" if semantic else "hard_check", *args)]
    if not semantic:
        return []
    checks = []
    for field, value in draft["fields"].items():
        entries = [(f"{field}[{i}]", line) for i, line in enumerate(value)] if isinstance(value, list) else [(field, value)]
        for location, line in entries:
            if line and re.search(r"抗菌|除菌|antibacterial", line, re.IGNORECASE):
                checks.append(dict(
                    check_id=new_id("chk"), target_type="artifact", target_id=draft["artifact_id"],
                    layer="semantic", rule_id="local-demo-claim-check", severity="block", field=location, quote=line,
                    problem="演示检查发现未核实的抗菌声明", missing_evidence="该型号的抗菌检测报告",
                    suggestion="移除该声明，或在有检测资料时转交人工核查。",
                ))
    return checks


def revise(draft, checks, facts):
    m = models()
    result = invoke("revise", m.ContentDraft.model_validate(draft), [m.CheckResult.model_validate(c) for c in checks],
                    [m.Fact.model_validate(f) for f in facts])
    return result.model_dump(mode="json")
