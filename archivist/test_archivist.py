"""Tests for the archive tools. Run: python3 -m unittest discover -s archivist"""
import json
import tempfile
import unittest
from pathlib import Path

import build
import check
import privacy
import telegram_import as tg

# Fake values are glued from parts so that this file passes its own privacy scan.
PHONE = "+7 70" + "1 123 45 67"
EMAIL = "someone" + "@example.org"
ID_NUMBER = "900101" + "300123"
TOKEN = "gh" + "p_" + "a" * 36


def entry(**over):
    base = {
        "id": "evals-first-set",
        "date": "2026-12-30",
        "title": "Начинать evals с реальных ошибок",
        "summary": "Собери 20 случаев, где агент ошибся, и проверяй на них каждое изменение.",
        "how": "Заведи файл с этими случаями.",
        "status": "current",
        "sources": [{"label": "Docs", "url": "https://example.org/evals"}],
    }
    base.update(over)
    return base


def make_repo(root: Path, entries):
    (root / "archive" / "branches").mkdir(parents=True)
    branch = {"slug": "evals", "title": "Evals", "about": "Проверки качества.", "entries": entries}
    (root / "archive" / "branches" / "evals.json").write_text(json.dumps(branch, ensure_ascii=False))
    build.build(root)


class PrivacyTests(unittest.TestCase):
    def test_detects_personal_data_and_secrets(self):
        for text in (PHONE, EMAIL, f"ИИН: {ID_NUMBER}", TOKEN, "KZ" + "12345S" + "0" * 12):
            self.assertTrue(privacy.findings(text), text)

    def test_ordinary_tech_text_is_clean(self):
        text = "Версия 2026.12, 350000 звёзд, https://github.com/a/b и порт 8080. Обсудить поиск."
        self.assertEqual(privacy.findings(text), [])


class CheckTests(unittest.TestCase):
    def run_check(self, entries):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(Path(tmp), entries)
            return check.problems(Path(tmp))

    def test_valid_archive_passes(self):
        self.assertEqual(self.run_check([entry()]), [])

    def test_empty_branch_passes(self):
        self.assertEqual(self.run_check([]), [])

    def test_entry_without_source_fails(self):
        self.assertTrue(self.run_check([entry(sources=[])]))

    def test_duplicate_id_fails(self):
        self.assertTrue(self.run_check([entry(), entry()]))

    def test_personal_data_fails(self):
        self.assertTrue(self.run_check([entry(summary=f"Звонить {PHONE}")]))

    def test_stale_index_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(Path(tmp), [entry()])
            (Path(tmp) / "archive" / "index.json").write_text("{}")
            self.assertTrue(check.problems(Path(tmp)))


def export(messages, kind="saved_messages"):
    return {"name": "x", "type": kind, "id": 1, "messages": messages}


def message(mid, text, links=(), **over):
    entities = [{"type": "plain", "text": text}] + [{"type": "link", "text": u} for u in links]
    base = {"id": mid, "type": "message", "date": "2026-12-29T08:00:00", "text": text,
            "text_entities": entities}
    base.update(over)
    return base


class ImportTests(unittest.TestCase):
    def test_keeps_public_link_and_strips_tracking(self):
        items, _ = tg.extract(export([message(1, "Полезно ", ["https://github.com/a/b?utm_source=x"])]))
        self.assertEqual(items[0]["links"], ["https://github.com/a/b"])

    def test_skips_whole_message_with_personal_data(self):
        data = export([message(1, f"Юрист {PHONE} ", ["https://example.org/a"])])
        items, stats = tg.extract(data)
        self.assertEqual(items, [])
        self.assertEqual(stats["private"], 1)

    def test_skips_private_links(self):
        urls = ["https://docs.google.com/document/d/abc", "https://t.me/+abcdef",
                "https://example.org/f?token=abc", "http://localhost:3000/x"]
        items, _ = tg.extract(export([message(1, "see ", urls)]))
        self.assertEqual(items, [])

    def test_never_keeps_sender_names(self):
        data = export([message(1, "agent evals ", ["https://example.org/a"], forwarded_from="Иван П")])
        items, _ = tg.extract(data)
        self.assertNotIn("Иван", json.dumps(items, ensure_ascii=False))

    def test_text_note_is_kept_only_when_technical(self):
        items, _ = tg.extract(export([message(1, "Изучить оркестрацию агентов и evals"),
                                      message(2, "купить молоко")]))
        self.assertEqual([i["id"] for i in items], [1])

    def test_refuses_other_chats(self):
        with self.assertRaises(ValueError):
            tg.extract(export([], kind="private_group"))

    def test_queue_does_not_repeat_done_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            items, _ = tg.extract(export([message(1, "a ", ["https://example.org/a"]),
                                          message(2, "b ", ["https://example.org/b"])]))
            tg.save_queue(Path(tmp), items)
            tg.mark_done(Path(tmp), [1])
            tg.save_queue(Path(tmp), items)
            self.assertEqual([i["id"] for i in tg.next_items(Path(tmp), 10)], [2])


if __name__ == "__main__":
    unittest.main()
