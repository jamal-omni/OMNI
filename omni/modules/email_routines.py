"""Email triage, draft replies, and local routines for OMNI.

Stdlib-only and offline-testable. Nothing here sends mail by default:
``send()`` is blocked unless called with ``a trusted per-message approval callback`` *and* an SMTP
``config`` dict supplied by the caller (credentials are never stored here).
"""
from __future__ import annotations
from omni.storage import read_json, rows_for, write_json

import json
import os
import re
import smtplib
import ssl
from types import MappingProxyType
from ..privacy import offline
from dataclasses import asdict, dataclass, field
from datetime import datetime, time, timedelta
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser, Parser
from email.utils import parseaddr
from pathlib import Path

CATEGORIES = ("urgent", "action", "info", "newsletter")

_KEYWORDS = {
    "urgent": ("urgent", "asap", "immediately", "critical", "emergency",
               "overdue", "expires today", "deadline today", "time-sensitive",
               "time sensitive", "right away"),
    "action": ("action required", "please review", "please reply",
               "please confirm", "please approve", "please sign",
               "please submit", "please respond", "follow up", "follow-up",
               "to-do", "todo", "approval needed", "your approval",
               "task assigned", "waiting for your", "rsvp"),
    "newsletter": ("unsubscribe", "newsletter", "weekly digest", "digest",
                   "promotion", "% off", "sale ends", "view in browser",
                   "manage preferences", "you are receiving this"),
}


@dataclass
class ParsedEmail:
    sender: str = ""
    recipients: list = field(default_factory=list)
    subject: str = ""
    date: str = ""
    body: str = ""
    headers: dict = field(default_factory=dict)

    @property
    def sender_name(self) -> str:
        return parseaddr(self.sender)[0] or parseaddr(self.sender)[1]

    @property
    def sender_address(self) -> str:
        return parseaddr(self.sender)[1]


@dataclass
class DraftReply:
    to: str
    subject: str
    body: str
    in_reply_to: str = ""


def _html_text(text):
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def _body_of(msg) -> str:
    if msg.is_multipart():
        plain, html = [], []
        for part in msg.walk():
            if part.get_content_maintype() != "text":
                continue
            try:
                text = part.get_content()
            except Exception:
                payload = part.get_payload(decode=True) or b""
                text = payload.decode("utf-8", "replace")
            (plain if part.get_content_subtype() == "plain" else html).append(text)
        if plain:
            return "\n".join(plain).strip()
        return _html_text("\n".join(html))
    try:
        text = str(msg.get_content()).strip()
    except Exception:
        payload = msg.get_payload(decode=True)
        text = (payload.decode("utf-8", "replace") if payload else str(msg.get_payload() or "")).strip()
    return _html_text(text) if msg.get_content_type() == "text/html" else text


def parse_email(raw) -> ParsedEmail:
    """Parse an .eml string/bytes (or bare text) into a ParsedEmail."""
    if isinstance(raw, bytes):
        msg = BytesParser(policy=policy.default).parsebytes(raw)
    else:
        msg = Parser(policy=policy.default).parsestr(str(raw))
    headers = {k.lower(): str(v) for k, v in msg.items()}
    if not headers:  # bare text, no header block
        text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
        return ParsedEmail(body=text.strip())
    recipients = [str(a) for h in msg.get_all("to", []) for a in h.addresses]
    return ParsedEmail(sender=headers.get("from", ""), recipients=recipients,
                       subject=headers.get("subject", ""),
                       date=headers.get("date", ""), body=_body_of(msg),
                       headers=headers)


def _hits(text: str, words) -> list:
    return [w for w in words
            if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", text)]


def triage_detail(email) -> dict:
    """Return {'category': ..., 'reasons': [...]}. Accepts ParsedEmail or raw."""
    e = email if isinstance(email, ParsedEmail) else parse_email(email)
    text = f"{e.subject}\n{e.body}".lower()
    found = {cat: _hits(text, words) for cat, words in _KEYWORDS.items()}
    if "list-unsubscribe" in e.headers and not found["newsletter"]:
        found["newsletter"] = ["list-unsubscribe header"]
    # Priority: urgent beats everything; a bulk/newsletter mail is not an
    # action item even if it says "please review our offers".
    for cat in ("urgent", "newsletter", "action"):
        if found[cat]:
            return {"category": cat, "reasons": found[cat]}
    return {"category": "info", "reasons": []}


def triage(email) -> str:
    """Classify as one of CATEGORIES: urgent / action / info / newsletter."""
    return triage_detail(email)["category"]


def summarize(email, max_chars: int = 240, max_sentences: int = 2) -> str:
    """Extractive summary: first substantive sentences of the body."""
    e = email if isinstance(email, ParsedEmail) else parse_email(email)
    lines = [ln.strip() for ln in e.body.splitlines()
             if ln.strip() and not ln.strip().startswith((">", "--"))]
    text = re.sub(r"\s+", " ", " ".join(lines)).strip()
    text = re.sub(r"^(hi|hello|dear|hey)\b[^.!?]{0,40}[,.!]\s*", "", text,
                  flags=re.I)
    if not text:
        return e.subject.strip()
    sentences = re.split(r"(?<=[.!?])\s+", text)
    summary = " ".join(sentences[:max(1, max_sentences)]).strip()
    if len(summary) > max_chars:
        summary = summary[:max_chars].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return summary


def extract_action_items(email) -> list:
    """Sentences that look like requests/tasks (heuristic, offline)."""
    e = email if isinstance(email, ParsedEmail) else parse_email(email)
    text = re.sub(r"\s+", " ", e.body)
    cues = ("please", "action required", "deadline", "by tomorrow",
            "follow up", "confirm", "approve", "submit", "review")
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text)
            if any(c in s.lower() for c in cues)][:10]


