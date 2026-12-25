"""Детерміновані вузли графа ADR: перевірки, маршрутизація та збирання Markdown MADR."""

from google.adk import Context, Event

MAX_DRAFTS = 3
MAX_REQUEST_CHARS = 2000


def as_text(node_input) -> str:
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


def intake(ctx: Context, node_input) -> Event:
    text = as_text(node_input).strip()
    ctx.state["drafts"] = 0
    ctx.state["feedback"] = ""
    ctx.state["format_issues"] = []
    if len(text) < 20:
        return Event(
            route="reject",
            output="Опишіть архітектурну задачу щонайменше одним реченням (від 20 символів).",
        )
    if len(text) > MAX_REQUEST_CHARS:
        return Event(
            route="reject",
            output=f"Запит довший за {MAX_REQUEST_CHARS} символів; скоротіть його.",
        )
    ctx.state["request"] = text
    return Event(route="ok", output=text)


def format_issues(draft: dict) -> list[str]:
    """Обов'язкова детермінована перевірка варіанта №3: розділи Context, Options, Decision, Consequences."""
    issues: list[str] = []
    if not str(draft.get("context") or "").strip():
        issues.append("Порожній або відсутній розділ Context.")

    options = draft.get("options") or []
    if len(options) < 2:
        issues.append(
            f"У розділі Options має бути щонайменше 2 варіанти, отримано {len(options)}."
        )
    for idx, opt in enumerate(options, 1):
        if not str(opt.get("name") or "").strip():
            issues.append(f"Варіант {idx} не має назви.")
        if not (opt.get("pros") or []):
            issues.append(f"Варіант {idx} не містить переваг (pros).")
        if not (opt.get("cons") or []):
            issues.append(f"Варіант {idx} не містить недоліків (cons).")

    if (
        not str(draft.get("decision") or "").strip()
        or not str(draft.get("chosen_option") or "").strip()
    ):
        issues.append("Порожній розділ Decision або не вказано chosen_option.")

    consequences = draft.get("consequences") or {}
    if not (consequences.get("positive") or []) or not (
        consequences.get("negative") or []
    ):
        issues.append(
            "Розділ Consequences має містити і позитивні, і негативні наслідки."
        )
    return issues


def format_check(ctx: Context, node_input) -> Event:
    ctx.state["drafts"] = ctx.state.get("drafts", 0) + 1
    draft = (
        node_input
        if isinstance(node_input, dict)
        else (ctx.state.get("adr_draft") or {})
    )
    issues = format_issues(draft)
    if issues and ctx.state["drafts"] < MAX_DRAFTS:
        ctx.state["feedback"] = "Виправ структуру ADR: " + "; ".join(issues)
        return Event(route="fix", output=issues)
    ctx.state["format_issues"] = issues
    return Event(route="ok", output=draft)


def gate(ctx: Context, node_input) -> Event:
    verdict = (
        node_input if isinstance(node_input, dict) else (ctx.state.get("verdict") or {})
    )
    if verdict.get("decision") == "APPROVE":
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output=verdict)
    if ctx.state.get("drafts", 0) >= MAX_DRAFTS:
        ctx.state["stop_reason"] = "max_drafts"
        return Event(route="publish", output=verdict)
    ctx.state["feedback"] = "; ".join(verdict.get("comments") or [])
    return Event(route="revise", output=verdict)


def render_report(state: dict, include_meta: bool = True) -> str:
    draft = state.get("adr_draft") or {}
    verdict = state.get("verdict") or {}
    options = draft.get("options") or []
    consequences = draft.get("consequences") or {}

    lines = [f"# ADR: {draft.get('title', 'Architectural Decision Record')}", ""]
    lines += ["## Context", str(draft.get("context") or "—"), ""]
    lines += ["## Options"]
    for opt in options:
        lines.append(f"### {opt.get('name', 'Option')}")
        lines.append(str(opt.get("summary") or ""))
        lines += [f"- **Pros:** {p}" for p in opt.get("pros") or []]
        lines += [f"- **Cons:** {c}" for c in opt.get("cons") or []]
        lines.append("")
    lines += [
        "## Decision",
        f"**Обраний варіант:** {draft.get('chosen_option', '—')}",
        "",
        str(draft.get("decision") or "—"),
        "",
        "## Consequences",
        "**Позитивні:**",
        *[f"- {p}" for p in consequences.get("positive") or []],
        "**Негативні:**",
        *[f"- {n}" for n in consequences.get("negative") or []],
    ]
    if include_meta:
        lines += [
            "",
            "## Рішення рецензента",
            f"{verdict.get('decision', 'single call')} після {state.get('drafts', 1)} чернеток "
            f"(причина зупинки: {state.get('stop_reason', 'single call')}).",
        ]
        if verdict.get("decision") != "APPROVE" and verdict.get("comments"):
            lines += [
                "",
                "Невиконані зауваження:",
                *[f"- {c}" for c in verdict["comments"]],
            ]
        if state.get("format_issues"):
            lines += [
                "",
                "Порушення формату:",
                *[f"- {i}" for i in state["format_issues"]],
            ]
    return "\n".join(lines)


def publish(ctx: Context, node_input) -> Event:
    report = render_report(ctx.state.to_dict(), include_meta=True)
    ctx.state["report"] = report
    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    return Event(message=f"Запит відхилено: {node_input}", output=None)
