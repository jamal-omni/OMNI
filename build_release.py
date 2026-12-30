"""Stage only explicitly listed files. Build offline from preinstalled tools."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parent
FILES=("omni/__init__.py","omni/__main__.py","omni/assistant.py","omni/log.py",
       "omni/gui.py","omni/privacy.py","omni/providers.py","omni/security.py","omni/storage.py","omni/tools.py","omni/voice.py",
       "omni/modules/__init__.py","omni/modules/cli.py","omni/modules/email_routines.py",
       "omni/modules/finance_watchlist.py","omni/modules/game_assistant.py",
       "omni/modules/social_analytics.py","omni/modules/streaming_voice.py",
       "omni_main.py","LICENSE","PRIVACY.md")
MAX_SOURCE=2*1024*1024

def stage(dest):
    for rel in FILES:
        src=ROOT/rel
        if any(p.is_symlink() for p in [src,*src.parents] if p!=ROOT.parent) or not src.is_file():
            raise ValueError("Unsafe or missing release input: "+rel)
        if src.stat().st_size>MAX_SOURCE: raise ValueError("Oversized release input: "+rel)
        target=dest/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,target)
    try:
        rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        changed=subprocess.check_output(["git","status","--porcelain","--untracked-files=normal"],cwd=ROOT,text=True).strip()
        if changed: rev+="-dirty"
    except (OSError,subprocess.CalledProcessError):
        rev="unknown"
    (dest/"omni"/"_build_revision.py").write_text(f"REVISION={rev!r}\n",encoding="utf-8")
    for p in dest.rglob("*"):
        if p.is_file(): os.utime(p,(315532800,315532800))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--format",choices=["zipapp","native"],default="zipapp")
    parser.add_argument("--bundle-voice",action="store_true",help="Bundle the audited Windows x64 voice dependencies")
    args=parser.parse_args()
    if args.bundle_voice and (args.format!="native" or os.name!="nt" or sys.version_info[:3]!=(3,13,18)):
        parser.error("--bundle-voice requires a Windows native build on CPython 3.13.18")
    dist=ROOT/"dist"
    if dist.is_symlink(): raise ValueError("Unsafe output directory")
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="omni-release-") as tmp:
        temp=Path(tmp); source=temp/"source"; source.mkdir()
        stage(source)
        if args.format=="zipapp":
            artifact=temp/"OMNI-linux.pyz"
            (source/"__main__.py").write_text("from omni.__main__ import main\nraise SystemExit(main())\n",encoding="utf-8")
            with artifact.open("wb") as f: f.write(b"#!/usr/bin/env python3\n")
            with zipfile.ZipFile(artifact,"a",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for file in sorted(source.rglob("*")):
                    if file.is_file():
                        info=zipfile.ZipInfo(file.relative_to(source).as_posix(),(1980,1,1,0,0,0))
                        info.external_attr=0o100644<<16
                        info.compress_type=zipfile.ZIP_DEFLATED
                        z.writestr(info,file.read_bytes(),compresslevel=9)

            with zipfile.ZipFile(artifact) as archive:
                expected=set(FILES)|{"omni/_build_revision.py","__main__.py"}
                actual={i.filename for i in archive.infolist() if not i.is_dir()}
                if actual!=expected or artifact.stat().st_size>MAX_SOURCE: raise ValueError("Unexpected archive manifest or size")
        else:
            extras=[]
            if os.name=="nt":
                version_file=temp/"version-info.txt"
                version_file.write_text("VSVersionInfo(ffi=FixedFileInfo(filevers=(0,1,1,4),prodvers=(0,1,1,4),mask=0x3f,flags=0x0,OS=0x40004,fileType=0x1,subtype=0x0,date=(0,0)),kids=[StringFileInfo([StringTable('040904B0',[StringStruct('FileDescription','OMNI desktop assistant'),StringStruct('FileVersion','0.1.1.4'),StringStruct('InternalName','OMNI'),StringStruct('OriginalFilename','OMNI.exe'),StringStruct('ProductName','OMNI'),StringStruct('ProductVersion','0.1.1-rc.4')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])",encoding="utf-8")
                extras+=["--version-file",str(version_file),"--hide-console","hide-early"]
            if args.bundle_voice:
                # OMNI captures with PyAudio and uses Decoder, not sounddevice/LiveSpeech.
                # SpeechRecognition's generic hook copies unused cross-platform FLAC binaries.
                hooks=temp/"hooks"; hooks.mkdir()
                (hooks/"hook-speech_recognition.py").write_text(
                    'from PyInstaller.utils.hooks import collect_data_files\n'
                    'datas = collect_data_files("speech_recognition", excludes=["flac-*"])\n',
                    encoding="utf-8")
                extras+=["--additional-hooks-dir",str(hooks),"--exclude-module","sounddevice",
                        "--collect-data","pocketsphinx",
                        "--copy-metadata","pocketsphinx","--copy-metadata","SpeechRecognition",
                        "--copy-metadata","PyAudio","--hidden-import","pyaudio"]
            subprocess.run([sys.executable,"-m","PyInstaller","--onefile","--console","--noupx",*extras,
                            "--name","OMNI","--distpath",str(temp/"built"),
                            "--workpath",str(temp/"work"),"--specpath",str(temp),
                            str(source/"omni_main.py")],cwd=source,check=True)
            artifact=temp/"built"/("OMNI.exe" if os.name=="nt" else "OMNI")
        if not artifact.is_file(): raise RuntimeError("Missing artifact")
        if args.format=="zipapp": launch=[sys.executable,str(artifact)]
        else: launch=[str(artifact)]
        import json
        env={k:v for k,v in os.environ.items() if not any(word in k.upper() for word in ("KEY","TOKEN","PASSWORD","SECRET"))}
        env.update(OMNI_OFFLINE="1", HOME=str(temp/"home"),USERPROFILE=str(temp/"home"))
        (temp/"test.eml").write_text("From: sender@example.test\nSubject: test\n\nPlease review this synthetic email.")
        (temp/"metrics.json").write_text(json.dumps([]))
        smoke=(
            (["--version"],"OMNI 0.1.1"),
            (["--help"],"--allow-cloud"),
            (["time"],None),
            (["routine","add","smoke","daily 09:00","test"],"Routine saved: smoke"),
            (["routine","list"],"smoke"),
            (["finance","add","AAPL"],"Watching AAPL"),
            (["finance","list"],"AAPL"),
            (["game","timer","test","10"],"Timer set: test"),
            (["game","timers"],"test"),
            (["email","triage",str(temp/"test.eml")],"Category: action"),
            (["social",str(temp/"metrics.json")],None),
            (["stream"],"live transport disabled"),
        )
        smoke+=((["--provider","gemini","--allow-cloud","private test"],"local"),(["open","notepad & harmless"],"not in"))
        env.update(GEMINI_API_KEY="fake-offline-test-key", XAI_API_KEY="fake-offline-test-key", OPENAI_API_KEY="fake-offline-test-key")
        if args.bundle_voice:
            import base64, zlib
            fixture=temp/"synthetic-hello-world.wav"
            fixture.write_bytes(zlib.decompress(base64.b64decode(
                (ROOT/"tests/fixtures/hello-world.wav.zlib.b64").read_bytes())))
            smoke+=((["--self-test"],"PASS: bundled offline recognition"),
                     (["--self-test","--self-test-wav",str(fixture)],"PASS: synthetic phrase hello world"),
                     (["--gui-self-test"],"PASS: GUI startup"))
        for command, expected in smoke:
            result=subprocess.run([*launch,*command],check=True,timeout=120,env=env,cwd=temp,capture_output=True,text=True)
            if expected and expected not in result.stdout:
                raise RuntimeError("Packaged command failed expected output: "+command[0])
            print("PASS packaged command:",command[0])
        out=dist/artifact.name
        if out.is_symlink(): raise ValueError("Unsafe output file")
        shutil.copyfile(artifact,out); out.chmod(0o755)
        digest=hashlib.sha256(out.read_bytes()).hexdigest()
        checksum=dist/(out.name+".sha256")
        if checksum.is_symlink(): raise ValueError("Unsafe checksum file")
        checksum.write_text(f"{digest}  {out.name}\n")
        print("Built",out.name, digest)
    return 0

if __name__=="__main__": sys.exit(main())
