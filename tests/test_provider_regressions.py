"""Offline tests of provider adapters, consent boundaries and metadata."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request

from omni.assistant import Omni
from omni.log import log_event
from omni.privacy import HOSTS, model_id, request_json
from omni.providers import PLUGINS, get_provider


def reply(name, text):
    if name == "gemini":
        return {"candidates": [{"content": {"parts": [{"text": text}]}}]}
    if name == "claude":
        return {"content": [{"type": "text", "text": text}]}
    return {"choices": [{"message": {"content": text}}]}


class ProviderTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        http = patch("omni.providers.request_json")
        self.http = http.start()
        self.addCleanup(http.stop)

    def test_local_commands_ignore_invalid_cloud_settings_without_consent(self):
        for name, (_, _, _, model) in PLUGINS.items():
            with self.subTest(name=name), patch.dict(
                os.environ, {"OMNI_PROVIDER": name, model: "bad configuration"}
            ):
                assistant = Omni()
                self.assertEqual(assistant.provider.name, "local")
                self.assertTrue(assistant.handle("time"))
                self.assertFalse(assistant.allow_cloud)
        self.http.assert_not_called()

    def test_unusable_session_or_environment_credentials_never_reach_transport(self):
        for name, (_, env, _, _) in PLUGINS.items():
            for key in ("  ", "two words", "invalid\x01", "x" * 4096):
                with self.subTest(provider=name, size=len(key)), patch.dict(os.environ, {env:key}):
                    for provider in (get_provider(name), get_provider(name, credential=key)):
                        self.assertFalse(provider.available())
                        self.assertIn("No API key", provider.chat("test"))
        self.http.assert_not_called()

    def test_temporary_credential_overrides_environment_only_for_selected_provider(self):
        for name, (_, env, _, model) in PLUGINS.items():
            with self.subTest(name=name), patch.dict(
                os.environ, {env:"environment-value", model:"test-model"}
            ):
                self.http.reset_mock()
                self.http.return_value = reply(name, "ok")
                app = Omni(name, allow_cloud=True, credential="session-value")
                self.assertEqual(app.handle("print a rainbow"), "ok")
                self.http.assert_called_once()
                request, recipient = self.http.call_args.args
                self.assertEqual(recipient, name)
                self.assertEqual(request.host, HOSTS[name])
                self.assertEqual(request.get_method(), "POST")
                headers = dict(request.header_items())
                if name == "gemini":
                    self.assertEqual(headers["X-goog-api-key"], "session-value")
                    self.assertIn("test-model:generateContent", request.full_url)
                else:
                    self.assertEqual(json.loads(request.data)["model"], "test-model")
                    if name == "claude":
                        self.assertEqual(headers["X-api-key"], "session-value")
                    else:
                        self.assertEqual(headers["Authorization"], "Bearer session-value")
                self.assertNotIn(b"session-value", request.data)
                self.assertNotIn("session-value", request.full_url)
                self.assertEqual(get_provider(name).key, "environment-value")

    def test_malformed_reply_returns_safe_text_for_all_adapters(self):
        for name in PLUGINS:
            for text in (None, {"field":"metadata"}, ["unexpected"], "  "):
                with self.subTest(provider=name, malformed=type(text).__name__):
                    self.http.return_value = reply(name, text)
                    result = get_provider(name, credential="synthetic").chat("question")
                    self.assertIsInstance(result, str)
                    self.assertIn("Request failed", result)
                    self.assertNotIn("metadata", result)

    def test_gemini_returns_all_visible_text_and_skips_internal_parts(self):
        parts = [{"thought":True, "text":"hidden"}, {"text":"First "},
                 {"functionCall":{"name":"ignore"}}, {"text":"answer"}]
        self.http.return_value = {"candidates":[{"content":{"parts":parts}}]}
        self.assertEqual(get_provider("gemini", credential="synthetic").chat("test"), "First answer")

    def test_no_cloud_retries_or_exception_detail_in_output(self):
        self.http.side_effect = TimeoutError("sensitive error")
        for name in PLUGINS:
            with self.subTest(provider=name):
                self.http.reset_mock()
                result = Omni(name, allow_cloud=True, credential="fake").handle("finance news")
                self.assertIn("Request failed", result)
                self.assertNotIn("sensitive", result)
                self.assertEqual(self.http.call_args.args[1], name)
                self.http.assert_called_once()

    def test_offline_blocks_already_configured_adapters(self):
        for name in PLUGINS:
            with self.subTest(provider=name):
                app = Omni(name, allow_cloud=True, credential="fake")
                with patch.dict(os.environ, {"OMNI_OFFLINE":"On"}):
                    self.assertIn("blocked", app.handle("question"))
        self.http.assert_not_called()

    def test_local_tools_and_limit_checks_do_not_send_prompts(self):
        app = Omni("openai", allow_cloud=True, credential="fake")
        app.tools.run = Mock(return_value="done")
        cases = {"open calculator":"open_app", "note draft":"note", "notes":"note",
                 "remind me tomorrow":"reminder", "search books":"web_search"}
        for text, tool in cases.items():
            self.assertEqual(app.handle(text), "done")
            self.assertEqual(app.tools.run.call_args.args[0], tool)
        self.assertIn("open_app", app.handle("help tools"))
        self.assertIn("Enter", app.handle(" "))
        self.assertIn("too long", app.handle("z" * 32001))
        self.http.assert_not_called()


class PrivacyTests(unittest.TestCase):
    def test_json_limits_checked_at_transport_boundary(self):
        request = Request("https://api.x.ai/v1/chat/completions")
        opener = Mock(return_value=io.BytesIO(b'{"ok":true}'))
        self.assertEqual(request_json(request, "grok", opener=opener, env={}), {"ok":True})
        opener.assert_called_once_with(request, timeout=30)
        opener.return_value = io.BytesIO(b"x" * (4 * 1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "too large"):
            request_json(request, "grok", opener=opener, env={})

    def test_model_names_are_bounded_identifiers(self):
        self.assertEqual(model_id("model-A_2.1"), "model-A_2.1")
        for bad in ("", "bad name", "x" * 121):
            with self.assertRaisesRegex(ValueError, "Invalid model"):
                model_id(bad)

    def test_cloud_destinations_are_provider_specific_and_consent_can_be_revoked(self):
        opener = Mock()
        request = Request("https://api.x.ai/v1/chat/completions")
        with self.assertRaisesRegex(PermissionError, "Offline mode"):
            request_json(request, "grok", env={"OMNI_OFFLINE": "yes"}, opener=opener)
        with self.assertRaisesRegex(ValueError, "Unexpected provider"):
            request_json(request, "openai", env={}, opener=opener)
        opener.assert_not_called()

    def test_metadata_write_failure_does_not_break_a_local_command(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(
            os.environ, {"OMNI_LOG_METADATA":"1"}, clear=True
        ), patch.object(Path, "home", return_value=Path(folder)):
            with patch("omni.log.os.open", side_effect=PermissionError("test")) as write:
                self.assertIn("local", Omni().handle("hello"))
                write.assert_called_once()
            with patch.object(Path, "is_symlink", return_value=True), patch("omni.log.os.open") as write:
                self.assertIsNone(log_event("command_completed"))
                write.assert_not_called()

    def test_metadata_disabled_by_default_and_bounded_when_enabled(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            with patch.object(Path, "home", return_value=Path(folder)):
                self.assertIsNone(log_event("command_completed"))
                path = Path(folder) / ".omni" / "activity-v2.jsonl"
                self.assertFalse(path.exists())
                with patch.dict(os.environ, {"OMNI_LOG_METADATA":"1"}):
                    self.assertIsNone(log_event("module_completed", capability="unknown"))
                    Omni().handle("private prompt")
                    self.assertEqual(set(json.loads(path.read_text())), {"event","id","time","capability"})
                    self.assertNotIn("private prompt", path.read_text())
                    path.write_bytes(b" " * (1024 * 1024 + 1))
                    self.assertIsNone(log_event("command_completed"))
                    self.assertEqual(path.stat().st_size, 1024 * 1024 + 1)
