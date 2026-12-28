"""Offline tests for omni.modules.game_assistant (stdlib only)."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "game_assistant", ROOT / "omni" / "modules" / "game_assistant.py")
ga = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ga)

NOW = 1_800_000_000.0


class GameAssistantTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "game.json"
        self.g = ga.GameAssistant(self.path)

    def tearDown(self):
        self.dir.cleanup()

    def test_timers_due_complete_persist(self):
        t = self.g.add_timer("daily reset", minutes=30, now=NOW)
        self.g.add_timer("event", due_at=NOW + 7200, now=NOW)
        self.assertEqual(self.g.due_timers(now=NOW + 60), [])
        due = self.g.due_timers(now=NOW + 1800)
        self.assertEqual([d["name"] for d in due], ["daily reset"])
        self.assertTrue(self.g.complete_timer(t["id"]))
        self.assertEqual(self.g.due_timers(now=NOW + 99999)[0]["name"], "event")
        self.assertEqual(len(ga.GameAssistant(self.path).list_timers()), 1)
        self.assertEqual(
            len(ga.GameAssistant(self.path).list_timers(include_done=True)), 2)
        with self.assertRaises(ValueError):
            self.g.add_timer("bad")  # neither minutes nor due_at
        with self.assertRaises(ValueError):
            self.g.add_timer("bad", minutes=5, due_at=NOW)

    def test_reward_planner_greedy_fit(self):
        self.g.add_task("slow grind", reward=100, minutes=60)
        self.g.add_task("quick quest", reward=60, minutes=20)
        self.g.add_task("medium", reward=50, minutes=25)
        plan = self.g.plan_session(45)
        self.assertEqual([t["name"] for t in plan["selected"]],
                         ["quick quest", "medium"])
        self.assertEqual((plan["total_reward"], plan["total_minutes"],
                          plan["remaining_minutes"]), (110.0, 45.0, 0.0))
        # pure function + repeatable filling
        plan = ga.optimize_tasks(
            [{"name": "repeat", "reward": 10, "minutes": 10,
              "repeatable": True},
             {"name": "once", "reward": 5, "minutes": 10}], 35)
        self.assertEqual(len(plan["selected"]), 3)
        self.assertEqual(plan["remaining_minutes"], 5.0)
        self.assertEqual(ga.optimize_tasks([], 30)["total_reward"], 0)
        with self.assertRaises(ValueError):
            self.g.add_task("bad", reward=1, minutes=0)

    def test_session_log_and_notes(self):
        self.g.log_session("cleared dailies", minutes=40,
                           rewards={"gems": 20}, learnings="boss is weak to ice",
                           tags=["daily"], now=NOW)
        self.g.add_learning_note("save stamina for event", tags=["tip"])
        reloaded = ga.GameAssistant(self.path)
        self.assertEqual(reloaded.list_sessions()[0]["learnings"],
                         "boss is weak to ice")
        self.assertEqual(reloaded.list_learning_notes()[0]["note"],
                         "save stamina for event")
        self.assertEqual(len(reloaded.list_sessions(limit=1)), 1)

    def test_screen_hook_requires_approval(self):
        self.assertEqual(self.g.request_screen_understanding()["status"],
                         "blocked")
        self.assertEqual(
            ga.screen_understanding_hook(approval="yes")["status"], "blocked")
        ok = ga.screen_understanding_hook(approval=True, purpose="read timer")
        self.assertEqual(ok["status"], "approved_stub")
        self.assertFalse(ok["captured"])

    def test_safety_gates(self):
        self.assertTrue(ga.NO_ANTI_CHEAT_EVASION)
        self.assertTrue(ga.NO_SPENDING_WITHOUT_APPROVAL)
        self.assertFalse(ga.check_action("evade anti-cheat",
                                         approval=True)["allowed"])
        self.assertFalse(ga.check_action("buy gems")["allowed"])
        self.assertTrue(ga.check_action("buy gems", approval=True)["allowed"])
        self.assertTrue(ga.check_action("plan daily route")["allowed"])
        self.assertTrue(any("approval" in r for r in ga.SAFETY_RULES))


if __name__ == "__main__":
    unittest.main()
