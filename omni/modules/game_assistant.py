"""OMNI generic game assistant: timers, reward planning, session notes.

Planning/notes only. No anti-cheat evasion, no bypassing game rules,
and no spending without explicit user approval. Stdlib only.
"""
from __future__ import annotations
from omni.storage import read_json, rows_for, write_json
from copy import deepcopy

import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

DEFAULT_PATH = Path.home() / ".omni" / "game_assistant.json"

# Safety constants — coordinators/UIs should surface these verbatim.
NO_ANTI_CHEAT_EVASION = True
NO_RULE_BYPASS = True
NO_SPENDING_WITHOUT_APPROVAL = True
SCREEN_UNDERSTANDING_REQUIRES_APPROVAL = True
SAFETY_RULES = (
    "Never evade anti-cheat or bypass game rules, rate limits, or bans.",
    "Never spend in-game or real currency/items without explicit approval.",
    "Screen understanding runs only after explicit approval for that use.",
    "Planning and reminders only; the user plays and decides.",
)
_BLOCKED_TERMS = ("anti-cheat", "anticheat", "bypass", "evade", "exploit",
                  "cheat", "bot farm", "macro farm")
_SPEND_TERMS = ("spend", "buy", "purchase", "pay", "checkout")


def _num(value: Any, name: str, *, positive: bool = False,
         nonnegative: bool = False) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a number")
    try:
        n = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must be a number") from None
    if n != n or n in (float("inf"), float("-inf")):
        raise ValueError(f"{name} must be finite")
    if positive and n <= 0:
        raise ValueError(f"{name} must be > 0")
    if nonnegative and n < 0:
        raise ValueError(f"{name} must be >= 0")
    return n


def _text(value: Any, name: str) -> str:
    s = str(value or "").strip()
    if not s:
        raise ValueError(f"{name} is required")
    return s


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def _parse_when(value: Any) -> float:
    """Epoch seconds from a number, datetime, or ISO-8601 string."""
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    if isinstance(value, (int, float)):
        return _num(value, "due_at", positive=True)
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"invalid due_at: {value!r}") from None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp()


def optimize_tasks(tasks: Iterable[Mapping[str, Any]],
                   available_minutes: float) -> dict:
    """Pure greedy knapsack-lite: rank by reward/minute, fit what fits.

    Tasks: {"name", "reward", "minutes", optional "repeatable"}.
    Repeatable tasks may be taken multiple times while time remains.
    Greedy is fast and explainable, not guaranteed optimal.
    """
    budget = _num(available_minutes, "available_minutes", nonnegative=True)
    cleaned = []
    for t in tasks:
        reward = _num(t.get("reward"), "reward", nonnegative=True)
        minutes = _num(t.get("minutes"), "minutes", positive=True)
        cleaned.append({"name": _text(t.get("name"), "task name"),
                        "reward": reward, "minutes": minutes,
                        "repeatable": bool(t.get("repeatable", False)),
                        "value_per_minute": round(reward / minutes, 6)})
    ranked = sorted(cleaned, key=lambda t: (-t["value_per_minute"],
                                            -t["reward"], t["minutes"],
                                            t["name"]))
    selected, remaining = [], budget
    for task in ranked:
        copies = 0
        while task["minutes"] <= remaining and copies < 1000:
            selected.append(dict(task))
            remaining -= task["minutes"]
            copies += 1
            if not task["repeatable"]:
                break
    total_reward = sum(t["reward"] for t in selected)
    total_minutes = budget - remaining
    return {"selected": selected, "ranked": ranked,
            "available_minutes": budget, "total_minutes": total_minutes,
            "remaining_minutes": remaining, "total_reward": total_reward,
            "value_per_minute": (round(total_reward / total_minutes, 6)
                                 if total_minutes else 0.0)}


def check_action(action: str, approval: bool = False) -> dict:
    """Gate an intended action against the safety constants."""
    text = _text(action, "action").lower()
    if any(term in text for term in _BLOCKED_TERMS):
        return {"allowed": False, "status": "blocked",
                "reason": "Anti-cheat evasion / rule bypass is never allowed."}
    if any(term in text for term in _SPEND_TERMS) and approval is not True:
        return {"allowed": False, "status": "blocked",
                "reason": "Spending requires explicit user approval."}
    return {"allowed": True, "status": "allowed",
            "reason": "Within planning/assistance safety rules."}


def screen_understanding_hook(approval: bool = False,
                              purpose: str = "") -> dict:
    """Stub hook: blocked unless approval is exactly True.

    Even when approved this captures nothing — a coordinator must wire
    an approved capture/vision step and re-check approval at run time.
    """
    if approval is not True:
        return {"status": "blocked", "allowed": False,
                "reason": "Screen understanding requires explicit approval.",
                "purpose": str(purpose)}
    return {"status": "approved_stub", "allowed": True, "captured": False,
            "purpose": str(purpose),
            "reason": "Approved, but no capture performed by this stub."}


