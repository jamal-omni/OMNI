"""Emit dependency inventory, license texts and build metadata for a Windows RC."""
import hashlib, importlib.metadata as md, json, os, platform, re
from pathlib import Path
import subprocess, sys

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
        for f in installed.files or []:
            if not any(word in f.name.lower() for word in ("license","copying","notice")): continue
            source=installed.locate_file(f)
            if not source.is_file() or source.stat().st_size>512000: continue
            target=license_dir/name
            target.mkdir(exist_ok=True)
            (target/(str(f).replace("/","_").replace("\\","_"))).write_bytes(source.read_bytes())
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
    (dist/"build-metadata.json").write_text(json.dumps({"source_commit":rev,"python":sys.version,"platform":platform.platform(),"runtime_archive_sha256":os.environ.get("OMNI_RUNTIME_SHA256","not supplied"),
        "artifact":"OMNI.exe","sha256":digest,"dependencies":len(packages),
        "limitations":"Native Windows runner tests; hardware microphone and live provider tests not run. Authenticode status in authenticode.txt."},indent=2),encoding="utf-8")
    for filename in ("LICENSE","PRIVACY.md","requirements-windows-release.lock"):
        (dist/filename).write_bytes((root/filename).read_bytes())
if __name__=="__main__": main()
