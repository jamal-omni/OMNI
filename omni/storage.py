"""Bounded, owner-private JSON storage with unique atomic writes.
Concurrent read-modify-write operations remain unsupported.
"""
import json
import os
from pathlib import Path
import stat
import tempfile
LIMIT=8*1024*1024

def rows_for(data, key):
    """Validate a collection before allowing a read-modify-write operation."""
    rows = data.get(key) if isinstance(data, dict) else data
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"Invalid {key} collection")
    return rows

def read_json(path):
    p=Path(path)
    if p.is_symlink() or p.parent.is_symlink(): raise ValueError("Unsafe storage path")
    fd=os.open(p,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0))
    with os.fdopen(fd,"rb") as f:
        info=os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size>LIMIT:
            raise ValueError("Invalid or oversized storage file")
        data=f.read(LIMIT+1)
    if len(data)>LIMIT: raise ValueError("Storage limit exceeded")
    return json.loads(data)

def write_json(path,data):
    p=Path(path)
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if p.is_symlink() or p.parent.is_symlink(): raise ValueError("Unsafe storage path")
    payload=json.dumps(data,indent=2).encode()
    if len(payload)>LIMIT: raise ValueError("Storage limit exceeded")
    fd,tmp=tempfile.mkstemp(prefix=".omni-",dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(payload); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