class GameAssistant:
    """JSON store for timers, reward tasks, sessions, and notes."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DEFAULT_PATH
        self._data: dict[str, list] = {"timers": [], "tasks": [],
                                       "sessions": [], "notes": []}
        self.load()

    # -- persistence -------------------------------------------------
    def load(self) -> dict:
        raw = read_json(self.path) if self.path.exists() else {k: [] for k in self._data}
        if not isinstance(raw, dict) or not raw.keys() & self._data.keys():
            raise ValueError("Invalid game store")
        data = {k: rows_for(raw, k) if k in raw else [] for k in self._data}
        for timer in data["timers"]:
            _num(timer.get("due_ts"), "due_ts")
            if not isinstance(timer.get("done", False), bool):
                raise ValueError("Invalid timer status")
        self._data = data
        return self._copy()

    def save(self) -> None:
        write_json(self.path, self._data)

    def _copy(self) -> dict:
        return deepcopy(self._data)

    def _commit(self, key, rows):
        data = {**self._data, key: rows}
        write_json(self.path, data)
        self._data = data

    def _remove(self, key, item_id):
        kept = [row for row in self._data[key] if row.get("id") != item_id]
        if len(kept) == len(self._data[key]):
            return False
        self._commit(key, kept)
        return True

    # -- timers --------------------------------------------------------
    def add_timer(self, name: str, minutes: float | None = None,
                  due_at: Any = None, note: str = "",
                  now: float | None = None) -> dict:
        created = _num(now, "now", positive=True) if now is not None else time.time()
        if (minutes is None) == (due_at is None):
            raise ValueError("give exactly one of minutes or due_at")
        due = (created + _num(minutes, "minutes", positive=True) * 60
               if minutes is not None else _parse_when(due_at))
        timer = {"id": uuid.uuid4().hex[:8], "name": _text(name, "timer name"),
                 "note": str(note), "created_at": _iso(created),
                 "due_at": _iso(due), "due_ts": due, "done": False}
        self._commit("timers", [*self._data["timers"], timer])
        return dict(timer)

    def list_timers(self, include_done: bool = False) -> list[dict]:
        return [dict(t) for t in self._data["timers"]
                if include_done or not t.get("done")]

    def due_timers(self, now: float | None = None) -> list[dict]:
        at = _num(now, "now", positive=True) if now is not None else time.time()
        return [dict(t) for t in self._data["timers"]
                if not t.get("done") and float(t.get("due_ts", 0)) <= at]

    def complete_timer(self, timer_id: str) -> bool:
        timers = self._data["timers"]
        for index, t in enumerate(timers):
            if t.get("id") == timer_id and not t.get("done"):
                self._commit("timers", [*timers[:index], {**t, "done": True}, *timers[index+1:]])
                return True
        return False

    def remove_timer(self, timer_id: str) -> bool:
        return self._remove("timers", timer_id)

    # -- reward planner -------------------------------------------------
    def add_task(self, name: str, reward: float, minutes: float,
                 note: str = "", repeatable: bool = False) -> dict:
        task = {"id": uuid.uuid4().hex[:8], "name": _text(name, "task name"),
                "reward": _num(reward, "reward", nonnegative=True),
                "minutes": _num(minutes, "minutes", positive=True),
                "note": str(note), "repeatable": bool(repeatable)}
        task["value_per_minute"] = round(task["reward"] / task["minutes"], 6)
        self._commit("tasks", [*self._data["tasks"], task])
        return dict(task)

    def list_tasks(self) -> list[dict]:
        return [dict(t) for t in self._data["tasks"]]

    def remove_task(self, task_id: str) -> bool:
        return self._remove("tasks", task_id)

    def plan_session(self, available_minutes: float,
                     tasks: Iterable[Mapping[str, Any]] | None = None) -> dict:
        return optimize_tasks(
            self._data["tasks"] if tasks is None else tasks, available_minutes)

    # -- session log / learning notes -----------------------------------
    def log_session(self, summary: str, minutes: float | None = None,
                    rewards: Any = None, learnings: str = "",
                    tags: Iterable[str] | None = None,
                    now: float | None = None) -> dict:
        at = _num(now, "now", positive=True) if now is not None else time.time()
        entry = {"id": uuid.uuid4().hex[:8], "at": _iso(at),
                 "summary": _text(summary, "summary"),
                 "minutes": (_num(minutes, "minutes", nonnegative=True)
                             if minutes is not None else None),
                 "rewards": deepcopy(rewards), "learnings": str(learnings),
                 "tags": [str(t) for t in tags or []]}
        self._commit("sessions", [*self._data["sessions"], entry])
        return deepcopy(entry)

    def list_sessions(self, limit: int | None = None) -> list[dict]:
        rows = deepcopy(self._data["sessions"])
        return rows[-limit:] if limit else rows

    def add_note(self, note: str,
                 tags: Iterable[str] | None = None) -> dict:
        entry = {"id": uuid.uuid4().hex[:8], "at": _iso(time.time()),
                 "note": _text(note, "note"),
                 "tags": [str(t) for t in tags or []]}
        self._commit("notes", [*self._data["notes"], entry])
        return deepcopy(entry)

    # Learning-note aliases (same store).
    add_learning_note = add_note

    def list_notes(self, limit: int | None = None) -> list[dict]:
        rows = deepcopy(self._data["notes"])
        return rows[-limit:] if limit else rows

    list_learning_notes = list_notes

    # -- safety / screen hook -------------------------------------------
    def request_screen_understanding(self, approval: bool = False,
                                     purpose: str = "") -> dict:
        return screen_understanding_hook(approval=approval, purpose=purpose)

    check_action = staticmethod(check_action)


__all__ = ["DEFAULT_PATH", "SAFETY_RULES", "NO_ANTI_CHEAT_EVASION",
           "NO_RULE_BYPASS", "NO_SPENDING_WITHOUT_APPROVAL",
           "SCREEN_UNDERSTANDING_REQUIRES_APPROVAL", "GameAssistant",
           "optimize_tasks", "check_action", "screen_understanding_hook"]
