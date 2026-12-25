import sqlite3

import pytest

from tests.fixtures import GOOD_DRAFT
from workbench.exporters import (
    list_existing_adrs,
    next_adr_number,
    save_adr_to_vault,
    to_madr_artifact,
)
from workbench.storage import HistoryStore


def test_next_adr_number_and_list(vault):
    items = list_existing_adrs(vault)
    assert len(items) == 1 and items[0]["number"] == 1
    assert next_adr_number(vault) == 2


def test_madr_artifact_has_required_sections():
    md = to_madr_artifact(GOOD_DRAFT, number=2, run_id="abc123", reviewer="Богатир", status="accepted")
    for part in ("# ADR-0002:", "## Context", "## Considered Options", "## Decision Outcome", "### Consequences"):
        assert part in md
    assert 'approved_by: "Богатир"' in md


def test_save_adr_no_overwrite_and_blocks_traversal(vault):
    p1 = save_adr_to_vault(vault, "one", 2, "Test ADR")
    p2 = save_adr_to_vault(vault, "two", 2, "Test ADR")
    assert p1.exists() and p2.exists() and p1 != p2
    assert p1.parent.name == "Inbox"
    with pytest.raises(ValueError):
        save_adr_to_vault(vault, "bad", 2, "Hack", folder="../../outside")


def test_history_store_lifecycle_and_constraints(tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    rid = store.add("team", "req", "out", llm_calls=5, tokens=1000, seconds=4.2, stop_reason="approved")
    store.rate(rid, 1)
    store.mark_saved(rid, "Inbox/ADR-0002.md")
    s = store.summary()
    assert s["runs"] == 1 and s["positive_share"] == 1.0 and s["saved"] == 1
    with pytest.raises(sqlite3.IntegrityError):
        store.add("invalid_kind", "x", "y", 1, 1, 1.0)