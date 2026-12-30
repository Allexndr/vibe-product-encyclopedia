"""Turn a Telegram Desktop export of Saved Messages into a local queue of topics and links.

The queue lives outside every repository. This script prints counts only, never message text.

  python3 telegram_import.py                 import the newest export found in ~/Downloads
  python3 telegram_import.py path/to/result.json
  python3 telegram_import.py --next 15       print the next queued items
  python3 telegram_import.py --done 12 15    mark items as processed
"""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

import privacy

INBOX = Path.home() / "Project" / "vibe-archive-inbox"

PRIVATE_WORDS = re.compile(
    r"(?i)\b(?:паспорт|удостоверени|иин\b|бин\b|парол|password|договор|суд\b|суда\b|иск\b|юрист|адвокат|"
    r"увол|зарплат|оклад|долг|реквизит|расписк|диагноз|анализ\w* крови|мама|папа|жена\b|муж\b)")
PRIVATE_HOSTS = re.compile(
    r"(?i)(^|\.)(docs\.google\.com|drive\.google\.com|meet\.google\.com|forms\.gle|zoom\.us|wa\.me|whatsapp\.com|"
    r"localhost|local|dropbox\.com|disk\.yandex\.\w+|icloud\.com|kaspi\.kz|hooks\.slack\.com|notion\.so|notion\.site)$")
SECRET_PARAMS = re.compile(
    r"(?i)(token|key|secret|sig|signature|passw|auth|session|credential|^code$|^email$|^phone$|^invite|^pass$)")
KEEP_PARAMS = {"v", "list", "id"}
PERSON_ENTITIES = {"mention_name", "phone", "email", "bank_card"}
TECH = re.compile(
    r"(?i)(агент|промпт|нейросет|оркестрац|харнес|harness|\bllm\b|\bmcp\b|\bskill|eval|claude|codex|cursor|"
    r"\bgpt\b|gemini|модел|репозитор|github|деплой|фреймворк|архитектур|вайбкод|vibe)")


def clean_url(url: str) -> str | None:
    if not re.match(r"(?i)^https?://", url):
        url = "https://" + url
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    if "." not in host or PRIVATE_HOSTS.search(host) or parts.username or re.match(r"^\d+(\.\d+){3}$", host):
        return None
    if host in ("t.me", "telegram.me") and re.match(r"^/(\+|joinchat|c/)", parts.path):
        return None
    query = parse_qsl(parts.query, keep_blank_values=True)
    if any(SECRET_PARAMS.search(k) for k, _ in query) or privacy.findings(unquote(url)):
        return None
    query = [(k, v) for k, v in query if k in KEEP_PARAMS]
    return urlunsplit(("https", parts.netloc, parts.path, urlencode(query), ""))


def message_text(m: dict) -> tuple[str, list[str]]:
    entities = m.get("text_entities") or []
    links = [e.get("href") or e.get("text", "") for e in entities if e.get("type") in ("link", "text_link")]
    raw = m.get("text", "")
    if isinstance(raw, list):
        raw = "".join(p if isinstance(p, str) else p.get("text", "") for p in raw)
    return raw, links


def extract(data: dict) -> tuple[list[dict], dict]:
    if data.get("type") != "saved_messages":
        raise ValueError("this export is not Saved Messages, nothing imported")
    items, stats = [], {"messages": 0, "private": 0, "offtopic": 0, "kept": 0}
    for m in data.get("messages", []):
        if m.get("type") != "message":
            continue
        stats["messages"] += 1
        text, links = message_text(m)
        note = text
        for link in links:
            note = note.replace(link, " ")
        note = " ".join(note.split())
        kinds = {e.get("type") for e in m.get("text_entities") or []}
        if privacy.findings(note) or PRIVATE_WORDS.search(note) or kinds & PERSON_ENTITIES:
            stats["private"] += 1
            continue
        urls = list(dict.fromkeys(u for u in map(clean_url, links) if u))
        if not urls and not TECH.search(note):
            stats["offtopic"] += 1
            continue
        # Sender and forward names are never copied.
        items.append({"id": m["id"], "date": str(m.get("date", ""))[:10], "links": urls, "note": note[:400]})
        stats["kept"] += 1
    return items, stats


def _read(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _write(path: Path, value) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(path, 0o600)


def save_queue(inbox: Path, items: list[dict]) -> int:
    queue = {i["id"]: i for i in _read(inbox / "queue.json", [])}
    queue.update({i["id"]: i for i in items})
    _write(inbox / "queue.json", sorted(queue.values(), key=lambda i: i["id"], reverse=True))
    return len(queue)


def mark_done(inbox: Path, ids: list[int]) -> None:
    _write(inbox / "done.json", sorted(set(_read(inbox / "done.json", [])) | set(ids)))


def next_items(inbox: Path, count: int) -> list[dict]:
    done = set(_read(inbox / "done.json", []))
    return [i for i in _read(inbox / "queue.json", []) if i["id"] not in done][:count]


def newest_export() -> Path | None:
    downloads = Path.home() / "Downloads"
    found = [p for pattern in ("ChatExport*/result.json", "*/ChatExport*/result.json")
             for p in downloads.glob(pattern)]
    for path in sorted(found, key=lambda p: p.stat().st_mtime, reverse=True):
        # A later export of another chat must not hide the Saved Messages one.
        if '"saved_messages"' in path.read_text(encoding="utf-8", errors="ignore")[:2000]:
            return path
    return None


def main(argv: list[str]) -> int:
    if argv[:1] == ["--next"]:
        print(json.dumps(next_items(INBOX, int(argv[1])), ensure_ascii=False, indent=1))
        return 0
    if argv[:1] == ["--done"]:
        mark_done(INBOX, [int(a) for a in argv[1:]])
        return 0
    path = Path(argv[0]) if argv else newest_export()
    if not path or not path.exists():
        print("no export found")
        return 2
    try:
        items, stats = extract(json.loads(path.read_text(encoding="utf-8")))
    except ValueError as error:
        print(error)
        return 1
    total = save_queue(INBOX, items)
    print(f"{stats}; queue: {total}, waiting: {len(next_items(INBOX, total))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
