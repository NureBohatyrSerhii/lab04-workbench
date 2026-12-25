"""Робоче місце архітектора ПЗ: база знань GoF + команда ADR + історія і метрики.

Запуск: uv run streamlit run streamlit_app.py
"""

import pandas as pd
import streamlit as st

from workbench.service import WorkbenchService, build_service

MAX_TEAM_RUNS = 10
NODE_LABELS = {
    "intake": "Перевірка запиту",
    "retrieve_context": "Пошук правил у базі знань",
    "context_analyst": "Аналіз контексту та варіантів",
    "pro_analyst": "Аргументи ЗА",
    "con_analyst": "Аргументи ПРОТИ",
    "analyses": "Збирання аналізів",
    "decision_writer": "Підготовка чернетки ADR",
    "format_check": "Перевірка розділів MADR",
    "critic": "Критика та рев'ю ADR",
    "gate": "Рішення / ліміт циклу",
    "publish": "Формування звіту ADR",
    "reject": "Запит відхилено",
}

st.set_page_config(page_title="Робоче місце архітектора", page_icon="🏛️", layout="wide")


@st.cache_resource
def cached_service() -> WorkbenchService:
    return build_service()


def get_service() -> WorkbenchService | None:
    if "service" in st.session_state:
        return st.session_state["service"]
    try:
        return cached_service()
    except Exception as exc:
        st.error(f"Не вдалося запустити сервіс: {exc}")
        st.info(
            "Перевірте .env (GEMINI_API_KEY, OBSIDIAN_VAULT, CHROMA_PATH) і переконайтесь, "
            "що індекс Chroma з ЛР 2 побудовано."
        )
        return None


service = get_service()
if service is None:
    st.stop()

state = st.session_state
state.setdefault("messages", [])
state.setdefault("team_runs", 0)

tab_ask, tab_team, tab_history = st.tabs(["База знань", "Команда агентів", "Історія і метрики"])

# ---------------------------------------------------------------- База знань
with tab_ask:
    for msg in state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    question = st.chat_input("Запитайте про патерни GoF, антипатерни або попередні ADR")
    if question:
        state.messages.append({"role": "user", "content": question})
        with st.status("Агент шукає в базі знань...", expanded=False) as status:
            def log(event: dict) -> None:
                if event["author"] != "user" and event["text"]:
                    status.write(f"{event['author']}: {event['text'][:80]}")

            answer = service.ask(question, on_event=log)
            status.update(label="Відповідь готова", state="complete")
        sources = "\n".join(f"- [{s['label']}]({s['url']})" for s in answer.sources)
        content = answer.linked_text + (
            f"\n\n**Фрагменти, знайдені агентом:**\n{sources}" if sources else ""
        )
        if answer.invalid_citations:
            content += "\n\n⚠️ Посилання без підтвердження: " + ", ".join(answer.invalid_citations)
        state.messages.append({"role": "assistant", "content": content})
        st.rerun()

# ---------------------------------------------------------------- Команда агентів
with tab_team:
    # Додаткова функція варіанта №3: список наявних ADR із бази знань
    existing_adrs = service.list_adrs()
    with st.expander(f"Наявні ADR у базі знань ({len(existing_adrs)})", expanded=False):
        if existing_adrs:
            for item in existing_adrs:
                st.markdown(
                    f"- **ADR-{item['number']:04d}:** [{item['title']}]({item['url']}) (`{item['path']}`)"
                )
        else:
            st.caption("У сховищі ще немає збережених ADR-файлів. Наступний номер: ADR-0001.")

    with st.form("team_form"):
        request = st.text_area(
            "Опис архітектурної задачі",
            height=120,
            placeholder="Потрібно обрати протокол телеметрії (MQTT чи HTTP REST) для 200 автономних IoT-сенсорів...",
        )
        submitted = st.form_submit_button(
            "Запустити команду ADR", disabled=state.team_runs >= MAX_TEAM_RUNS
        )
    if submitted and request.strip():
        state.team_runs += 1
        with st.status("Команда готує ADR...", expanded=True) as status:
            def show(event: dict) -> None:
                base = event["node"].split("@")[0]
                if base in NODE_LABELS:
                    route = f" → {event['route']}" if event["route"] else ""
                    status.write(f"{NODE_LABELS[base]}{route}")

            state.last_run = service.run_team(request.strip(), on_event=show)
            status.update(label="Готово", state="complete", expanded=False)

    run = state.get("last_run")
    if run:
        cols = st.columns(4)
        cols[0].metric("Чернеток", run.result.state.get("drafts", "-"))
        cols[1].metric("Викликів LLM", sum(run.result.llm_calls.values()))
        cols[2].metric("Токенів", run.result.tokens)
        cols[3].metric("Час, с", run.result.seconds)
        st.markdown(run.report)

        c1, c2 = st.columns(2)
        c1.download_button("Завантажити звіт .md", run.report, file_name="adr_report.md")
        if run.adr_markdown:
            c2.download_button(
                f"Завантажити {run.adr_filename}",
                run.adr_markdown,
                file_name=run.adr_filename,
            )

        st.subheader("Перевірка людиною (Human-in-the-Loop)")
        reviewer = st.text_input("Ваше ім'я (архітектор)", key=f"rev_{run.run_id}")
        confirmed = st.checkbox(
            "Я перевірив контекст, варіанти, рішення й наслідки ADR",
            key=f"chk_{run.run_id}",
        )
        if st.button(
            "Зберегти ADR у Obsidian (Inbox)",
            disabled=not (confirmed and reviewer.strip() and bool(run.adr_markdown)),
        ):
            path = service.save_adr(run, reviewer)
            st.success(f"Збережено: {path.name}. За потреби переіндексуйте базу знань.")

        rating = st.feedback("thumbs", key=f"rate_{run.run_id}")
        if rating is not None:
            service.rate(run.run_id, bool(rating))

# ---------------------------------------------------------------- Історія і метрики
with tab_history:
    summary = service.history.summary()
    cols = st.columns(4)
    cols[0].metric("Запусків", summary["runs"] or 0)
    cols[1].metric("Сер. викликів LLM", round(summary["avg_calls"] or 0, 1))
    cols[2].metric("Сер. час, с", round(summary["avg_seconds"] or 0, 1))
    share = summary["positive_share"]
    cols[3].metric("Позитивних оцінок", "-" if share is None else f"{share:.0%}")
    rows = service.history.list()
    if rows:
        frame = pd.DataFrame(rows)
        st.dataframe(frame, hide_index=True)
        st.download_button("Експорт CSV", frame.to_csv(index=False), file_name="runs.csv")
    else:
        st.caption("Запусків ще немає.")

# Бічну панель малюємо останньою, щоб лічильник уже враховував поточний запуск
with st.sidebar:
    st.header("Робоче місце архітектора")
    st.caption("Етап ЖЦ ПЗ: 3 — Проєктування")
    st.metric("Запусків команди в сесії", f"{state.team_runs} / {MAX_TEAM_RUNS}")
    st.caption(f"Сховище Obsidian: {service.vault_name or 'не налаштовано'}")
    st.caption(f"Наявних ADR: {len(service.list_adrs())}")