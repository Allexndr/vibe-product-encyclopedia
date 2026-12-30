"""Gate that runs before every commit of the archive. Exit code 1 means: do not commit."""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import build
import privacy

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
LIMITS = {"title": 140, "summary": 900, "how": 500}


def plain(value: str, extra: str = "") -> bool:
    """One line that cannot open a heading, an HTML tag or a link in the generated pages."""
    return not re.search(r"[\r\n<>]|\]\(|\]\[" + extra, value)


def good_url(url: str) -> bool:
    if re.search(r"[\s<>\[\]\"'`\\]", url) or not url.startswith("https://"):
        return False
    try:
        return "." in (urlsplit(url).hostname or "")
    except ValueError:
        return False


def entry_problems(where: str, e: dict) -> list[str]:
    out = []
    if not SLUG.fullmatch(str(e.get("id", ""))):
        out.append(f"{where}: bad id")
    if not DATE.fullmatch(str(e.get("date", ""))):
        out.append(f"{where}: date must be YYYY-MM-DD")
    for field, limit in LIMITS.items():
        value = e.get(field, "")
        if not isinstance(value, str) or (field != "how" and not value.strip()):
            out.append(f"{where}: {field} is empty")
        elif len(value) > limit:
            out.append(f"{where}: {field} is longer than {limit}")
        elif not plain(value):
            out.append(f"{where}: {field} must be one line without HTML or links")
    if e.get("status") not in ("current", "outdated"):
        out.append(f"{where}: status must be current or outdated")
    sources = e.get("sources")
    if not isinstance(sources, list) or not sources:
        out.append(f"{where}: no sources")
    else:
        for s in sources:
            label = str(s.get("label", ""))
            if not good_url(str(s.get("url", ""))) or not label or not plain(label, r"|[\[\]]"):
                out.append(f"{where}: source needs a plain label and a clean https url")
    return out


def problems(root: Path) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for path in sorted((root / "archive").rglob("*")):
        if not path.is_file() or path.name == ".DS_Store":
            continue
        found = privacy.findings(path.read_text(encoding="utf-8"))
        if found:
            out.append(f"{path.relative_to(root)}: personal data or secret ({', '.join(found)})")
    for path in sorted((root / "archive" / "branches").glob("*.json")):
        try:
            branch = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            out.append(f"{path.name}: invalid JSON, line {error.lineno}")
            continue
        if branch.get("slug") != path.stem or not SLUG.fullmatch(path.stem):
            out.append(f"{path.name}: slug must match the file name")
        for field in ("title", "about"):
            value = str(branch.get(field, ""))
            if not value or not plain(value, r"|[|\[\]]"):
                out.append(f"{path.name}: {field} is required, one plain line")
        for i, e in enumerate(branch.get("entries", [])):
            where = f"{path.name}#{e.get('id', i)}"
            out += entry_problems(where, e)
            if e.get("id") in seen:
                out.append(f"{where}: duplicate id")
            seen.add(e.get("id"))
    if not out:
        generated = build.render(root)
        allowed = set(generated) | set((root / "archive" / "branches").glob("*.json"))
        allowed.add(root / "archive" / "CHANGELOG.md")
        for path in sorted((root / "archive").rglob("*")):
            if path.is_file() and path not in allowed and path.name != ".DS_Store":
                out.append(f"{path.relative_to(root)}: unexpected file in archive/")
        for path, text in generated.items():
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                out.append(f"{path.relative_to(root)}: stale, run archivist/build.py")
    return out


if __name__ == "__main__":
    repo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    found = problems(repo)
    print("\n".join(found) if found else "archive ok")
    sys.exit(1 if found else 0)