_TONES = {
    "polite": ("Thank you for your email.", "Kind regards"),
    "brief": ("Thanks for the update.", "Regards"),
    "formal": ("Thank you for your correspondence.", "Yours faithfully"),
}


def build_draft_reply(email, note: str = None, tone: str = "polite",
                      sender_name: str = None) -> DraftReply:
    """Build (never send) a reply draft. ``note`` is the user's own words."""
    e = email if isinstance(email, ParsedEmail) else parse_email(email)
    subject = e.subject.strip() or "(no subject)"
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"
    opening, closing = _TONES.get(tone, _TONES["polite"])
    name = (e.sender_name or "").split("@")[0].strip()
    greeting = f"Hello {name}," if name else "Hello,"
    middle = (note or "").strip() or "[Add your reply here.]"
    sign = f"{closing},\n{sender_name}" if sender_name else closing
    body = f"{greeting}\n\n{opening}\n\n{middle}\n\n{sign}\n"
    return DraftReply(to=e.sender_address or e.sender, subject=subject,
                      body=body, in_reply_to=e.headers.get("message-id", ""))


def send(draft: DraftReply, approval=None, config: dict = None) -> dict:
    """Send only after trusted UI approval of an exact immutable preview."""
    if offline() or not callable(approval):
        return {"status":"blocked","reason":"Trusted per-message approval callback required; offline mode blocks SMTP"}
    if not config or not config.get("host") or not config.get("from"):
        return {"status":"blocked","reason":"SMTP host and from required"}
    config=dict(config)
    if config.get("use_tls",True) is not True:
        return {"status":"blocked","reason":"Authenticated TLS is mandatory"}
    try:
        msg=EmailMessage()
        msg["From"],msg["To"],msg["Subject"]=config["from"],draft.to,draft.subject
        if draft.in_reply_to: msg["In-Reply-To"]=draft.in_reply_to
        msg.set_content(draft.body)
        preview=MappingProxyType({"from":str(msg["From"]),"to":str(msg["To"]),
                                 "subject":str(msg["Subject"]),"body":msg.get_content(),
                                 "in_reply_to":str(msg.get("In-Reply-To","")),
                                 "host":str(config["host"]),"port":int(config.get("port",587))})
        if approval(preview) is not True:
            return {"status":"blocked","reason":"Message not approved"}
        if offline(): return {"status":"blocked","reason":"Offline mode"}
        factory=config.get("smtp_factory") or smtplib.SMTP
        with factory(preview["host"],preview["port"],timeout=30) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if config.get("username"):
                smtp.login(config["username"],config.get("password",""))
            refused=smtp.send_message(msg)
            if refused: return {"status":"partial","reason":"One or more recipients refused"}
        return {"status":"sent","to":preview["to"],"subject":preview["subject"]}
    except Exception:
        return {"status":"failed","reason":"SMTP or approval failed; details withheld for privacy"}


send_email = send  # alias; same approval gate


# --- Routines ---------------------------------------------------------------

@dataclass
class Routine:
    name: str
    schedule: str  # e.g. "daily 09:00", "weekdays 08:30", "weekly mon 10:00",
    #                "hourly", "every 30 minutes", "every 2 hours", "09:00"
    steps: list = field(default_factory=list)
    enabled: bool = True
    last_run: str = None  # ISO datetime of last completed run

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("routine name must not be empty")
        if not str(self.schedule).strip():
            raise ValueError("routine schedule must not be empty")
        if not isinstance(self.steps, (list, tuple)) or not isinstance(self.enabled, bool):
            raise ValueError("Invalid routine steps or enabled flag")
        if self.last_run is not None:
            _parse_iso(self.last_run)
        self.steps = [str(s) for s in self.steps]
        parse_schedule(self.schedule)  # validate early

    @classmethod
    def from_dict(cls, data: dict) -> "Routine":
        return cls(name=data.get("name"), schedule=data.get("schedule"),
                   steps=data.get("steps", []),
                   enabled=data.get("enabled", True),
                   last_run=data.get("last_run"))

    def to_dict(self) -> dict:
        return asdict(self)


_DAYS = {d: i for i, d in enumerate(
    ("mon", "tue", "wed", "thu", "fri", "sat", "sun"))}
_DAYS.update({d: i for i, d in enumerate(
    ("monday", "tuesday", "wednesday", "thursday", "friday",
     "saturday", "sunday"))})


