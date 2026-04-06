"""Ollama implementation of LLMProvider."""
from __future__ import annotations

import json
import uuid
from typing import Any

import ollama

from .base import LLMProvider, LLMResponse, Message, ToolCall, ToolSpec


class OllamaProvider(LLMProvider):
    def __init__(self, model: str, host: str = "http://localhost:11434") -> None:
        self.model = model
        self.client = ollama.Client(host=host)

    def chat(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse:
        ollama_messages = [self._to_ollama(m) for m in messages]
        ollama_tools = [self._tool_spec(t) for t in tools]
        resp = self.client.chat(
            model=self.model,
            messages=ollama_messages,
            tools=ollama_tools or None,
            options={"temperature": 0.1},
        )
        msg = resp.get("message", {})
        content = msg.get("content", "") or ""
        tcs: list[ToolCall] = []
        for tc in msg.get("tool_calls", []) or []:
            fn = tc.get("function", {})
            args = fn.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            tcs.append(
                ToolCall(
                    id=tc.get("id") or str(uuid.uuid4()),
                    name=fn.get("name", ""),
                    arguments=args or {},
                )
            )
        return LLMResponse(content=content, tool_calls=tcs)

    @staticmethod
    def _to_ollama(m: Message) -> dict[str, Any]:
        out: dict[str, Any] = {"role": m.role, "content": m.content}
        if m.tool_calls:
            out["tool_calls"] = [
                {
                    "function": {
                        "name": tc.name,
                        "arguments": tc.arguments,
                    }
                }
                for tc in m.tool_calls
            ]
        if m.role == "tool" and m.name:
            out["name"] = m.name
        return out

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
