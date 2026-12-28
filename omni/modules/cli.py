"""CLI dispatch for OMNI modules: email/routine/social/finance/game/stream."""
import json, sys
from ..log import log_event
from . import email_routines as er, social_analytics as sa
from .finance_watchlist import Watchlist, DISCLAIMER
from .game_assistant import GameAssistant
from . import streaming_voice as sv

def _run_module_command(cmd):
    """cmd: list like ['finance','add','AAPL']. Returns exit code, or None if not a module command."""
    if not cmd: return None
    head, args = cmd[0].lower(), cmd[1:]
    if head == "email":
        if args and args[0] == "triage" and len(args) > 1:
            with open(args[1], "rb") as f: raw=f.read(8*1024*1024+1)
            if len(raw)>8*1024*1024: raise ValueError("Email too large")
            mail = er.parse_email(raw)
            print(f"From: {mail.sender_name} <{mail.sender_address}>\nSubject: {mail.subject}")
            print("Category:", er.triage(mail)); print("Summary:", er.summarize(mail))
            items = er.extract_action_items(mail)
            if items: print("Action items:", "; ".join(items))
            return 0
        print("Usage: omni email triage <file.eml>  (drafts only; sending needs approval + config)"); return 0
    if head == "routine":
        store = er.RoutineStore()
        if args[:1] == ["list"]:
            for r in store.load(): print(r.name, "|", r.schedule, "|", "; ".join(r.steps))
            return 0
        if args[:1] == ["add"] and len(args) >= 3:
            store.add(er.Routine(args[1], args[2], args[3:] or ["run"])); print("Routine saved:", args[1]); return 0
        if args[:1] == ["due"]:
            print([r.name for r in store.due()]); return 0
        print("Usage: omni routine list|due|add <name> '<schedule>' <steps...>"); return 0
    if head == "social" and args and args[0].endswith((".csv", ".json")):
        channels = sa.import_metrics(args[0]); print(json.dumps(sa.summarize_channels(channels), indent=1, default=str)); return 0
    if head == "finance":
        wl = Watchlist()
        if args[:1] == ["list"]:
            for i in wl.list(): print(i); 
            print(DISCLAIMER); return 0
        if args[:1] == ["add"] and len(args) > 1:
            wl.add(args[1]); print("Watching", args[1].upper()); return 0
        if args[:1] == ["remove"] and len(args) > 1:
            wl.remove(args[1]); print("Removed", args[1].upper()); return 0
        if args[:1] == ["check"]:
            prices = {}
            for kv in args[1:]:
                k, _, v = kv.partition("="); prices[k.upper()] = float(v)
            print(json.dumps(wl.check_alerts(prices), indent=1, default=str)); print(DISCLAIMER); return 0
        if not args: print("Usage: omni finance list|add <SYM>|remove <SYM>|check SYM=price ..."); return 0
        return None  # free-text finance question -> Grok routing in assistant
    if head == "game":
        ga = GameAssistant()
        if args[:1] == ["timers"]:
            for t in ga.list_timers(): print(t)
            return 0
        if args[:1] == ["timer"] and len(args) >= 3:
            ga.add_timer(args[1], minutes=float(args[2])); print("Timer set:", args[1], args[2], "min"); return 0
        if args[:1] == ["plan"] and len(args) > 1:
            print(json.dumps(ga.plan_session(float(args[1])), indent=1, default=str)); return 0
        if args[:1] == ["task"] and len(args) >= 4:
            ga.add_task(args[1], reward=float(args[2]), minutes=float(args[3])); print("Task saved:", args[1]); return 0
        print("Usage: omni game timers|timer <name> <min>|task <name> <reward> <min>|plan <minutes>"); return 0
    if head == "stream":
        print("Gemini Live prerequisites present:", sv.is_available(), "(live transport disabled pending verification)")
        missing = sv.missing_requirements()
        if missing: print("Missing:", "; ".join(missing), "- falling back to standard voice loop (omni --voice)")
        return 0
    return None


def run_module_command(cmd):
    try:
        result=_run_module_command(cmd)
        if result is not None and cmd:
            log_event("module_completed",capability=cmd[0].lower())
        return result
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        print("Invalid module input or local data. No automatic recovery; check command and data.",file=sys.stderr)
        return 2
