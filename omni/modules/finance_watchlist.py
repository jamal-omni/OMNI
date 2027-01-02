"""OMNI finance watchlist: local CRUD, alerts, and analysis prompts.

Analysis only. This module never places trades, never guarantees
predictions, and is not financial advice. Stdlib only, no network.
"""
from __future__ import annotations
from omni.storage import read_json, rows_for, write_json
from copy import deepcopy

import os
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

DEFAULT_PATH = Path.home() / ".omni" / "watchlist.json"
DISCLAIMER = (
    "Analysis only: no guaranteed predictions, no auto-trading, "
    "and not financial advice. Verify data and decide yourself."
)
_SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-_=^]{0,19}$")
ALERT_TYPES = ("above", "below", "pct_change")


def _symbol(value: Any) -> str:
    s = str(value or "").strip().upper()
    if not _SYMBOL_RE.match(s):
        raise ValueError(f"invalid symbol: {value!r}")
    return s


def _num(value: Any, name: str, *, positive: bool = False) -> float:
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
    return n


def validate_alert(alert: Mapping[str, Any]) -> dict:
    """Return a normalized alert rule or raise ValueError."""
    if not isinstance(alert, Mapping):
        raise ValueError("alert must be a dict")
    kind = str(alert.get("type", "")).strip().lower()
    if kind not in ALERT_TYPES:
        raise ValueError(f"alert type must be one of {ALERT_TYPES}")
    out: dict[str, Any] = {
        "type": kind,
        "threshold": _num(alert.get("threshold"), "threshold",
                           positive=(kind != "pct_change")),
    }
    if kind == "pct_change":
        if out["threshold"] == 0:
            raise ValueError("pct_change threshold must be non-zero")
        if alert.get("reference") is not None:
            out["reference"] = _num(alert["reference"], "reference", positive=True)
    return out


def _price_entry(raw: Any) -> tuple[float, float | None, float | None]:
    """(price, reference/prev_close, change_pct) from float or dict."""
    if isinstance(raw, Mapping):
        price = _num(raw.get("price"), "price", positive=True)
        ref = raw.get("reference", raw.get("prev_close"))
        pct = raw.get("change_pct", raw.get("pct_change"))
        return (price,
                _num(ref, "reference", positive=True) if ref is not None else None,
                _num(pct, "change_pct") if pct is not None else None)
    return _num(raw, "price", positive=True), None, None


def check_alerts(items: Iterable[Mapping[str, Any]],
                 prices: Mapping[str, Any]) -> list[dict]:
    """Pure: evaluate alert rules in *items* against *prices*.

    prices: {"SYM": 123.4} or {"SYM": {"price": 123.4,
    "prev_close": 120.0}} / {"price": ..., "change_pct": 2.8}.
    pct_change fires when |change %| >= |threshold| (using change_pct,
    else alert reference, else prev_close). No I/O, no mutation.
    """
    norm = {_symbol(k): v for k, v in dict(prices).items()}
    hits: list[dict] = []
    for item in items:
        sym = _symbol(item.get("symbol"))
        if sym not in norm:
            continue
        price, ref, pct = _price_entry(norm[sym])
        for raw_alert in item.get("alerts") or []:
            alert = validate_alert(raw_alert)
            kind, thr = alert["type"], alert["threshold"]
            value, fired = price, False
            if kind == "above":
                fired = price > thr
            elif kind == "below":
                fired = price < thr
            else:
                base = alert.get("reference", ref)
                change = pct if pct is not None else (
                    (price - base) / base * 100 if base else None)
                if change is None:
                    continue
                value, fired = round(change, 4), abs(change) >= abs(thr)
            if fired:
                hits.append({
                    "symbol": sym, "type": kind, "threshold": thr,
                    "price": price, "value": value,
                    "message": f"{sym}: {kind} {thr} triggered at {price}",
                })
    return hits


