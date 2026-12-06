"""模型调用层：整个 ai/ 里唯一允许联网的地方。

规则：
1. 不读数据库，不写全局状态；每次调用把 token/延迟带回来，供选型记录用。
2. 没配 key 时**不报错**，由 content.OfflineWriter 用确定性模板顶上，A/B 本地能跑通全链路。
3. 任何 HTTP / 解析失败都转成 AIError，带 retryable，B 的状态机据此决定重试还是转人工。
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from .errors import AIError
from .models import Brief, Fact, Rule

DEFAULT_BASE = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
TIMEOUT_S = 60


class HttpProvider:
    """OpenAI 兼容的 /chat/completions。改成别的供应商只换 base_url 和 model。"""

    def __init__(self, model: str, api_key: str, base_url: str, timeout: int = TIMEOUT_S):
        self.model = model
        self._key = api_key
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    def complete(self, system: str, user: str) -> tuple[str, dict]:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": 0.2,
        }
        request = urllib.request.Request(
            f"{self._base}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self._key}"},
            method="POST",
        )
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "ignore")[:300]
            raise AIError("MODEL_HTTP_ERROR", f"模型返回 {exc.code}：{detail}",
                          retryable=exc.code in (429, 500, 502, 503, 504)) from None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise AIError("MODEL_UNREACHABLE", f"模型调用失败：{exc}", retryable=True) from None

        latency_ms = int((time.monotonic() - started) * 1000)
        try:
            text = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AIError("MODEL_BAD_RESPONSE", f"响应里没有 choices[0].message.content", retryable=True)
        usage = body.get("usage") or {}
        meta = {
            "latency_ms": latency_ms,
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "model": body.get("model", self.model),
        }
        return text, meta


def provider_from_env() -> HttpProvider | None:
    """LLM_API_KEY 没配就返回 None，让调用方走离线模板。"""
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        return None
    return HttpProvider(
        model=os.environ.get("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
        api_key=api_key,
        base_url=os.environ.get("LLM_API_BASE", DEFAULT_BASE).strip() or DEFAULT_BASE,
    )


def render_user_payload(brief: Brief, facts: list[Fact], rules: list[Rule]) -> str:
    """把简报、事实、规则压成一段 JSON 喂给模型；字段名与 contracts 对齐。"""
    fact_rows = [
        {"fact_id": f.fact_id, "field": f.field, "value": f.value, "unit": f.unit,
         "verification": f.verification}
        for f in facts
    ]
    rule_rows = [
        {"rule_id": r.rule_id, "check_type": r.check_type, "severity": r.severity,
         "params": r.params}
        for r in rules
    ]
    max_title = next((int(r.params["max_chars"]) for r in rules
                      if r.check_type == "max_length" and r.params
                      and str(r.params.get("field", "title")) == "title"), 200)
    return json.dumps({
        "brief": brief.model_dump(),
        "facts": fact_rows,
        "rules": rule_rows,
        "constraints": {"max_title_chars": max_title, "locale": brief.locale},
    }, ensure_ascii=False, indent=2)


__all__ = ["HttpProvider", "provider_from_env", "render_user_payload", "DEFAULT_BASE", "DEFAULT_MODEL"]
