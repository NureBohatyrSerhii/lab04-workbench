"""Експортер ADR за шаблоном MADR із автоматичною нумерацією й захищеним записом в Inbox/."""

import re
from datetime import date
from pathlib import Path

ADR_NAME_RE = re.compile(r"^ADR-(\d{4})\b(.*)$", re.IGNORECASE)


def slugify(title: str) -> str:
    """Безпечна назва файлу (літери включно з кирилицею, цифри, пробіли, дефіси)."""
    cleaned = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE).strip()
    return re.sub(r"\s+", " ", cleaned)[:80] or "decision"


def list_existing_adrs(vault: Path | None) -> list[dict]:
    """Знаходить усі наявні ADR-NNNN*.md у сховищі (пропускаючи службові папки . і _)."""
    if not vault or not vault.is_dir():
        return []
    items: list[dict] = []
    for file in sorted(vault.rglob("*.md")):
        rel = file.relative_to(vault)
        if any(part.startswith((".", "_")) for part in rel.parts):
            continue
        match = ADR_NAME_RE.match(file.stem)
        if match:
            title = match.group(2).lstrip(" -_") or file.stem
            items.append(
                {
                    "number": int(match.group(1)),
                    "filename": file.name,
                    "title": title,
                    "path": rel.as_posix(),
                }
            )
    return sorted(items, key=lambda x: x["number"])


def next_adr_number(vault: Path | None) -> int:
    """Повертає наступний вільний номер ADR (починаючи з 1, якщо ADR ще немає)."""
    existing = list_existing_adrs(vault)
    return (existing[-1]["number"] + 1) if existing else 1


def adr_filename(number: int, title: str) -> str:
    return f"ADR-{number:04d} - {slugify(title)}.md"


def to_madr_artifact(
    draft: dict,
    number: int,
    run_id: str = "draft",
    reviewer: str = "",
    status: str = "proposed",
) -> str:
    """Формує файл ADR за шаблоном MADR із YAML-властивостями для Obsidian і Git-репозиторію."""
    title = str(draft.get("title") or "Architectural Decision")
    options = draft.get("options") or []
    consequences = draft.get("consequences") or {}
    lines = [
        "---",
        f"adr_number: {number}",
        f"status: {status}",
        f"date: {date.today().isoformat()}",
        "tags: [adr, architecture, generated]",
        f'source: "workbench run {run_id}"',
    ]
    if reviewer:
        lines.append(f'approved_by: "{reviewer}"')
    lines += [
        "---",
        "",
        f"# ADR-{number:04d}: {title}",
        "",
        "## Context",
        str(draft.get("context") or "—"),
        "",
        "## Considered Options",
    ]
    for opt in options:
        lines.append(f"### {opt.get('name', 'Option')}")
        if opt.get("summary"):
            lines.append(str(opt["summary"]))
        lines += [f"- Good, because {p}" for p in opt.get("pros") or []]
        lines += [f"- Bad, because {c}" for c in opt.get("cons") or []]
        lines.append("")
    lines += [
        "## Decision Outcome",
        f"Chosen option: **{draft.get('chosen_option', '—')}**.",
        "",
        str(draft.get("decision") or "—"),
        "",
        "### Consequences",
        "**Positive:**",
        *[f"- {p}" for p in consequences.get("positive") or []],
        "**Negative:**",
        *[f"- {n}" for n in consequences.get("negative") or []],
    ]
    return "\n".join(lines).rstrip() + "\n"


def save_adr_to_vault(
    vault: Path, note_text: str, number: int, title: str, folder: str = "Inbox"
) -> Path:
    """Зберігає ADR лише всередину папки Inbox/ сховища та ніколи не перезаписує наявні файли."""
    target_dir = (vault / folder).resolve()
    if not target_dir.is_relative_to(vault.resolve()):
        raise ValueError("folder outside the vault")
    target_dir.mkdir(parents=True, exist_ok=True)
    base = Path(adr_filename(number, title)).stem
    path, n = target_dir / f"{base}.md", 2
    while path.exists():
        path, n = target_dir / f"{base} ({n}).md", n + 1
    path.write_text(note_text, encoding="utf-8")
    return path