class Watchlist:
    """JSON-backed watchlist. Pass *path* in tests to isolate storage."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DEFAULT_PATH
        self._items: list[dict] = []
        self.load()

    # -- persistence -------------------------------------------------
    def load(self) -> list[dict]:
        if self.path.exists():
            data = read_json(self.path)
            raw = rows_for(data, "items")
            self._items = [self._clean(i) for i in raw]
        else:
            self._items = []
        return self.list()

    def save(self) -> None:
        write_json(self.path, {"items":self._items})

    def _commit(self, items):
        write_json(self.path, {"items": items})
        self._items = items

    @staticmethod
    def _clean(item: Mapping[str, Any]) -> dict:
        alerts = item.get("alerts")
        if alerts is None:
            alerts = []
        if isinstance(alerts, (str, bytes, Mapping)) or not isinstance(alerts, Iterable):
            raise ValueError("Expected a collection of alerts")
        return {
            "symbol": _symbol(item.get("symbol")),
            "note": str(item.get("note", "")),
            "alerts": [validate_alert(a) for a in alerts],
        }

    # -- CRUD ---------------------------------------------------------
    def list(self) -> list[dict]:
        return deepcopy(self._items)

    def get(self, symbol: str) -> dict | None:
        sym = _symbol(symbol)
        return next((deepcopy(i)
                     for i in self._items if i["symbol"] == sym), None)

    def add(self, symbol: str, note: str = "",
            alerts: Iterable[Mapping[str, Any]] | None = None) -> dict:
        item = self._clean({"symbol": symbol, "note": note, "alerts": alerts})
        if self.get(item["symbol"]):
            raise ValueError(f"{item['symbol']} already on watchlist")
        self._commit([*self._items, item])
        return self.get(item["symbol"])  # type: ignore[return-value]

    def update(self, symbol: str, *, note: str | None = None,
               alerts: Iterable[Mapping[str, Any]] | None = None) -> dict:
        sym = _symbol(symbol)
        item = self.get(sym)
        if item is None:
            raise KeyError(sym)
        updated = self._clean({"symbol": sym,
                               "note": item["note"] if note is None else note,
                               "alerts": item["alerts"] if alerts is None else alerts})
        self._commit([updated if row["symbol"] == sym else row for row in self._items])
        return deepcopy(updated)

    def remove(self, symbol: str) -> bool:
        sym = _symbol(symbol)
        before = len(self._items)
        kept = [i for i in self._items if i["symbol"] != sym]
        if len(kept) != before:
            self._commit(kept)
            return True
        return False

    def add_alert(self, symbol: str, alert: Mapping[str, Any]) -> dict:
        item = self.get(symbol)
        if item is None:
            raise KeyError(_symbol(symbol))
        return self.update(symbol, alerts=[*item["alerts"], validate_alert(alert)])

    def remove_alert(self, symbol: str, index: int) -> dict:
        item = self.get(symbol)
        if item is None:
            raise KeyError(_symbol(symbol))
        alerts = item["alerts"]
        del alerts[index]  # IndexError propagates intentionally
        return self.update(symbol, alerts=alerts)

    # -- alerts / prompts ---------------------------------------------
    def check_alerts(self, prices: Mapping[str, Any]) -> list[dict]:
        """Pure w.r.t. *prices*: no I/O, no mutation of stored items."""
        return check_alerts(self._items, prices)

    def grok_prompt(self, context: str = "",
                    signals: Iterable[str] | None = None) -> str:
        return build_grok_prompt(self._items, context=context, signals=signals)


def build_grok_prompt(items: Iterable[Any], context: str = "",
                      signals: Iterable[str] | None = None) -> str:
    """Build a global-signal analysis prompt for Grok (analysis only)."""
    symbols, notes = [], []
    for item in items:
        if isinstance(item, Mapping):
            sym = _symbol(item.get("symbol"))
            if item.get("note"):
                notes.append(f"- {sym}: {item['note']}")
        else:
            sym = _symbol(item)
        if sym not in symbols:
            symbols.append(sym)
    if not symbols:
        raise ValueError("at least one symbol is required")
    lines = [
        "You are a market-analysis assistant. Analyse global signals "
        "affecting this watchlist: " + ", ".join(symbols) + ".",
        "Cover, with dates and sources where possible: macro/rates, "
        "FX, commodities/energy, geopolitics, sector and earnings "
        "signals, market sentiment, and key risks.",
        "For each symbol give: what changed, why it may matter, "
        "bull/base/bear scenarios, uncertainties, and what data to "
        "verify next. Separate facts from interpretation.",
        "Do not give guaranteed predictions or definitive buy/sell "
        "instructions, and do not place or automate any trade.",
        DISCLAIMER,
    ]
    if notes:
        lines += ["Watchlist notes:", *notes]
    if signals:
        lines += ["Signals to examine:", *[f"- {s}" for s in signals]]
    if context.strip():
        lines += ["User context:", context.strip()]
    return "\n".join(lines)


def position_risk_note(symbol: str, quantity: float, entry_price: float,
                       current_price: float,
                       portfolio_value: float | None = None,
                       max_position_pct: float = 20.0) -> dict:
    """Summarise one position's size/P&L and flag concentration risk."""
    sym = _symbol(symbol)
    qty = _num(quantity, "quantity", positive=True)
    entry = _num(entry_price, "entry_price", positive=True)
    current = _num(current_price, "current_price", positive=True)
    cap = _num(max_position_pct, "max_position_pct", positive=True)
    cost, value = qty * entry, qty * current
    pnl, pnl_pct = value - cost, (current - entry) / entry * 100
    weight = None
    warnings: list[str] = []
    if portfolio_value is not None:
        total = _num(portfolio_value, "portfolio_value", positive=True)
        weight = value / total * 100
        if weight > cap:
            warnings.append(
                f"position is {weight:.1f}% of portfolio, above your "
                f"{cap:.1f}% cap — concentration risk")
    if pnl_pct <= -10:
        warnings.append(f"down {abs(pnl_pct):.1f}% from entry — review thesis/stop")
    if pnl_pct >= 25:
        warnings.append(f"up {pnl_pct:.1f}% from entry — consider rebalancing rules")
    note = (f"{sym}: {qty:g} @ {entry:g} -> {current:g}; value {value:,.2f}, "
            f"P&L {pnl:+,.2f} ({pnl_pct:+.2f}%)"
            + (f", {weight:.1f}% of portfolio" if weight is not None else "")
            + (". " + "; ".join(warnings) if warnings else ". No flags."))
    return {"symbol": sym, "quantity": qty, "entry_price": entry,
            "current_price": current, "cost": round(cost, 2),
            "value": round(value, 2), "pnl": round(pnl, 2),
            "pnl_pct": round(pnl_pct, 4),
            "weight_pct": round(weight, 4) if weight is not None else None,
            "warnings": warnings, "note": note, "disclaimer": DISCLAIMER}


__all__ = ["DEFAULT_PATH", "DISCLAIMER", "ALERT_TYPES", "Watchlist",
           "validate_alert", "check_alerts", "build_grok_prompt",
           "position_risk_note"]
