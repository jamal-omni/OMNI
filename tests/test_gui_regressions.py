"""Offline RC5 desktop regressions using synthetic data and isolated Tk widgets."""
import os
import sys
import time
import unittest
from unittest.mock import Mock, patch

try:
    import tkinter as tk
except ImportError:
    HAS_TK = False
else:
    HAS_TK = True
    from omni import gui


@unittest.skipUnless(HAS_TK, "Tk is optional for CLI builds")
class LocalCommands(unittest.TestCase):
    def test_plain_text_does_not_require_shell_quoting(self):
        assistant = Mock()
        assistant.handle.return_value = "saved"
        for command in ("note don't forget", "what's new?", 'note use a 12" ruler'):
            with self.subTest(command=command):
                self.assertEqual(gui.local_reply(command, assistant), "saved")
                assistant.handle.assert_called_with(command)

    def test_module_validation_and_empty_result(self):
        assistant = Mock()
        self.assertIn("Enter", gui.local_reply("  ", assistant))
        self.assertIn("too long", gui.local_reply("a" * 32001, assistant))
        self.assertIn("quoting", gui.local_reply('routine add "unfinished', assistant))
        with patch("omni.gui.run_module_command", return_value=0) as run:
            self.assertIn("No items", gui.local_reply('routine add "Test label"', assistant))
            run.assert_called_once_with(["routine", "add", "Test label"])
        assistant.handle.assert_not_called()

    def test_windows_paths_survive_module_parsing(self):
        path = r"C:\Desktop\sample.eml"
        with patch("omni.gui.run_module_command", return_value=0) as run:
            gui.local_reply("email triage " + path, Mock())
            run.assert_called_once_with(["email", "triage", path])

    def test_cloud_rejects_invalid_messages_or_wrong_provider(self):
        factory = Mock()
        with patch("omni.gui.offline", return_value=False):
            for invalid in ("", "x" * 32001):
                result = gui.cloud_reply("claude", invalid, consent=True, factory=factory)
                self.assertIn("32,000", result)
            factory.assert_not_called()
            factory.return_value.provider.name = "openai"
            reply = gui.cloud_reply("claude", "test", consent=True, factory=factory)
            self.assertIn("unavailable", reply)
            factory.return_value.provider.chat.assert_not_called()


