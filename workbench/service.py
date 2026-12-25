"""Сервісний шар: усі сценарії робочого місця без жодної залежності від Streamlit."""

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from .exporters import (
    adr_filename,
    list_existing_adrs,
    next_adr_number,
    save_adr_to_vault,
    to_madr_artifact,
)
from .runner import OnEvent, RunResult, run_agent
from .storage import HistoryStore

SOURCE = re.compile(r'source="\[\[([^\]]+)\]\]" path="([^"]+)"')
CITATION = re.compile(r"\[\[([^\]]+)\]\]")


@dataclass
class Answer:
    run_id: str
    text: str
    sources: list[dict]
    invalid_citations: list[str]
    result: RunResult

    @property
    def linked_text(self) -> str:
        """Замінює [[Нотатка#Розділ]] на клікабельне посилання obsidian://."""
        urls = {s["label"]: s["url"] for s in self.sources}
        return CITATION.sub(
            lambda m: f"[{m.group(1)}]({urls[m.group(1)]})" if m.group(1) in urls else m.group(0),
            self.text,
        )


@dataclass
class TeamRun:
    run_id: str
    draft: dict
    report: str
    adr_number: int
    adr_filename: str
    adr_markdown: str
    result: RunResult


class WorkbenchService:
    def __init__(
        self,
        team_agent,
        kb_agent,
        history: HistoryStore,
        vault: Path | None = None,
        vault_name: str = "",
    ):
        self.team_agent = team_agent
        self.kb_agent = kb_agent
        self.history = history
        self.vault = vault
        self.vault_name = vault_name

    def obsidian_url(self, path: str) -> str:
        return f"obsidian://open?vault={quote(self.vault_name)}&file={quote(path)}"

    def list_adrs(self) -> list[dict]:
        """Додаткова функція варіанта №3: список наявних ADR у базі знань із obsidian://."""
        return [
            {**item, "url": self.obsidian_url(item["path"])}
            for item in list_existing_adrs(self.vault)
        ]

    def ask(self, question: str, on_event: OnEvent | None = None) -> Answer:
        result = run_agent(self.kb_agent, question, on_event)
        found: dict[str, str] = {}
        for output in result.tool_outputs:
            for label, path in SOURCE.findall(output):
                found[label] = path
        cited = [c.split("|")[0].strip() for c in CITATION.findall(result.final_text)]
        known_notes = {label.split("#")[0].strip() for label in found}
        invalid = sorted(
            {c for c in cited if c not in found and c.split("#")[0].strip() not in known_notes}
        )
        sources = [
            {"label": label, "path": path, "url": self.obsidian_url(path)}
            for label, path in found.items()
        ]
        run_id = self.history.add(
            "ask",
            question,
            result.final_text,
            sum(result.llm_calls.values()),
            result.tokens,
            result.seconds,
            details={"sources": list(found), "invalid": invalid},
        )
        return Answer(run_id, result.final_text, sources, invalid, result)

    def run_team(self, request: str, on_event: OnEvent | None = None) -> TeamRun:
        result = run_agent(self.team_agent, request, on_event)
        state = result.state
        draft = state.get("adr_draft") or {}
        report = state.get("report") or result.final_text
        number = next_adr_number(self.vault)
        title = str(draft.get("title") or "Architectural Decision")
        filename = adr_filename(number, title)
        run_id = self.history.add(
            "team",
            request,
            report,
            sum(result.llm_calls.values()),
            result.tokens,
            result.seconds,
            state.get("stop_reason", ""),
            details={"drafts": state.get("drafts"), "llm_calls": result.llm_calls},
        )
        adr_md = to_madr_artifact(draft, number, run_id=run_id, status="proposed") if draft else ""
        return TeamRun(run_id, draft, report, number, filename, adr_md, result)

    def save_adr(self, run: TeamRun, reviewer: str) -> Path:
        if not self.vault:
            raise RuntimeError("vault is not configured")
        if not reviewer.strip():
            raise ValueError("reviewer name is required")
        number = next_adr_number(self.vault)
        title = str(run.draft.get("title") or "Architectural Decision")
        note_text = to_madr_artifact(
            run.draft, number, run_id=run.run_id, reviewer=reviewer.strip(), status="accepted"
        )
        path = save_adr_to_vault(self.vault, note_text, number, title, folder="Inbox")
        self.history.mark_saved(run.run_id, str(path))
        return path

    def rate(self, run_id: str, positive: bool) -> None:
        self.history.rate(run_id, int(positive))


def build_service() -> WorkbenchService:
    import os

    from app.agent import build_workflow, gemini
    from app.kb_assistant import build_kb_assistant
    from kb.tools import build_tools

    tools = build_tools()
    team = build_workflow(gemini(), kb_search=tools.search_knowledge)
    assistant = build_kb_assistant(gemini(), tools)
    history = HistoryStore(os.getenv("WORKBENCH_DB", "workbench.db"))
    return WorkbenchService(
        team, assistant, history, tools.vault, os.getenv("OBSIDIAN_VAULT_NAME", tools.vault.name)
    )