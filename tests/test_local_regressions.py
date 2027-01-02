"""Offline regression tests for local feature data, using synthetic stores only."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from omni import storage
from omni.modules import email_routines as mail
from omni.modules import finance_watchlist as finance
from omni.modules import game_assistant as game
from omni.modules import social_analytics as social


class LocalStorageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "local.json"

    def test_bad_stores_never_become_empty_on_next_add(self):
        adders = (
            lambda: mail.RoutineStore(self.path).add(mail.Routine("new", "hourly")),
            lambda: finance.Watchlist(self.path).add("ABC"),
            lambda: game.GameAssistant(self.path).add_note("new"),
        )
        for add in adders:
            with self.subTest(add=add):
                original = '{"unrecognized": ["preserve me"]}'
                self.path.write_text(original)
                with self.assertRaises(ValueError):
                    add()
                self.assertEqual(self.path.read_text(), original)

    def test_bad_collection_rows_report_invalid_data(self):
        for data, load in (
            ({"routines": [None]}, lambda: mail.RoutineStore(self.path).load()),
            ({"items": ["not a row"]}, lambda: finance.Watchlist(self.path)),
            ({"items": [{"symbol": "ABC", "alerts": True}]}, lambda: finance.Watchlist(self.path)),
            ({"items": [{"symbol": "ABC", "alerts": {}}]}, lambda: finance.Watchlist(self.path)),
            ({"timers": [None]}, lambda: game.GameAssistant(self.path)),
            ({"timers": "wrong"}, lambda: game.GameAssistant(self.path)),
            ({"timers": [{"id": "bad"}]}, lambda: game.GameAssistant(self.path)),
        ):
            with self.subTest(data=data):
                storage.write_json(self.path, data)
                with self.assertRaises(ValueError):
                    load()

    def test_invalid_routine_state_cannot_accidentally_enable_it(self):
        for invalid in ({"enabled": "false"}, {"last_run": "not a date"},
                        {"steps": "wrong"}, {"name": None}):
            row = {"name": "notice", "schedule": "hourly", **invalid}
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                mail.Routine.from_dict(row)

    def test_legacy_list_forms_and_store_roundtrip(self):
        storage.write_json(self.path, [{"symbol": "abc"}])
        self.assertEqual(finance.Watchlist(self.path).get("ABC")["alerts"], [])
        storage.write_json(self.path, [{"name": "notice", "schedule": "hourly"}])
        routines = mail.load_routines(self.path)
        mail.save_routines(routines, self.path)
        self.assertEqual(mail.load_routines(self.path), routines)
        self.assertFalse(mail.RoutineStore(self.path).mark_run("not present"))

    def test_size_limit_and_failed_atomic_replace_preserve_original(self):
        storage.write_json(self.path, {"old": True})
        with patch.object(storage, "LIMIT", 2):
            with self.assertRaises(ValueError):
                storage.read_json(self.path)
            with self.assertRaises(ValueError):
                storage.write_json(self.path, {"new": True})
        with patch.object(storage.os, "replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                storage.write_json(self.path, {"new": True})
        self.assertEqual(storage.read_json(self.path), {"old": True})
        self.assertEqual(list(self.path.parent.glob(".omni-*")), [])

    def test_watchlist_alerts_are_independent_snapshots(self):
        watch = finance.Watchlist(self.path)
        item = watch.add("ABC", alerts=[{"type": "above", "threshold": 4}])
        item["alerts"][0]["threshold"] = 999
        self.assertEqual(len(watch.check_alerts({"ABC": 5})), 1)

    def test_watchlist_failed_update_is_rolled_back(self):
        watch = finance.Watchlist(self.path)
        watch.add("ABC", note="saved")
        with self.assertRaises(ValueError):
            watch.update("ABC", note="unsaved", alerts=[{"type": "bad"}])
        self.assertEqual(watch.get("ABC")["note"], "saved")
        with patch.object(finance, "write_json", side_effect=OSError("disk")):
            for change in (lambda: watch.add("DEF"), lambda: watch.remove("ABC"),
                           lambda: watch.update("ABC", note="changed")):
                with self.assertRaises(OSError):
                    change()
                self.assertEqual(watch.list(), finance.Watchlist(self.path).list())

    def test_game_failed_write_is_not_applied_by_later_save(self):
        assistant = game.GameAssistant(self.path)
        with patch.object(game, "write_json", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                assistant.add_note("unsaved")
        assistant.add_note("good")
        self.assertEqual([n["note"] for n in assistant.list_notes()], ["good"])

    def test_game_session_data_are_independent_snapshots(self):
        assistant = game.GameAssistant(self.path)
        rewards = {"points": 4}
        session = assistant.log_session("session", rewards=rewards, tags=["before"])
        rewards["points"] = 90
        session["tags"].append("outside")
        assistant.list_sessions()[0]["tags"].append("outside")
        note = assistant.add_note("test", tags=["saved"])
        note["tags"].clear()
        self.assertEqual(assistant.list_sessions()[0]["rewards"], {"points": 4})
        self.assertEqual(assistant.list_sessions()[0]["tags"], ["before"])
        self.assertEqual(assistant.list_notes()[0]["tags"], ["saved"])

    def test_timer_iso_and_delete_operations(self):
        assistant = game.GameAssistant(self.path)
        when = datetime(2030, 1, 2, tzinfo=timezone.utc)
        a = assistant.add_timer("morning", due_at=when)
        b = assistant.add_timer("evening", due_at="2030-01-02T23:00:00Z")
        self.assertEqual(assistant.due_timers(when.timestamp()), [a])
        self.assertTrue(assistant.remove_timer(b["id"]))
        self.assertFalse(assistant.remove_timer(b["id"]))
        self.assertFalse(assistant.complete_timer("missing"))
        task = assistant.add_task("daily", 1, 1)
        self.assertEqual(assistant.list_tasks(), [task])
        self.assertTrue(assistant.remove_task(task["id"]))
        self.assertFalse(assistant.remove_task(task["id"]))
        with self.assertRaises(ValueError):
            assistant.add_timer("bad", due_at="no date")

    def test_game_reload_clears_stale_collections(self):
        assistant = game.GameAssistant(self.path)
        empty = assistant.load()
        empty["notes"].append({"note": "new"})
        self.assertEqual(empty["timers"], [])
        assistant.add_note("old")
        storage.write_json(self.path, {"timers": []})
        self.assertEqual(assistant.load()["notes"], [])


class EmailAndScheduleTests(unittest.TestCase):
    def test_interval_with_offset_timestamp_and_local_clock(self):
        now = datetime(2031, 1, 2, 10)
        recorded = (now - timedelta(minutes=30)).astimezone(timezone.utc)
        routine = mail.Routine("run", "hourly", last_run=recorded.isoformat())
        self.assertFalse(mail.is_due(routine, now))
        self.assertEqual(mail.next_run(routine, now), now + timedelta(minutes=30))

    def test_missed_intervals_keep_original_cadence(self):
        routine = mail.Routine("run", "hourly", last_run="2031-01-02T08:00:00")
        now = datetime(2031, 1, 2, 10, 15)
        self.assertEqual(mail.next_run(routine, now), now.replace(hour=11, minute=0))
        self.assertIsNone(mail.next_run(mail.Routine("off", "hourly", enabled=False), now))
        with self.assertRaises(ValueError):
            mail.parse_schedule("every 0 minutes")

    def test_bare_utf8_bytes_are_decoded(self):
        raw = "Please review café."
        self.assertEqual(mail.parse_email(raw.encode()).body, raw)

    def test_html_only_body_is_plain_text(self):
        raw = ("Content-Type: text/html; charset=utf-8\n\n"
               "<style>urgent</style><p>Please review</p>")
        self.assertEqual(mail.parse_email(raw).body, "Please review")
        self.assertEqual(mail.triage(raw), "action")

    def test_quoted_names_are_not_split_at_commas(self):
        parsed = mail.parse_email('To: "Doe, Alex" <a@example.test>, b@example.test\n\nHello')
        self.assertEqual(len(parsed.recipients), 2)
        self.assertIn("Doe, Alex", parsed.recipients[0])

    def test_bulk_email_header_and_explicit_approval_denial(self):
        msg = "From: post@example.test\nList-Unsubscribe: <mailto:leave@example.test>\n\nHi"
        self.assertEqual(mail.triage(msg), "newsletter")
        config = {"host": "smtp.example.test", "from": "test@example.test"}
        with patch.object(mail.smtplib, "SMTP") as sender:
            declined = mail.send(mail.build_draft_reply(msg), lambda _: False, config)
            self.assertEqual(declined["status"], "blocked")
            self.assertEqual(mail.send(mail.build_draft_reply(msg), lambda _: True)["status"], "blocked")
            sender.assert_not_called()


class ImportTests(unittest.TestCase):
    def test_empty_channel_envelopes_are_empty(self):
        for key in ("channels", "platforms"):
            self.assertEqual(social.parse_json(json.dumps({key: []})), [])

    def test_invalid_import_rows_are_rejected_consistently(self):
        for text in ('[null]', '{"channels":"bad"}', '{"posts":[false]}',
                     '{"views":-1}', '{"followers":true}', '{"views":"Infinity"}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                social.parse_json(text)

    def test_csv_ignores_unlabelled_excess_columns(self):
        self.assertEqual(social.parse_csv("platform,views\n,,extra\n"), [])

    def test_local_json_import_and_ranking(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "channels.JSON"
            path.write_text('{"platform":"Test","posts":[{"views":"2k","likes":12}]}',
                            encoding="utf-8-sig")
            channel, = social.import_metrics(path)
            self.assertEqual(channel.to_dict()["posts"], 1)
            self.assertEqual(social.engagement_rate(channel.post_list[0]), 0.6)
            self.assertEqual(social.best_posts([{"views": 20}], by="views")[0].views, 20)

    def test_numeric_limits_reject_booleans_and_overflows(self):
        for value in (True, 10 ** 500, float("inf"), "not a number"):
            with self.assertRaises(ValueError):
                finance.validate_alert({"type": "above", "threshold": value})
            with self.assertRaises(ValueError):
                game.optimize_tasks([], value)

    def test_empty_and_invalid_alert_rules(self):
        with self.assertRaises(ValueError):
            finance.validate_alert(None)
        with self.assertRaises(ValueError):
            finance.validate_alert({"type": "pct_change", "threshold": 0})
        self.assertEqual(finance.check_alerts(
            [{"symbol": "ABC", "alerts": [{"type": "pct_change", "threshold": 10}]}],
            {"ABC": 30}), [])
        self.assertIn("ABC", finance.build_grok_prompt(["ABC"]))
        self.assertTrue(finance.position_risk_note("ABC", 1, 1, 2)["warnings"])
