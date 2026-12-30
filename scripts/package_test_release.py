"""Package only the tested, inventoried Windows RC4 and its notices."""
from pathlib import Path
import hashlib
import json
import zipfile
import shutil

root=Path(__file__).resolve().parents[1]
dist=root/"dist"
out=root/"publication"
out.mkdir(exist_ok=True)
file=out/"OMNI-Windows-x64-v0.1.1-rc.4-UNSIGNED-TESTING.zip"
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
required={"OMNI.exe","OMNI.exe.sha256","authenticode.txt","build-dependencies.spdx.json","build-metadata.json","frozen-inventory.json","LICENSE","Python-LICENSE.txt","PRIVACY.md","requirements-windows-release.lock","TESTING-ONLY.md"}
for name in required:
    assert (dist/name).is_file(), f"Missing {name}"
exe=dist/"OMNI.exe"
digest=sha(exe)
assert (dist/"OMNI.exe.sha256").read_text().split()[0]==digest
assert json.loads((dist/"build-metadata.json").read_text(encoding="utf-8"))["sha256"]==digest
assert json.loads((dist/"frozen-inventory.json").read_text(encoding="utf-8"))["exe_sha256"]==digest
assert "NotSigned" in (dist/"authenticode.txt").read_text(encoding="utf-8-sig")
licenses=[p for p in (dist/"third-party-licenses").rglob("*") if p.is_file()]
assert licenses and (dist/"third-party-licenses/native-runtime/LICENSE.openssl-3.txt").is_file()
assert (dist/"third-party-licenses/native-runtime/LICENSE.portaudio.txt").is_file()
assert (dist/"third-party-licenses/native-runtime/LICENSE.tcl.txt").is_file()
assert (dist/"third-party-licenses/native-runtime/LICENSE.tk.txt").is_file()
members=sorted([dist/name for name in required]+licenses)
with zipfile.ZipFile(file,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in members: z.write(p,p.relative_to(dist).as_posix())
with zipfile.ZipFile(file) as z:
    assert z.testzip() is None
    assert set(z.namelist())=={p.relative_to(dist).as_posix() for p in members}
    assert hashlib.sha256(z.read("OMNI.exe")).hexdigest()==digest
(out/"SHA256SUMS.txt").write_text(f"{sha(file)}  {file.name}\n{digest}  OMNI.exe (inside ZIP)\n",encoding="utf-8")
print("PASS: ZIP integrity, complete staged manifest, matching embedded executable hash")
print((out/"SHA256SUMS.txt").read_text())
