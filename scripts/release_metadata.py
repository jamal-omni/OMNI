"""Emit dependency inventory, license texts and build metadata for a Windows RC."""
import hashlib, importlib.metadata as md, json, os, platform, re
from pathlib import Path
import subprocess, sys, shutil, zipfile, io

def main():
    root=Path(__file__).resolve().parents[1]
    dist=root/"dist"; dist.mkdir(exist_ok=True)
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    exe=dist/"OMNI.exe"
    if not exe.is_file(): raise RuntimeError("No Windows candidate")
    digest=hashlib.sha256(exe.read_bytes()).hexdigest()
    packages=[]
    license_dir=dist/"third-party-licenses";license_dir.mkdir(exist_ok=True)
    for line in (root/"requirements-windows-release.lock").read_text().splitlines():
        if line.startswith("#") or not line.strip(): continue
        name, ver, sha=re.fullmatch(r"([^=]+)==([^ ]+) --hash=sha256:([0-9a-f]{64})",line).groups()
        installed=md.distribution(name)
        if installed.version!=ver: raise RuntimeError("Dependency mismatch: "+name)
        pid="SPDXRef-"+re.sub(r"[^A-Za-z0-9.-]","-",name)
        packages.append({"name":name,"SPDXID":pid,"versionInfo":ver,
                         "downloadLocation":"NOASSERTION","filesAnalyzed":False,
                         "licenseConcluded":"NOASSERTION","licenseDeclared":"NOASSERTION",
                         "copyrightText":"NOASSERTION",
                         "checksums":[{"algorithm":"SHA256","checksumValue":sha}],
                         "comment":"Pinned downloaded build wheel, not individual frozen runtime files",
                         "externalRefs":[{"referenceCategory":"PACKAGE-MANAGER","referenceType":"purl",
                                          "referenceLocator":f"pkg:pypi/{name.lower().replace('_','-')}@{ver}"}]})
        copied=0
        for f in installed.files or []:
            if not any(word in f.name.lower() for word in ("license","copying","notice","authors")): continue
            source=installed.locate_file(f)
            if not source.is_file() or source.stat().st_size>512000: continue
            target=license_dir/name
            target.mkdir(exist_ok=True)
            (target/(str(f).replace("/","_").replace("\\","_"))).write_bytes(source.read_bytes())
            copied+=1
        if not copied: raise RuntimeError("Missing package notice: "+name)
    import datetime
    sbom={"spdxVersion":"SPDX-2.3","dataLicense":"CC0-1.0","SPDXID":"SPDXRef-DOCUMENT",
          "name":"OMNI Windows build dependency inventory",
          "documentNamespace":"https://github.com/jamal-omni/OMNI/sbom/"+rev,
          "creationInfo":{"created":datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                          "creators":["Tool: OMNI-release-metadata"]},
          "documentDescribes":[p["SPDXID"] for p in packages],"packages":packages,
          "comment":"Build-wheel inventory; native transitive libraries and frozen Python runtime are not exhaustively enumerated."}
    (dist/"build-dependencies.spdx.json").write_text(json.dumps(sbom,indent=2),encoding="utf-8")
    for lic in ("LICENSE.txt","LICENSE"):
        candidate=Path(sys.base_prefix)/lic
        if candidate.is_file(): (dist/"Python-LICENSE.txt").write_bytes(candidate.read_bytes()); break
    if not (dist/"Python-LICENSE.txt").is_file():
        raise RuntimeError("Python runtime license missing")
    manifest=json.loads((root/"docs/native-notices/SOURCES.json").read_text(encoding="utf-8"))
    native=license_dir/"native-runtime"
    native.mkdir(exist_ok=True)
    for name, metadata in manifest.items():
        data=(root/"docs/native-notices"/name).read_bytes().replace(b"\r\n",b"\n")
        if hashlib.sha256(data).hexdigest()!=metadata["sha256_normalized_lf"]:
            raise RuntimeError("Native notice digest mismatch: "+name)
        (native/name).write_bytes(data)
    shutil.copyfile(root/"docs/native-notices/SOURCES.json",native/"SOURCES.json")
    inventory=inspect_frozen(exe)
    (dist/"frozen-inventory.json").write_text(json.dumps(inventory,indent=2),encoding="utf-8")
    (dist/"build-metadata.json").write_text(json.dumps({"source_commit":rev,"python":sys.version,"platform":platform.platform(),"runtime_archive_sha256":os.environ.get("OMNI_RUNTIME_SHA256","not supplied"),
        "artifact":"OMNI.exe","sha256":digest,"dependencies":len(packages),
        "limitations":"Native Windows runner tests; hardware microphone and live provider tests not run. Authenticode status in authenticode.txt."},indent=2),encoding="utf-8")
    for filename in ("LICENSE","PRIVACY.md","requirements-windows-release.lock","TESTING-ONLY.md"):
        (dist/filename).write_bytes((root/filename).read_bytes())
def inspect_frozen(exe):
    from PyInstaller.archive.readers import CArchiveReader
    import pefile
    archive=CArchiveReader(str(exe))
    modules=set()
    entries=[]
    names=set()
    for name,entry in sorted(archive.toc.items()):
        path=name.replace("\\","/")
        normalized=path.lower()
        names.add(normalized)
        if any(part in {".env","config.toml",".git",".venv","__pycache__"} for part in normalized.split("/")):
            raise RuntimeError("Unexpected private/build file in archive: "+path)
        if "_sounddevice_data/" in normalized or "/flac-" in normalized or normalized.endswith(".dylib"):
            raise RuntimeError("Unexpected unused foreign/voice binary: "+path)
        data=archive.extract(name)
        record={"path":path,"type":entry[-1],"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        if normalized.endswith((".dll",".pyd",".exe")):
            pe=pefile.PE(data=data,fast_load=True)
            if pe.FILE_HEADER.Machine!=0x8664:
                raise RuntimeError("Non-x64 native file: "+path)
            record["architecture"]="x86-64"
        if entry[-1]=="z":
            modules.update(archive.open_embedded_archive(name).toc)
        if normalized=="base_library.zip":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if z.testzip() is not None: raise RuntimeError("Invalid embedded base library ZIP")
                record["zip_entries"]=sorted(z.namelist())
        entries.append(record)
    required={"omni","omni.assistant","omni.gui","tkinter","omni.privacy","omni.security","omni.storage","omni.voice","omni.modules.cli","speech_recognition","pyaudio","pocketsphinx"}
    if not required.issubset(modules):
        raise RuntimeError("Missing expected modules: "+str(sorted(required-modules)))
    if "sounddevice" in modules:
        raise RuntimeError("Unused sounddevice module still bundled")
    if not any("speech_recognition/pocketsphinx-data/en-us/" in n for n in names):
        raise RuntimeError("Missing speech model")
    print("PASS: frozen inventory and architecture, required modules/models, no sounddevice/FLAC/foreign binaries")
    return {"format":"PyInstaller CArchive inventory, not complete SBOM","exe_sha256":hashlib.sha256(exe.read_bytes()).hexdigest(),"entries":entries,"python_modules":sorted(modules)}

if __name__=="__main__": main()
