"""Демонстраційний режим без ключа Gemini API.

Запуск: PYTHONPATH=. uv run streamlit run tests/demo_app.py
"""

import tempfile
from pathlib import Path

import chromadb
import streamlit as st

from app.agent import build_workflow
from app.kb_assistant import build_kb_assistant
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import KnowledgeStore
from kb.tools import KnowledgeTools
from tests.fixtures import APPROVE, CONS, CTX, GOOD_DRAFT, PROS
from tests.scripted import ScriptedLlm, ToolCallingLlm
from workbench.service import WorkbenchService
from workbench.storage import HistoryStore

ROOT = Path(__file__).resolve().parents[1]


@st.cache_resource
def demo_service() -> WorkbenchService:
    tmp = Path(tempfile.mkdtemp())
    vault = tmp / "kb-vault"
    (vault / "Поведінкові").mkdir(parents=True)
    (vault / "ADR").mkdir()
    (vault / "Поведінкові" / "Strategy.md").write_text(
        "---\ntags: [поведінкові, gof]\n---\n# Strategy\n\n"
        "## Ключова ідея\nStrategy інкапсулює алгоритми й дозволяє замінювати їх під час виконання [[State]].\n",
        encoding="utf-8",
    )
    (vault / "ADR" / "ADR-0001 - Вибір СУБД.md").write_text(
        "---\nadr_number: 1\nstatus: accepted\ntags: [adr]\n---\n"
        "# ADR-0001: Вибір СУБД\n\n## Context\nЗберігання телеметрії.\n",
        encoding="utf-8",
    )
    store = KnowledgeStore(
        HashEmbedder(), "demo_kb", client=chromadb.PersistentClient(path=str(tmp / "chroma"))
    )
    index_vault(vault, store)
    tools = KnowledgeTools(store, vault, top_k=3, max_distance=0.95)
    team = ScriptedLlm(
        model="demo",
        script={
            "ADR context analyst": [CTX],
            "PRO options analyst": [PROS],
            "CON options analyst": [CONS],
            "ADR decision writer": [GOOD_DRAFT],
            "ADR critic": [APPROVE],
        },
    )
    kb_model = ToolCallingLlm(
        model="demo",
        tool_query="Strategy алгоритми",
        answer="Strategy дозволяє замінювати алгоритми під час виконання [[Strategy#Ключова ідея]].",
    )
    return WorkbenchService(
        build_workflow(team, kb_search=tools.search_knowledge),
        build_kb_assistant(kb_model, tools),
        HistoryStore(tmp / "history.db"),
        vault=vault,
        vault_name="kb-vault",
    )


st.session_state.setdefault("service", demo_service())
exec((ROOT / "streamlit_app.py").read_text(encoding="utf-8"))