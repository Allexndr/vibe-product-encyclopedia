"""Rebuild archive/index.json and archive/README.md from archive/branches/*.json."""
import json
import sys
from pathlib import Path


def load_branches(root: Path) -> list[dict]:
    files = sorted((root / "archive" / "branches").glob("*.json"))
    return [json.loads(f.read_text(encoding="utf-8")) for f in files]


def safe_url(url: str) -> str:
    return url.replace("(", "%28").replace(")", "%29")


def render(root: Path) -> dict[Path, str]:
    branches = load_branches(root)
    rows = []
    for b in branches:
        dates = [e.get("date", "") for e in b.get("entries", [])]
        rows.append({"slug": b["slug"], "title": b["title"], "about": b["about"],
                     "count": len(dates), "updated": max(dates, default="")})
    index = {"version": 1, "updated": max((r["updated"] for r in rows), default=""),
             "total": sum(r["count"] for r in rows), "branches": rows}

    out = {root / "archive" / "index.json": json.dumps(index, ensure_ascii=False, indent=2) + "\n"}
    lines = ["# Архив", "",
             f"Записей: {index['total']}. Последнее обновление: {index['updated'] or 'ещё не было'}.",
             "", "Файлы ниже собираются скриптом `archivist/build.py`, руками их не правят.", "",
             "| Ветка | О чём | Записей | Обновлена |", "|---|---|---|---|"]
    for r in rows:
        lines.append(f"| [{r['title']}]({r['slug']}.md) | {r['about']} | {r['count']} | {r['updated'] or '—'} |")
    out[root / "archive" / "README.md"] = "\n".join(lines) + "\n"

    for b in branches:
        page = [f"# {b['title']}", "", b["about"], ""]
        for e in sorted(b.get("entries", []), key=lambda e: e.get("date", ""), reverse=True):
            old = " (устарело)" if e.get("status") == "outdated" else ""
            page += [f"## {e.get('title', '')}{old}", "", f"*{e.get('date', '')}*", "", e.get("summary", ""), ""]
            if e.get("how"):
                page += [f"**Как применить:** {e['how']}", ""]
            page += [f"- [{s.get('label', '')}]({safe_url(s.get('url', ''))})" for s in e.get("sources", [])]
            page.append("")
        out[root / "archive" / f"{b['slug']}.md"] = "\n".join(page).rstrip() + "\n"
    return out


def build(root: Path) -> None:
    for path, text in render(root).items():
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
