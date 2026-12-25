import pytest

from tests.fixtures import REQUEST


def test_team_uses_kb_context_and_assigns_next_adr_number(service):
    events = []
    run = service.run_team(REQUEST, on_event=events.append)
    assert run.adr_number == 2
    assert run.adr_filename.startswith("ADR-0002")
    assert "## Decision Outcome" in run.adr_markdown
    assert run.result.state["kb_context"].startswith(("<fragment", "NOT_FOUND"))
    assert any(e["node"].startswith("retrieve_context") for e in events)
    assert service.history.get(run.run_id)["stop_reason"] == "approved"


def test_ask_returns_verified_obsidian_sources(service):
    ans = service.ask("Що таке Strategy?")
    assert "[[Strategy#Ключова ідея]]" in ans.text
    assert ans.invalid_citations == []
    assert ans.sources and ans.sources[0]["url"].startswith("obsidian://open?vault=kb-vault&file=")


def test_save_adr_requires_reviewer_and_writes_inbox(service):
    run = service.run_team(REQUEST)
    with pytest.raises(ValueError):
        service.save_adr(run, reviewer="   ")
    path = service.save_adr(run, reviewer="Богатир")
    assert path.parent.name == "Inbox" and path.name.startswith("ADR-0002")
    assert 'approved_by: "Богатир"' in path.read_text(encoding="utf-8")


def test_list_adrs_returns_existing_vault_adrs(service):
    adrs = service.list_adrs()
    assert len(adrs) == 1 and adrs[0]["number"] == 1
    assert adrs[0]["url"].startswith("obsidian://open?vault=kb-vault")