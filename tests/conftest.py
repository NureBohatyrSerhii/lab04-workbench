"""Фікстури: міні-сховище з нотаткою Strategy та одним наявним ADR-0001."""

from pathlib import Path

import chromadb
import pytest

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


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    root = tmp_path / "kb-vault"
    (root / "Поведінкові").mkdir(parents=True)
    (root / "ADR").mkdir()
    (root / "Поведінкові" / "Strategy.md").write_text(
        "---\ntags: [поведінкові, gof]\n---\n# Strategy\n\n"
        "## Ключова ідея\nStrategy дозволяє замінювати алгоритми під час виконання [[State]].\n",
        encoding="utf-8",
    )
    (root / "ADR" / "ADR-0001 - Вибір СУБД.md").write_text(
        "---\nadr_number: 1\nstatus: accepted\ntags: [adr]\n---\n"
        "# ADR-0001: Вибір СУБД\n\n## Context\nЗберігання телеметрії.\n",
        encoding="utf-8",
    )
    return root


@pytest.fixture
def kb_tools(vault: Path, tmp_path: Path) -> KnowledgeTools:
    store = KnowledgeStore(
        HashEmbedder(), "test_kb", client=chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    )
    index_vault(vault, store)
    return KnowledgeTools(store, vault, top_k=3, max_distance=0.95)


@pytest.fixture
def service(kb_tools: KnowledgeTools, vault: Path, tmp_path: Path) -> WorkbenchService:
    team_model = ScriptedLlm(
        model="scripted",
        script={
            "ADR context analyst": [CTX],
            "PRO options analyst": [PROS],
            "CON options analyst": [CONS],
            "ADR decision writer": [GOOD_DRAFT],
            "ADR critic": [APPROVE],
        },
    )
    kb_model = ToolCallingLlm(
        model="scripted",
        tool_query="Strategy алгоритми",
        answer="Strategy дозволяє замінювати алгоритми під час виконання [[Strategy#Ключова ідея]].",
    )
    return WorkbenchService(
        build_workflow(team_model, kb_search=kb_tools.search_knowledge),
        build_kb_assistant(kb_model, kb_tools),
        HistoryStore(tmp_path / "history.db"),
        vault=vault,
        vault_name="kb-vault",
    )