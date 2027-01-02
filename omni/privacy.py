"""Shared privacy boundary for network requests and subprocesses."""
import os
import re
import urllib.request
from urllib.parse import urlsplit

HOSTS = {"gemini": "generativelanguage.googleapis.com",
         "claude": "api.anthropic.com", "grok": "api.x.ai", "openai": "api.openai.com"}

def offline(env=None):
    env = os.environ if env is None else env
    return env.get("OMNI_OFFLINE", "").strip().lower() in {"1", "true", "yes", "on"}

def child_env():
    # Avoid inheriting application credentials, Python hooks or arbitrary PATH.
    allowed = {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "USERPROFILE",
               "HOME", "LANG", "LC_ALL", "DISPLAY", "WAYLAND_DISPLAY",
               "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "TMP", "TEMP",
               "TMPDIR", "APPDATA", "LOCALAPPDATA"}
    return {k: v for k, v in os.environ.items() if k.upper() in allowed}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Provider redirect refused")

def request_json(req, provider, *, env=None, opener=None):
    import json
    if offline(env):
        raise PermissionError("Offline mode: network disabled")
    u = urlsplit(req.full_url)
    if (u.scheme != "https" or u.hostname != HOSTS.get(provider)
            or u.username or u.password or u.port not in (None, 443)):
        raise ValueError("Unexpected provider destination")
    # No automatic redirects, including same-origin; no ambient proxy settings.
    open_request = opener or urllib.request.build_opener(
        NoRedirect(), urllib.request.ProxyHandler({})).open
    with open_request(req, timeout=30) as response:
        data = response.read(4 * 1024 * 1024 + 1)
    if len(data) > 4 * 1024 * 1024:
        raise ValueError("Provider response too large")
    return json.loads(data)

def model_id(value):
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
        raise ValueError("Invalid model identifier")
    return value
