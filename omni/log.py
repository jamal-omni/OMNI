"""Simple append-only activity log."""
import datetime, pathlib
def log_event(msg, path=None):
    p=pathlib.Path(path or pathlib.Path.home()/".omni"/"activity.log")
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("a",encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}\n")
    return str(p)
