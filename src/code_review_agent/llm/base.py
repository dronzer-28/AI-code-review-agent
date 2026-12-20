"""LLM provider abstraction so Ollama can be swapped for Anthropic/OpenAI later."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class Message:
    role: str  # "system" | "user" | "assistant" | "tool"
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None  # for role=="tool"
    name: str | None = None  # tool name for role=="tool"


@dataclass
class LLMResponse:
    content: str
    tool_calls: list[ToolCall]
    tokens_in: int = 0
    tokens_out: int = 0


class LLMProvider(Protocol):
    def chat(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse: ...
