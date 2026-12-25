import streamlit as st
from streamlit.testing.v1 import AppTest

from tests.fixtures import REQUEST


def start(service) -> AppTest:
    at = AppTest.from_file("../streamlit_app.py", default_timeout=60)
    at.session_state["service"] = service
    return at.run()


def test_three_tabs_and_no_errors(service):
    at = start(service)
    assert not at.exception
    assert [t.label for t in at.tabs] == ["База знань", "Команда агентів", "Історія і метрики"]


def test_chat_answer_with_sources(service):
    at = start(service)
    at.chat_input[0].set_value("Що таке Strategy?").run()
    assistant = [m for m in at.chat_message if m.name == "assistant"]
    text = assistant[-1].markdown[0].value
    assert "[Strategy#Ключова ідея](obsidian://open?vault=kb-vault" in text
    assert "Фрагменти, знайдені агентом" in text


def test_team_run_and_human_approval(service):
    at = start(service)
    at.text_area[0].set_value(REQUEST)
    next(b for b in at.button if b.label == "Запустити команду ADR").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Decision" in md.value for md in at.markdown), [m.value[:60] for m in at.markdown]
    save = next(b for b in at.button if b.label == "Зберегти ADR у Obsidian (Inbox)")
    assert save.disabled
    at.text_input[0].set_value("Богатир")
    at.checkbox[0].check().run()
    next(b for b in at.button if b.label == "Зберегти ADR у Obsidian (Inbox)").click().run()
    assert any("Збережено:" in s.value for s in at.success)
    assert list((service.vault / "Inbox").glob("ADR-0002*.md"))


def test_missing_configuration_is_reported(monkeypatch):
    st.cache_resource.clear()
    monkeypatch.setenv("OBSIDIAN_VAULT", "")
    monkeypatch.setenv("CHROMA_PATH", "")
    at = AppTest.from_file("../streamlit_app.py", default_timeout=60).run()
    assert not at.exception
    assert any("Не вдалося запустити сервіс" in e.value for e in at.error)
