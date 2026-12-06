"""统一错误类型。B 依据 retryable 决定是否重试（01 第 7、8 节）。"""

from __future__ import annotations


class AIError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.retryable = retryable

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "retryable": self.retryable}


# 01 第 8 节的错误码，避免各处手写字符串
NEEDS_INPUT_MISSING_FACT = "NEEDS_INPUT_MISSING_FACT"
NEEDS_INPUT_FACT_CONFLICT = "NEEDS_INPUT_FACT_CONFLICT"
UNSUPPORTED_TARGET = "UNSUPPORTED_TARGET"
MODEL_TIMEOUT = "MODEL_TIMEOUT"
PROVIDER_POLICY_REJECTED = "PROVIDER_POLICY_REJECTED"
FIDELITY_BLOCKED = "FIDELITY_BLOCKED"
STALE_VERSION = "STALE_VERSION"
BLOCKING_ISSUES_UNRESOLVED = "BLOCKING_ISSUES_UNRESOLVED"
# 新增（需 B 确认）：事实表本身有问题（混商品、字段结构不对），重试无意义
BAD_FACTS = "BAD_FACTS"
# 新增（需 B 确认）：模型返回的不是合法 JSON 或不符合 ContentDraft，可重试一次
MODEL_OUTPUT_INVALID = "MODEL_OUTPUT_INVALID"
