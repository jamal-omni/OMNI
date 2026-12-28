import tempfile, unittest
from datetime import datetime
from pathlib import Path
from omni.modules.email_routines import (
    Routine, RoutineStore, build_draft_reply, due_routines,
    extract_action_items, is_due, next_run, parse_email, parse_schedule,
    send, summarize, triage, triage_detail)

URGENT = ("From: Boss <boss@example.com>\nTo: me@example.com\n"
          "Subject: URGENT: server down\n\nPlease fix this immediately.\n")
ACTION = ("From: Sara <sara@example.com>\nSubject: Report\n\n"
          "Hello team,\nPlease review the report and confirm by Friday. "
          "The figures are attached for reference.\n")
NEWS = ("From: News <news@example.com>\nSubject: Weekly digest\n"
        "List-Unsubscribe: <https://example.com/unsub>\n\n"
        "Top stories this week. Unsubscribe anytime.\n")
INFO = ("From: a@example.com\nSubject: FYI\n\n"
        "The office will be closed on Monday for maintenance work.\n")

class TestParseTriage(unittest.TestCase):
    def test_parse_headers_body(self):
        e = parse_email(URGENT)
        self.assertEqual(e.sender_address, "boss@example.com")
        self.assertEqual(e.sender_name, "Boss")
        self.assertEqual(e.recipients, ["me@example.com"])
        self.assertIn("immediately", e.body)
    def test_parse_bytes_and_bare_text(self):
        self.assertEqual(parse_email(URGENT.encode()).subject,
                         "URGENT: server down")
        self.assertEqual(parse_email("just some text").body, "just some text")
    def test_multipart_prefers_plain(self):
        raw = ("From: a@example.com\nSubject: Hi\nMIME-Version: 1.0\n"
               'Content-Type: multipart/alternative; boundary="B"\n\n'
               "--B\nContent-Type: text/plain\n\nplain body\n"
               "--B\nContent-Type: text/html\n\n<p>html body</p>\n--B--\n")
        self.assertEqual(parse_email(raw).body, "plain body")
    def test_triage_categories(self):
        self.assertEqual(triage(URGENT), "urgent")
        self.assertEqual(triage(ACTION), "action")
        self.assertEqual(triage(NEWS), "newsletter")
        self.assertEqual(triage(INFO), "info")
    def test_triage_reasons_and_urgent_wins(self):
        d = triage_detail(NEWS.replace("Weekly digest", "Urgent digest"))
        self.assertEqual(d["category"], "urgent"); self.assertTrue(d["reasons"])
    def test_summarize(self):
        s = summarize(ACTION)
        self.assertIn("Please review", s); self.assertNotIn("Hello team", s)
        self.assertLessEqual(len(summarize(INFO, max_chars=20)), 21)
    def test_action_items(self):
        self.assertTrue(any("review" in i for i in extract_action_items(ACTION)))

class TestDraftAndSend(unittest.TestCase):
    def test_draft_reply(self):
        d = build_draft_reply(ACTION, note="I will review it today.",
                              sender_name="Alex")
        self.assertEqual(d.to, "sara@example.com")
        self.assertEqual(d.subject, "Re: Report")
        self.assertIn("I will review it today.", d.body)
        self.assertIn("Alex", d.body)
        self.assertEqual(build_draft_reply(
            "From: a@b.c\nSubject: Re: Hi\n\nx\n").subject, "Re: Hi")
    def test_send_blocked_without_approval_or_config(self):
        d = build_draft_reply(ACTION)
        self.assertEqual(send(d)["status"], "blocked")
        self.assertEqual(send(d, approval=True)["status"], "blocked")
        self.assertEqual(send(d, config={"host": "h", "from": "f"})["status"],
                         "blocked")
    def test_send_with_approval_and_fake_smtp(self):
        sent = []
        class FakeSMTP:
            def __init__(self, host, port, timeout=None): pass
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def starttls(self, context):
                import ssl
                assert context.verify_mode == ssl.CERT_REQUIRED
                assert context.check_hostname
            def login(self, u, p): pass
            def send_message(self, msg): sent.append(msg)
        cfg = {"host": "smtp.example.com", "from": "me@example.com",
               "smtp_factory": FakeSMTP}
        r = send(build_draft_reply(ACTION), approval=lambda preview: preview["to"]=="sara@example.com", config=cfg)
        self.assertEqual(r["status"], "sent"); self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["To"], "sara@example.com")

class TestRoutines(unittest.TestCase):
    def test_schedule_validation(self):
        self.assertEqual(parse_schedule("every 2 hours")["minutes"], 120)
        for bad in ("", "whenever", "daily 25:00", "weekly funday 09:00"):
            with self.assertRaises(ValueError): parse_schedule(bad)
        with self.assertRaises(ValueError): Routine("", "daily 09:00")
    def test_is_due_daily(self):
        r = Routine("inbox", "daily 09:00", ["triage email"])
        self.assertTrue(is_due(r, datetime(2026, 12, 28, 10, 0)))
        # Never run: yesterday's missed slot already makes it due.
        self.assertTrue(is_due(r, datetime(2026, 12, 28, 8, 0)))
        r.last_run = "2026-12-28T09:05:00"
        self.assertFalse(is_due(r, datetime(2026, 12, 28, 10, 0)))
        self.assertTrue(is_due(r, datetime(2026, 12, 29, 9, 1)))
    def test_is_due_weekdays_weekly_interval_disabled(self):
        mon = datetime(2026, 12, 28, 10, 0)  # Monday
        self.assertEqual(mon.weekday(), 0)
        self.assertTrue(is_due(Routine("a", "weekdays 09:00"), mon))
        sat = datetime(2027, 1, 2, 10, 0)
        r = Routine("a", "weekdays 09:00", last_run="2027-01-01T09:05:00")
        self.assertFalse(is_due(r, sat))
        self.assertTrue(is_due(Routine("b", "weekly mon 09:00"), mon))
        iv = Routine("c", "every 30 minutes", last_run="2026-12-28T09:00:00")
        self.assertTrue(is_due(iv, datetime(2026, 12, 28, 9, 31)))
        self.assertFalse(is_due(iv, datetime(2026, 12, 28, 9, 29)))
        self.assertFalse(is_due(Routine("d", "daily 09:00", enabled=False), mon))
    def test_next_run_and_due_list(self):
        r = Routine("inbox", "daily 09:00")
        self.assertEqual(next_run(r, datetime(2026, 12, 28, 10, 0)),
                         datetime(2026, 12, 29, 9, 0))
        self.assertEqual([x.name for x in due_routines(
            [r], datetime(2026, 12, 28, 10, 0))], ["inbox"])
    def test_store_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            store = RoutineStore(Path(td) / "routines.json")
            self.assertEqual(store.load(), [])
            store.add(Routine("morning", "weekdays 08:30",
                              ["triage email", "summarise"]))
            store.add(Routine("morning", "daily 08:00", ["triage"]))  # replace
            self.assertEqual(len(store.load()), 1)
            self.assertEqual(store.get("morning").schedule, "daily 08:00")
            self.assertTrue(store.mark_run("morning",
                                           datetime(2026, 12, 28, 8, 1)))
            self.assertFalse(store.due(datetime(2026, 12, 28, 9, 0)))
            self.assertTrue(store.remove("morning"))
            self.assertFalse(store.remove("morning"))

if __name__ == "__main__":
    unittest.main()
