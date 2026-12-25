"""Підмінні моделі для тестів сервісу, AppTest і демонстраційного режиму."""

import json
from collections.abc import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field


class ScriptedLlm(BaseLlm):
    script: dict[str, list] = Field(default_factory=dict)
    calls: list[str] = Field(default_factory=list)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(llm_request.config.system_instruction or "")
        for marker, replies in self.script.items():
            if marker in instruction:
                self.calls.append(marker)
                reply = replies.pop(0) if len(replies) > 1 else replies[0]
                text = reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)
                yield LlmResponse(
                    content=types.Content(role="model", parts=[types.Part.from_text(text=text)])
                )
                return
        raise AssertionError(f"no scripted reply for: {instruction[:80]}")


class ToolCallingLlm(BaseLlm):
    """Спершу викликає інструменти, потім повертає підготовлену текстову відповідь."""

    tool_query: str = "Strategy"
    answer: str = ""

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        last_parts = llm_request.contents[-1].parts if llm_request.contents else []
        got_tool_response = any(p.function_response is not None for p in (last_parts or []))
        if not got_tool_response:
            part = types.Part(
                function_call=types.FunctionCall(
                    name="search_knowledge", args={"query": self.tool_query}
                )
            )
        else:
            part = types.Part(text=self.answer)
        yield LlmResponse(content=types.Content(role="model", parts=[part]))