"""Команда ADR із ЛР 3 + вузол контексту з бази знань Obsidian (ЛР 2)."""

import os
from collections.abc import Callable

from google.adk import Context, Workflow
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import format_check, gate, intake, publish, reject

from dotenv import load_dotenv

load_dotenv()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

KbSearch = Callable[[str], str]


def build_workflow(model: BaseLlm | str, kb_search: KbSearch | None = None) -> Workflow:
    a = build_agents(model)
    analyses = JoinNode(name="analyses")

    def retrieve_context(ctx: Context, node_input):
        """Детермінований RAG-крок: підтягує патерни/попередні ADR з БЗ до context_analyst."""
        request = ctx.state.get("request", "")
        ctx.state["kb_context"] = (
            kb_search(request) if kb_search else "NOT_FOUND: no knowledge base"
        )
        return node_input

    return Workflow(
        name="adr_team",
        max_concurrency=2,
        edges=[
            ("START", intake),
            (intake, {"ok": retrieve_context, "reject": reject}),
            (retrieve_context, a["context_analyst"]),
            (a["context_analyst"], (a["pro_analyst"], a["con_analyst"])),
            (a["pro_analyst"], analyses),
            (a["con_analyst"], analyses),
            (analyses, a["decision_writer"]),
            (a["decision_writer"], format_check),
            (format_check, {"ok": a["critic"], "fix": a["decision_writer"]}),
            (a["critic"], gate),
            (gate, {"revise": a["decision_writer"], "publish": publish}),
        ],
    )


def gemini() -> Gemini:
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=6))