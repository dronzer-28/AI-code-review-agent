"""Anthropic implementation of LLMProvider."""
from __future__ import annotations

import json
import uuid
from typing import Any

from anthropic import Anthropic

from .base import LLMProvider, LLMResponse, Message, ToolCall, ToolSpec


class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "claude-sonnet-4-6") -> None:
        self.model = model
        self.client = Anthropic(api_key=api_key)

    def chat(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse:
        system = next((m.content for m in messages if m.role == "system"), "")
        anth_messages = [self._to_anthropic(m) for m in messages if m.role != "system"]
        anth_tools = [{
            "name": t.name,
            "description": t.description,
            "input_schema": t.parameters,
            } for t in tools]
        resp = self.client.messages.create(
            model=self.model,
            system=system,
            messages=anth_messages,
            tools=anth_tools or [],
            max_tokens=2048,
            temperature=0.1,
        )
        content_text = ""
        tcs: list[ToolCall] = []
        for block in resp.content:
            if block.type == "text":                                                       
                content_text += block.text                                                 
            elif block.type == "tool_use":
                tcs.append(                                                                
                    ToolCall(
                        id=block.id,
                        name=block.name,
                        arguments=dict(block.input) if block.input else {},                
                    )
                )                                                                          
        return LLMResponse(
            content=content_text,
            tool_calls=tcs,
            tokens_in=resp.usage.input_tokens,
            tokens_out=resp.usage.output_tokens,
        )

    @staticmethod
    def _to_anthropic(m: Message) -> dict[str, Any]:
        if m.role == "assistant" and m.tool_calls:
            blocks: list[dict[str, Any]] = []
            if m.content:
                blocks.append({"type": "text", "text": m.content})
            for tc in m.tool_calls:
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": tc.id,
                        "name": tc.name,
                        "input": tc.arguments,
                    }
                )
            return {"role": "assistant", "content": blocks}
        if m.role == "tool":
            return{
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": m.tool_call_id,
                        "content": m.content,
                    }
                ],
            }
        return {"role": m.role, "content": m.content}
