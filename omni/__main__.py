import argparse, sys
from . import __version__, REVISION
from .assistant import Omni
from . import voice
def main(argv=None):
    p=argparse.ArgumentParser(prog="omni",description="OMNI - One Mind, Many Instruments. Voice-first AI assistant core.")
    p.add_argument("--version",action="version",version=f"OMNI {__version__} ({REVISION})")
    p.add_argument("--provider",choices=["local","gemini","grok","openai"],default=None,help="Brain provider (default: OMNI_PROVIDER env or local)")
    p.add_argument("--allow-cloud",action="store_true",help="Consent to send text to the selected cloud brain for this invocation")
    p.add_argument("--stt",choices=["local","gemini"],default="local",help="Speech recognition backend; cloud requires --allow-cloud and a separate explicit selection")
    p.add_argument("--self-test",action="store_true",help="Check bundled offline recognition; no microphone")
    p.add_argument("--self-test-wav",help="Optional synthetic hello-world WAV fixture for --self-test")
    p.add_argument("--voice",action="store_true",help="Voice control mode (microphone + spoken replies)")
    p.add_argument("command",nargs="*",help="Command to run once, e.g. omni time / omni open notepad / omni voice / omni say hello")
    a=p.parse_args(argv)
    if a.self_test_wav and not a.self_test: p.error("--self-test-wav requires --self-test")
    if a.self_test: return voice.native_self_test(a.self_test_wav)
    omni=Omni(provider=a.provider,allow_cloud=a.allow_cloud)
    if a.allow_cloud and omni.provider.name!="local": print(f"Cloud text destination: {omni.provider.name}; avoid sensitive information.",file=sys.stderr)
    if a.voice or a.command==["voice"]:
        if a.stt!="local":
            if not a.allow_cloud or omni.provider.name=="local":
                print("Cloud microphone requires --allow-cloud and non-local --provider.",file=sys.stderr); return 2
            print(f"Each activated recording will be sent to {a.stt}; bystanders may be captured.", file=sys.stderr)
        voice.voice_loop(omni,backend=a.stt,allow_cloud=a.allow_cloud and omni.provider.name!="local"); return 0
    if a.command and a.command[0]=="say":
        text=" ".join(a.command[1:]) or "OMNI voice test. I am online."
        voice.speak(text); return 0
    from .modules.cli import run_module_command
    if a.command:
        rc = run_module_command(a.command)
        if rc is not None: return rc
        print(omni.handle(" ".join(a.command))); return 0
    print(f"OMNI {__version__} - type a command, 'tools' to list tools, 'quit' to exit.")
    while True:
        try: line=input("omni> ").strip()
        except (EOFError,KeyboardInterrupt): print(); return 0
        if line.lower() in ("quit","exit"): return 0
        if line:
            import shlex
            try: parts=shlex.split(line, posix=sys.platform!="win")
            except ValueError: print("Invalid command quoting."); continue
            if run_module_command(parts) is None: print(omni.handle(line))
if __name__=="__main__": sys.exit(main())