@unittest.skipUnless(HAS_TK and sys.platform == "win32", "Windows desktop integration")
class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest("A Windows desktop session is unavailable") from error
        cls.root.withdraw()
        cls.root.overrideredirect(True)
        cls.root.attributes("-alpha", 0)
        cls.addClassCleanup(cls.root.destroy)

    def setUp(self):
        environment = patch.dict(os.environ, {"OMNI_OFFLINE": "0"}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.listen = Mock(return_value="Omni, time")
        self.speaker = Mock(return_value=False)
        self.assistant = Mock()
        self.assistant.handle.return_value = "local result"
        self.root.tk.call("tk", "scaling", 96 / 72)
        self.addCleanup(self.clean_widgets)
        self.app = self.make_app()

    def make_app(self):
        return gui.Desktop(self.root, assistant=self.assistant, listen=self.listen,
                           speaker=self.speaker)

    def clean_widgets(self):
        self.root.withdraw()
        for timer in self.root.tk.call("after", "info"):
            self.root.after_cancel(timer)
        for child in self.root.winfo_children():
            child.destroy()

    def idle(self):
        deadline = time.monotonic() + 4
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(.005)
        self.assertFalse(self.app.busy)
        self.assertEqual(str(self.app.combo.cget("state")), "readonly")
        self.assertTrue(all(b.cget("state") == "normal" for b in self.app.controls))

    def transcript(self):
        return self.app.transcript.get("1.0", "end-1c")

    def test_compact_window_preserves_actions_at_higher_dpi(self):
        for dpi in (96, 120, 144, 192):
            with self.subTest(dpi=dpi):
                self.clean_widgets()
                self.root.tk.call("tk", "scaling", dpi / 72)
                self.app = self.make_app()
                self.root.geometry("820x600+0+0")
                self.root.deiconify()
                self.root.update()
                for widget in (*self.app.controls, self.app.combo, self.app.compose):
                    self.assertTrue(widget.winfo_ismapped(), str(widget))
                    if isinstance(widget, tk.Button):
                        self.assertGreaterEqual(widget.winfo_width(), widget.winfo_reqwidth(),
                                                widget.cget("text"))
                self.assertGreater(self.app.transcript.winfo_height(), 40)

    def test_local_validation_keeps_draft_out_of_history(self):
        for command in ("x" * 80 + ("\n" + "x" * 80) * 400, 'routine add "unfinished'):
            with self.subTest(command=command[:12]):
                self.app.fill(command)
                self.app.send.invoke()
                self.idle()
                self.assertEqual(len(self.app.text()), len(command))
                self.assertNotIn(command[:40], self.transcript())
                self.assistant.handle.assert_not_called()

    def test_quick_actions_and_clear_do_not_consume_draft(self):
        self.listen.assert_not_called()
        self.app.fill("unsent")
        self.app.quick["time"].invoke()
        self.assertFalse(self.app.start("reply", self.listen, "busy"))
        self.app.send_local()
        self.app.clear()
        self.assertIn("time", self.transcript())
        self.idle()
        self.assertEqual(self.app.last_reply, "local result")
        self.app.clear()
        self.assertEqual(self.transcript(), "")
        self.assertEqual(self.app.last_reply, "")
        self.assertEqual(self.app.text(), "unsent")
        self.app.send.invoke()
        self.idle()
        self.assistant.handle.assert_called_with("unsent")
        self.assertEqual(self.app.text(), "")

    def test_voice_only_previews_and_worker_errors_are_private(self):
        self.app.record.invoke()
        self.idle()
        self.listen.assert_called_once_with(timeout=5, phrase_time_limit=8,
                                            backend="local", allow_cloud=False)
        self.assertEqual(self.app.text(), "time")
        self.listen.return_value = "Omni, system info"
        self.app.record.invoke()
        self.idle()
        self.assertIn("draft preserved", self.transcript())
        self.listen.side_effect = RuntimeError("private detail")
        self.app.record.invoke()
        self.idle()
        self.assertEqual(self.app.text(), "time")
        self.assertIn("could not complete", self.transcript())
        self.assertNotIn("private detail", self.transcript())
        self.assistant.handle.assert_not_called()
        self.app.speak_last()
        self.idle()
        self.speaker.assert_called_once()
        self.assertIn("No local speech", self.transcript())

    def test_provider_setup_replacement_and_forgetting(self):
        self.app.provider.set("claude")
        with patch("omni.gui.messagebox.askyesnocancel", return_value=True) as choice, \
                patch("omni.gui.simpledialog.askstring", return_value="fake-session") as key, \
                patch("omni.gui.messagebox.showwarning") as warning:
            self.app.plugin_setup()
            self.assertEqual(key.call_args.kwargs["show"], "*")
            self.assertEqual(self.app.session_keys, {"claude": "fake-session"})
            self.assertIn("Key available", self.app.plugin_status.get())
            for invalid in ("", "two words", "x" * 4096, "not-ascii-è", "a\x00b"):
                key.return_value = invalid
                self.app.plugin_setup()
                self.assertEqual(self.app.session_keys, {"claude": "fake-session"})
            self.assertEqual(warning.call_count, 5)
            choice.return_value = False
            self.app.plugin_setup()
            self.assertEqual(self.app.session_keys, {})
            self.assertIn("Setup needed", self.app.plugin_status.get())
            self.assertNotIn("fake-session", self.transcript())

    def test_cloud_consent_is_per_request_and_preserves_draft(self):
        self.app.fill("synthetic draft")
        self.app.provider.set("claude")
        self.app.session_keys["claude"] = "fake-test"
        with patch("omni.gui.messagebox.askyesno", side_effect=[True, False]) as ask, \
                patch("omni.providers.request_json", return_value={
                    "content": [{"type": "text", "text": "open calculator"}]}) as request:
            self.app.cloud_button.invoke()
            self.idle()
            self.assertIn("api.anthropic.com", ask.call_args.args[1])
            self.assertEqual(self.app.last_reply, "open calculator")
            self.app.cloud_button.invoke()
            self.assertEqual(ask.call_count, 2)
            request.assert_called_once()
            self.assistant.handle.assert_not_called()
            self.assertEqual(self.app.text(), "synthetic draft")
            self.assertNotIn("fake-test", self.transcript())

    def test_offline_and_bad_configuration_never_send(self):
        self.app.fill("private")
        with patch("omni.gui.messagebox.askyesno") as ask, \
                patch("omni.gui.messagebox.showinfo") as hint, \
                patch("omni.providers.request_json") as request:
            with patch.dict(os.environ, {"OMNI_OFFLINE": "1"}):
                self.app.refresh_plugin()
                self.app.plugin_setup()
                self.app.send_cloud()
                self.assertIn("Offline", self.app.plugin_status.get())
                hint.assert_called_once()
            with patch("omni.gui.get_provider", side_effect=ValueError("synthetic")):
                self.app.refresh_plugin()
                self.app.send_cloud()
                self.assertIn("Invalid configuration", self.app.plugin_status.get())
            self.assertEqual(self.app.text(), "private")
            self.app.fill(("x" * 80 + "\n") * 400)
            self.app.send_cloud()
            self.assertIn("too long", self.transcript())
            ask.assert_not_called()
            request.assert_not_called()

    def test_email_path_is_passed_directly_after_confirmation(self):
        path = r"C:\Synthetic files\draft.eml"
        with patch("omni.gui.messagebox.askyesno", side_effect=[False, True]), \
                patch("omni.gui.filedialog.askopenfilename", return_value=path) as pick, \
                patch("omni.gui.local_words", return_value="synthetic result") as dispatch:
            self.app.pick_email()
            pick.assert_not_called()
            self.app.pick_email()
            self.idle()
            dispatch.assert_called_once_with(["email", "triage", path], self.assistant)
            self.assertEqual(self.app.last_reply, "synthetic result")
            self.assertNotIn(path, self.transcript())

    def test_close_respects_cancellation_then_forgets_keys(self):
        self.app.busy = True
        self.app.session_keys["claude"] = "fake"
        with patch("omni.gui.messagebox.askyesno", side_effect=[False, True]), \
                patch.object(self.root, "destroy") as destroy:
            self.app.close()
            destroy.assert_not_called()
            self.app.close()
            destroy.assert_called_once()
        self.assertFalse(self.app.session_keys)
