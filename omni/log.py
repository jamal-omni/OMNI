"""Optional, content-free activity metadata; not a tamper-proof audit log."""
import datetime
import json
import os
from pathlib import Path
import stat
import uuid

EVENTS = {"command_completed", "module_completed"}
CAPABILITIES = {"assistant", "email", "routine", "finance", "social", "game", "stream"}

def log_event(event, path=None, *, capability="assistant"):
    if os.environ.get("OMNI_LOG_METADATA") != "1" and path is None:
        return None
    if event not in EVENTS or capability not in CAPABILITIES:
        return None
    p = Path(path or Path.home()/".omni"/"activity-v2.jsonl")
    try:
        p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if p.parent.is_symlink() or p.is_symlink():
            return None
        if os.name != "nt" and (p.parent.stat().st_mode & 0o077):
            # Never weaken the boundary or silently write to a public directory.
            return None
        fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT |
                     getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_size > 1024*1024:
                return None
            if os.name != "nt" and st.st_mode & 0o077:
                return None
            f.write(json.dumps({"time":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                "id":str(uuid.uuid4()),"event":event,"capability":capability})+"\n")
        return str(p)
    except OSError:
        return None
