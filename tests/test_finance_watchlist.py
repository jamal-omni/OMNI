"""Offline tests for omni.modules.finance_watchlist (stdlib only)."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "finance_watchlist", ROOT / "omni" / "modules" / "finance_watchlist.py")
fw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fw)


class WatchlistTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "watchlist.json"
        self.wl = fw.Watchlist(self.path)

    def tearDown(self):
        self.dir.cleanup()

    def test_crud_and_persistence(self):
        self.wl.add("aapl", note="earnings soon",
                    alerts=[{"type": "above", "threshold": 200}])
        self.assertEqual(self.wl.get("AAPL")["note"], "earnings soon")
        with self.assertRaises(ValueError):
            self.wl.add("AAPL")
        self.wl.update("AAPL", note="updated")
        self.wl.add_alert("AAPL", {"type": "below", "threshold": 150})
        self.assertEqual(len(self.wl.get("AAPL")["alerts"]), 2)
        self.wl.remove_alert("AAPL", 0)
        reloaded = fw.Watchlist(self.path)
        self.assertEqual(reloaded.list()[0]["note"], "updated")
        self.assertTrue(reloaded.remove("aapl"))
        self.assertFalse(reloaded.remove("AAPL"))
        self.assertEqual(fw.Watchlist(self.path).list(), [])

    def test_invalid_inputs(self):
        for bad in ("", "has space", "semi;colon"):
            with self.assertRaises(ValueError):
                self.wl.add(bad)
        with self.assertRaises(ValueError):
            self.wl.add("MSFT", alerts=[{"type": "sideways", "threshold": 1}])
        with self.assertRaises(KeyError):
            self.wl.update("NOPE", note="x")

    def test_check_alerts_pure(self):
        self.wl.add("AAA", alerts=[{"type": "above", "threshold": 100},
                                   {"type": "pct_change", "threshold": 5,
                                    "reference": 100}])
        self.wl.add("BBB", alerts=[{"type": "below", "threshold": 50}])
        self.wl.add("CCC", alerts=[{"type": "pct_change", "threshold": 3}])
        prices = {"AAA": 106, "BBB": {"price": 60},
                  "CCC": {"price": 103, "prev_close": 100}}
        before = self.wl.list()
        hits = self.wl.check_alerts(prices)
        self.assertEqual({(h["symbol"], h["type"]) for h in hits},
                         {("AAA", "above"), ("AAA", "pct_change"),
                          ("CCC", "pct_change")})
        self.assertEqual(self.wl.list(), before)  # no mutation
        self.assertEqual(fw.check_alerts(before, {"AAA": 98}), [])
        # change_pct supplied directly
        hits = fw.check_alerts(
            [{"symbol": "CCC", "alerts": [{"type": "pct_change",
                                           "threshold": 3}]}],
            {"CCC": {"price": 10, "change_pct": -4.2}})
        self.assertEqual(hits[0]["value"], -4.2)

    def test_grok_prompt_disclaimers(self):
        self.wl.add("AAA", note="watch rates")
        prompt = self.wl.grok_prompt(context="long-term holder",
                                     signals=["oil spike"])
        for phrase in ("AAA", "global signals", "no guaranteed predictions",
                       "no auto-trading", "not financial advice",
                       "oil spike", "long-term holder"):
            self.assertIn(phrase, prompt)
        with self.assertRaises(ValueError):
            fw.build_grok_prompt([])

    def test_position_risk_note(self):
        r = fw.position_risk_note("AAA", 10, 100, 80, portfolio_value=1000)
        self.assertEqual((r["value"], r["pnl"], r["weight_pct"]),
                         (800.0, -200.0, 80.0))
        self.assertTrue(any("concentration" in w for w in r["warnings"]))
        self.assertTrue(any("down" in w for w in r["warnings"]))
        self.assertIn("no auto-trading", r["disclaimer"])
        ok = fw.position_risk_note("BBB", 1, 10, 11)
        self.assertEqual(ok["warnings"], [])
        self.assertIsNone(ok["weight_pct"])
        with self.assertRaises(ValueError):
            fw.position_risk_note("BBB", 0, 10, 11)


if __name__ == "__main__":
    unittest.main()