def parse_schedule(schedule: str) -> dict:
    """Parse a schedule string; raise ValueError on anything unsupported."""
    s = re.sub(r"\s+", " ", str(schedule).strip().lower())
    m = re.fullmatch(r"every (\d+) (minute|minutes|hour|hours)", s)
    if m:
        n = int(m.group(1))
        if n <= 0:
            raise ValueError(f"invalid schedule: {schedule!r}")
        return {"kind": "interval",
                "minutes": n * (60 if m.group(2).startswith("hour") else 1)}
    if s == "hourly":
        return {"kind": "interval", "minutes": 60}
    m = re.fullmatch(r"(?:(daily|weekdays|weekends|weekly (\w+)) )?(\d{1,2}):(\d{2})", s)
    if m:
        hh, mm = int(m.group(3)), int(m.group(4))
        if hh > 23 or mm > 59:
            raise ValueError(f"invalid time in schedule: {schedule!r}")
        kind = (m.group(1) or "daily").split()[0]
        day = _DAYS.get(m.group(2)) if m.group(2) else None
        if kind == "weekly" and day is None:
            raise ValueError(f"invalid weekday in schedule: {schedule!r}")
        return {"kind": kind, "time": time(hh, mm), "weekday": day}
    raise ValueError(f"unsupported schedule: {schedule!r} (try 'daily 09:00', "
                     "'weekdays 08:30', 'weekly mon 10:00', 'every 30 minutes')")


def _day_matches(spec: dict, day) -> bool:
    wd = day.weekday()
    return {"daily": True, "weekdays": wd < 5, "weekends": wd >= 5,
            "weekly": wd == spec["weekday"]}[spec["kind"]]


def next_run(routine: Routine, now: datetime = None):
    """Next scheduled datetime strictly after ``now`` (None if disabled)."""
    if not routine.enabled:
        return None
    now = now or datetime.now()
    spec = parse_schedule(routine.schedule)
    if spec["kind"] == "interval":
        base = _parse_iso(routine.last_run, now) or now
        interval = timedelta(minutes=spec["minutes"])
        periods = max(1, (now - base) // interval + 1)
        return base + periods * interval
    for offset in range(8):
        day = (now + timedelta(days=offset)).date()
        cand = datetime.combine(day, spec["time"], tzinfo=now.tzinfo)
        if cand > now and _day_matches(spec, day):
            return cand
    return None  # unreachable for valid specs


def _parse_iso(value, now=None):
    """Naive timestamps represent local wall time, as written by mark_run."""
    if value is None:
        return None
    last = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if now is not None and (last.tzinfo is None) != (now.tzinfo is None):
        if now.tzinfo is None:
            return last.astimezone().replace(tzinfo=None)
        return last.astimezone(now.tzinfo)
    return last


def is_due(routine: Routine, now: datetime = None) -> bool:
    """True if the latest scheduled time has passed since the last run."""
    if not routine.enabled:
        return False
    now = now or datetime.now()
    spec = parse_schedule(routine.schedule)
    last = _parse_iso(routine.last_run, now)
    if spec["kind"] == "interval":
        return last is None or (now - last) >= timedelta(minutes=spec["minutes"])
    for offset in range(8):  # most recent scheduled slot <= now
        day = (now - timedelta(days=offset)).date()
        cand = datetime.combine(day, spec["time"], tzinfo=now.tzinfo)
        if cand <= now and _day_matches(spec, day):
            return last is None or last < cand
    return False


def due_routines(routines, now: datetime = None) -> list:
    return [r for r in routines if is_due(r, now)]


def default_store_path() -> Path:
    return Path.home() / ".omni" / "routines.json"


class RoutineStore:
    """Local JSON store for routines (default ~/.omni/routines.json)."""

    def __init__(self, path=None):
        self.path = Path(path) if path else default_store_path()

    def load(self) -> list:
        if not self.path.exists():
            return []
        data = read_json(self.path)
        rows = rows_for(data, "routines")
        return [Routine.from_dict(r) for r in rows]

    def save(self, routines) -> None:
        write_json(self.path, {"routines": [r.to_dict() for r in routines]})  # atomic on same filesystem

    def add(self, routine: Routine) -> Routine:
        routines = [r for r in self.load() if r.name != routine.name]
        routines.append(routine)
        self.save(routines)
        return routine

    def get(self, name: str):
        return next((r for r in self.load() if r.name == name), None)

    def remove(self, name: str) -> bool:
        routines = self.load()
        kept = [r for r in routines if r.name != name]
        if len(kept) == len(routines):
            return False
        self.save(kept)
        return True

    def due(self, now: datetime = None) -> list:
        return due_routines(self.load(), now)

    def mark_run(self, name: str, when: datetime = None) -> bool:
        routines, hit = self.load(), False
        for r in routines:
            if r.name == name:
                r.last_run = (when or datetime.now()).isoformat(timespec="seconds")
                hit = True
        if hit:
            self.save(routines)
        return hit


def load_routines(path=None) -> list:
    return RoutineStore(path).load()


def save_routines(routines, path=None) -> None:
    RoutineStore(path).save(routines)
