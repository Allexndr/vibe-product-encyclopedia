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


    def test_review_findings_are_detected(self):
        glued = [f"ИИН {ID_NUMBER}.", f"iin={ID_NUMBER}", "411111" + "1111111111", "+7 916 " + "123-45-67",
                 "+1 415 " + "555 2671", "7701" + "1234567", "sk_" + "live_" + "a" * 24, "hf_" + "a" * 30,
                 "gl" + "pat-" + "a" * 20, "eyJ" + "a" * 20 + ".eyJ" + "b" * 20 + "." + "c" * 20]
        for text in glued:
            self.assertTrue(privacy.findings(text), text)

    def test_review_false_positives_are_clean(self):
        for text in ("https://example.org/task-decomposition-for-agents",
                     "https://example.org/risk-assessment-for-llm-agents",
                     "git" + "@github.com:org/repo.git", "icon" + "@2x.png",
                     "2023 2024 2025 2026", "200000000000 токенов"):
            self.assertEqual(privacy.findings(text), [], text)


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

    def test_injection_fails(self):
        for bad in (entry(title="x\n\n## Fake"), entry(summary="<img src=https://evil.example/p.png>"),
                    entry(sources=[{"label": "a](https://evil.example) [b", "url": "https://example.org/"}]),
                    entry(sources=[{"label": "a", "url": "https://example.org/) [c](javascript:x"}]),
                    entry(sources=[{"label": "a", "url": "https://"}]), entry(id="evals-first-set\n")):
            self.assertTrue(self.run_check([bad]), bad)

    def test_url_with_parentheses_is_encoded(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(Path(tmp), [entry(sources=[{"label": "W", "url": "https://example.org/a_(b)"}])])
            self.assertEqual(check.problems(Path(tmp)), [])
            self.assertIn("a_%28b%29", (Path(tmp) / "archive" / "evals.md").read_text())

    def test_orphan_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(Path(tmp), [entry()])
            (Path(tmp) / "archive" / "old.md").write_text("x")
            self.assertTrue(check.problems(Path(tmp)))

    def test_finder_file_does_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(Path(tmp), [entry()])
            (Path(tmp) / "archive" / ".DS_Store").write_bytes(b"\x00\xff\xfe")
            self.assertEqual(check.problems(Path(tmp)), [])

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

    def test_skips_more_private_links(self):
        urls = ["https://api.whatsapp.com/send?phone=" + "7701" + "1234567", "https://chat.whatsapp.com/AbCd",
                "https://example.org/?email=a%40b.org", "https://example.org/?access_token=x",
                "https://s3.example.org/f?X-Amz-Signature=x", "https://hooks.slack.com/services/T/B/x",
                "https://www.notion.so/My-page-abc", "https://docs.google.com./d/1", "http://[oops"]
        for url in urls:
            items, _ = tg.extract(export([message(1, "see ", [url])]))
            self.assertEqual(items, [], url)

    def test_drops_unknown_query_parameters(self):
        items, _ = tg.extract(export([message(1, "a ", ["https://youtube.com/watch?v=abc&ref_src=me"])]))
        self.assertEqual(items[0]["links"], ["https://youtube.com/watch?v=abc"])

    def test_skips_messages_that_mention_a_person(self):
        data = export([message(1, "agent evals ", ["https://example.org/a"])])
        data["messages"][0]["text_entities"].append({"type": "mention_name", "text": "Иван", "user_id": 5})
        items, stats = tg.extract(data)
        self.assertEqual((items, stats["private"]), ([], 1))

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
