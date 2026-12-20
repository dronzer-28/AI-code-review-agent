"""Groq implementation of LLMProvider (OpenAI-compatible API)."""
from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any

from groq import Groq, RateLimitError

from .base import LLMProvider, LLMResponse, Message, ToolCall, ToolSpec

logger = logging.getLogger("code_review_agent")

MAX_RETRIES = 3


class GroqProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "llama-3.3-70b-versatile") -> None:
        self.model = model
        self.client = Groq(api_key=api_key)

    def chat(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse:
        oai_messages = [self._to_openai(m) for m in messages]
        oai_tools = [self._tool_spec(t) for t in tools] or None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=oai_messages,
                    tools=oai_tools,
                    temperature=0.1,
                    max_tokens=2048,
                )
                break
            except RateLimitError as exc:
                if attempt == MAX_RETRIES:
                    raise
                wait = 2 ** attempt
                logger.warning("[groq] rate limited, retrying in %ds (attempt %d/%d)", wait, attempt, MAX_RETRIES)
                time.sleep(wait)

        choice = resp.choices[0].message
        content = choice.content or ""
        tcs: list[ToolCall] = []
        for tc in choice.tool_calls or []:
            args = tc.function.arguments
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            tcs.append(
                ToolCall(
                    id=tc.id or str(uuid.uuid4()),
                    name=tc.function.name,
                    arguments=args if isinstance(args, dict) else {},
                )
            )

        usage = resp.usage
        return LLMResponse(
            content=content,
            tool_calls=tcs,
            tokens_in=usage.prompt_tokens if usage else 0,
            tokens_out=usage.completion_tokens if usage else 0,
        )

    @staticmethod
    def _to_openai(m: Message) -> dict[str, Any]:
        if m.role == "system":
            return {"role": "system", "content": m.content}
        if m.role == "assistant" and m.tool_calls:
            return {
                "role": "assistant",
                "content": m.content or None,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments),
                        },
                    }
                    for tc in m.tool_calls
                ],
            }
        if m.role == "tool":
            return {
                "role": "tool",
                "tool_call_id": m.tool_call_id or "",
                "content": m.content,
            }
        return {"role": m.role, "content": m.content}

    @staticmethod
    def _tool_spec(t: ToolSpec) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters,
            },
        }
