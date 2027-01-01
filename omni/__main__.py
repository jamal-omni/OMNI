import argparse, sys
from . import __version__
from .assistant import Omni
from . import voice
def main(argv=None):
    p=argparse.ArgumentParser(prog="omni",description="OMNI - One Mind, Many Instruments. Voice-first AI assistant core.")
    p.add_argument("--version",action="version",version=f"OMNI {__version__}")
    p.add_argument("--provider",choices=["local","gemini","grok","openai"],default=None,help="Brain provider (default: OMNI_PROVIDER env or local)")
    p.add_argument("--voice",action="store_true",help="Voice control mode (microphone + spoken replies)")
    p.add_argument("command",nargs="*",help="Command to run once, e.g. omni time / omni open notepad / omni voice / omni say hello")
    a=p.parse_args(argv)
    omni=Omni(provider=a.provider)
    if a.voice or a.command==["voice"]:
        voice.voice_loop(omni); return 0
    if a.command and a.command[0]=="say":
        text=" ".join(a.command[1:]) or "OMNI voice test. I am online."
        voice.speak(text); return 0
    if a.command:
        from .modules.cli import run_module_command
        rc = run_module_command(a.command)
        if rc is not None: return rc
        print(omni.handle(" ".join(a.command))); return 0
    print(f"OMNI {__version__} - type a command, 'tools' to list tools, 'quit' to exit.")
    while True:
        try: line=input("omni> ").strip()
        except (EOFError,KeyboardInterrupt): print(); return 0
        if line.lower() in ("quit","exit"): return 0
        if line: print(omni.handle(line))
if __name__=="__main__": sys.exit(main())
