"""End-to-end local commands and interactive routing, with synthetic storage."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from omni.__main__ import main
from omni.assistant import Omni
from omni.modules import cli


class CommandTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        env = patch.dict(os.environ, {"HOME": folder.name, "USERPROFILE": folder.name,
                                      "OMNI_OFFLINE": "1"}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        for module in ("finance_watchlist", "game_assistant"):
            store = patch("omni.modules." + module + ".DEFAULT_PATH", self.root / (module + ".json"))
            store.start()
            self.addCleanup(store.stop)

    def run_cli(self, *args, lines=()):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), patch("builtins.input", side_effect=[*lines, EOFError()]):
            try:
                code = main(list(args))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_notes_are_private_to_an_assistant_session(self):
        a, b = Omni(), Omni()
        a.handle("note synthetic example")
        self.assertIn("synthetic example", a.handle("notes"))
        self.assertNotIn("synthetic example", b.handle("notes"))

    def test_interactive_quoted_and_windows_paths(self):
        for line in [r'email triage "C:\demo data\mail.eml"', r"email triage 'C:\demo data\mail.eml'"]:
            self.assertEqual(cli.parse_module_command(line), ["email", "triage", r"C:\demo data\mail.eml"])
        self.assertEqual(cli.parse_module_command("note don't forget"), [])
        self.assertEqual(cli.parse_module_command("   "), [])
        with self.assertRaises(ValueError):
            cli.parse_module_command('routine add "unfinished')

    def test_topic_prompts_remain_plain_text(self):
        for line in ("finance what's next", "social what's trending?", "finance what's a dividend?"):
            with self.subTest(line=line):
                self.assertEqual(cli.parse_module_command(line), [])

    def test_interactive_round_trip(self):
        code, out, err = self.run_cli("--cli", lines=[
            "note don't forget", "notes", 'routine add "Daily demo" "daily 09:15" "review items"',
            "routine list", "routine due", 'routine add "unfinished', "time", "quit"])
        self.assertEqual(code, 0)
        self.assertIn("don't forget", out)
        self.assertIn("Daily demo | daily 09:15 | review items", out)
        self.assertEqual(out.count("Invalid command quoting"), 1)
        self.assertEqual(err, "")

    def test_invalid_model_has_safe_error(self):
        with patch.dict(os.environ, {"OMNI_OFFLINE":"0", "OMNI_OPENAI_MODEL":"bad model"}):
            code, _, err = self.run_cli("--provider", "openai", "--allow-cloud", "hello")
        self.assertEqual(code, 2)
        self.assertIn("model", err.lower())
        self.assertNotIn("bad model", err)
        self.assertNotIn("Traceback", err)

    def test_invalid_module_calls_report_failure(self):
        for args in [("finance","remove","ABCD"), ("finance","add"), ("game","timer","test"),
                     ("routine","add"), ("email","triage"), ("finance","check","XX=nan"),
                     ("finance","check","XX=inf"), ("finance","check","=1"), ("finance","check","oops")]:
            with self.subTest(args=args):
                code, out, err = self.run_cli(*args)
                self.assertEqual(code, 2)
                self.assertTrue(err)
                self.assertNotIn("Removed", out)
                self.assertNotIn("[OMNI local]", out)

    def test_uppercase_file_suffix_keeps_metrics_local(self):
        path = self.root / "Synthetic Metrics.JSON"
        path.write_text("[]", encoding="utf-8")
        with patch.dict(os.environ, {"OMNI_OFFLINE":"0"}), patch("omni.assistant.Omni._brain") as brain:
            code, _, _ = self.run_cli("--provider", "openai", "--allow-cloud", "social", str(path))
        brain.assert_not_called()
        self.assertEqual(code, 0)

    def test_module_journeys(self):
        mail = self.root / "example message.eml"
        mail.write_bytes(b"From: QA <qa@example.test>\nSubject: Review\n\nPlease review this sample.")
        for args, expected in [
                (["email","triage",str(mail)], "Category:"),
                (["finance","add","AAPL"], "Watching AAPL"),
                (["finance","list"], "AAPL"),
                (["finance","check","AAPL=22"], "[]"),
                (["finance","remove","AAPL"], "Removed AAPL"),
                (["game","timer","example","2"], "Timer set"),
                (["game","timers"], "example"),
                (["game","task","practice","5","2"], "Task saved"),
                (["game","plan","10"], "practice"),
                (["stream"], "live transport disabled"),
                (["system","info"], "Python")]:
            with self.subTest(args=args):
                code, out, err = self.run_cli(*args)
                self.assertEqual(code, 0, err)
                self.assertIn(expected, out)

    def test_mistyped_local_arguments_stay_local(self):
        with patch.dict(os.environ, {"OMNI_OFFLINE":"0"}), patch("omni.assistant.Omni._brain") as brain:
            for args in [("finance", "check"), ("finance","ADD"), ("social", "my", "data.CSV")]:
                with self.subTest(args=args):
                    code, _, err = self.run_cli("--provider", "openai", "--allow-cloud", *args)
                    self.assertEqual(code, 2)
                    self.assertIn("Usage", err)
            brain.assert_not_called()
        self.assertEqual(self.run_cli("finance", "ADD", "AAPL")[0], 0)

    def test_speech_result_is_reported(self):
        with patch("omni.voice.speak", return_value=False) as speak:
            code, _, err = self.run_cli("say","test")
            speak.assert_called_once_with("test")
            self.assertNotEqual(code, 0)
            self.assertTrue(err)

    def test_voice_consent_and_self_tests(self):
        with patch("omni.voice.voice_loop") as loop:
            self.assertEqual(self.run_cli("--voice","--stt","gemini")[0], 2)
            loop.assert_not_called()
            self.assertEqual(self.run_cli("--voice")[0], 0)
            loop.assert_called_once()
        with patch("omni.voice.native_self_test", return_value=0) as check:
            self.assertEqual(self.run_cli("--self-test")[0], 0)
            check.assert_called_once_with(None)
        self.assertEqual(self.run_cli("--self-test-wav","example.wav")[0], 2)
        self.assertEqual(self.run_cli("--gui","--voice")[0], 2)
        self.assertEqual(self.run_cli("--cli")[0], 0)

    def test_version_and_frozen_launch(self):
        self.assertIn("0.1.1-rc.5", self.run_cli("--version")[1])
        with patch.dict(sys.modules, {"omni.gui": unittest.mock.Mock()}):
            fake = sys.modules["omni.gui"]
            fake.main.return_value = 0
            with patch.object(sys, "frozen", True, create=True), patch.object(sys, "platform", "win32"):
                self.assertEqual(self.run_cli()[0], 0)
            fake.main.assert_called_once_with()
