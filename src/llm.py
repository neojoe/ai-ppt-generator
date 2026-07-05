"""Thin GLM wrapper: structured output, retries, and token accounting.

GLM (Zhipu / BigModel) exposes an OpenAI-compatible chat-completions endpoint.
We deliberately do not pull in an agent framework — the pipeline is a small,
explicit set of typed calls, so a direct HTTP wrapper keeps things fast,
debuggable, and cheap.

Structured output: GLM's `response_format={"type":"json_object"}` guarantees
*valid* JSON but not a *specific shape*, so we inject the target Pydantic JSON
schema into the prompt and validate the result ourselves.
"""

import asyncio
import json
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Type, TypeVar

import requests
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

DEFAULT_BASE_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"


def _is_rate_error(msg: str) -> bool:
    lm = msg.lower()
    # HTTP 429, GLM congestion codes (1302/1305), or "访问量过大".
    return "429" in msg or "1302" in msg or "1305" in msg or "rate" in lm or "访问量" in msg


def _retry_delay(err: Exception, attempt: int) -> float:
    """Backoff. Free-tier GLM is often congested, so give rate errors more room."""
    if _is_rate_error(str(err)):
        return min(45.0, 6.0 * attempt)
    return 1.5 * attempt


def _strip_json(text: str) -> str:
    """Remove markdown fences / stray prose around a JSON object."""
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n?", "", t)
        t = re.sub(r"\n?```$", "", t).strip()
    # If there is leading/trailing prose, grab the outermost {...}.
    if not t.startswith("{"):
        i, j = t.find("{"), t.rfind("}")
        if i != -1 and j != -1 and j > i:
            t = t[i : j + 1]
    return t


@dataclass
class Usage:
    """Accumulates token usage across the whole run for cost reporting."""

    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, in_tok: int, out_tok: int) -> None:
        with self._lock:
            self.input_tokens += in_tok
            self.output_tokens += out_tok
            self.calls += 1

    def cost_usd(self, price_in_per_m: float, price_out_per_m: float) -> float:
        return (
            self.input_tokens / 1_000_000 * price_in_per_m
            + self.output_tokens / 1_000_000 * price_out_per_m
        )


class LLM:
    def __init__(
        self,
        api_key: str,
        usage: Usage | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 120,
    ):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self.usage = usage or Usage()

    # -- internal ---------------------------------------------------------
    def _build_messages(self, prompt: str, schema: Type[BaseModel]) -> list[dict]:
        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        system = (
            "你是一名严谨的助手，只输出一个合法的 JSON 对象，"
            "不要输出任何解释、注释或 markdown 代码块。"
        )
        user = (
            f"{prompt}\n\n"
            "# 输出要求（务必严格遵守）\n"
            "只返回一个 JSON 对象，且必须完全匹配下面的 JSON Schema："
            "顶层字段必须与 schema 的 properties 一致，不要额外包裹在其它键里，"
            "不要输出 schema 本身，也不要输出多余文字。\n"
            f"JSON Schema:\n{schema_json}"
        )
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]

    def _parse(self, schema: Type[T], content: str) -> T:
        data = json.loads(_strip_json(content))
        try:
            return schema.model_validate(data)  # type: ignore[return-value]
        except ValidationError:
            # GLM sometimes wraps the payload in a single key (e.g. {"result": …}).
            if isinstance(data, dict) and len(data) == 1:
                inner = next(iter(data.values()))
                return schema.model_validate(inner)  # type: ignore[return-value]
            raise

    def _request(
        self, model: str, prompt: str, schema: Type[T], thinking_budget: int
    ) -> T:
        payload = {
            "model": model,
            "messages": self._build_messages(prompt, schema),
            "stream": False,
            "temperature": 0.7,
            "response_format": {"type": "json_object"},
            # GLM reasoning is verbose and slow; disable unless a budget is set.
            "thinking": {"type": "enabled" if thinking_budget else "disabled"},
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        resp = requests.post(
            self.base_url, json=payload, headers=headers, timeout=self.timeout
        )
        if resp.status_code != 200:
            raise RuntimeError(f"GLM HTTP {resp.status_code}: {resp.text[:300]}")
        data = resp.json()
        if "choices" not in data:
            raise RuntimeError(f"GLM error: {json.dumps(data)[:300]}")
        usage = data.get("usage") or {}
        self.usage.add(
            int(usage.get("prompt_tokens", 0) or 0),
            int(usage.get("completion_tokens", 0) or 0),
        )
        content = data["choices"][0]["message"].get("content") or ""
        return self._parse(schema, content)

    # -- sync -------------------------------------------------------------
    def generate(
        self,
        model: str,
        prompt: str,
        schema: Type[T],
        thinking_budget: int = 0,
        retries: int = 6,
    ) -> T:
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                return self._request(model, prompt, schema, thinking_budget)
            except Exception as e:  # noqa: BLE001 - broad on purpose, we retry
                last_err = e
                if attempt < retries:
                    time.sleep(_retry_delay(e, attempt))
        raise RuntimeError(f"LLM call failed after {retries} attempts: {last_err}")

    # -- async ------------------------------------------------------------
    async def agenerate(
        self,
        model: str,
        prompt: str,
        schema: Type[T],
        thinking_budget: int = 0,
        retries: int = 6,
    ) -> T:
        # requests is sync; run it in a worker thread so callers can fan out
        # section calls concurrently via asyncio.gather.
        return await asyncio.to_thread(
            self.generate, model, prompt, schema, thinking_budget, retries
        )
