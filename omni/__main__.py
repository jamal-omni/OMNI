import argparse, sys
from . import __version__
from .assistant import Omni
def main(argv=None):
    p=argparse.ArgumentParser(prog="omni",description="OMNI - One Mind, Many Instruments. Voice-first AI assistant core.")
    p.add_argument("--version",action="version",version=f"OMNI {__version__}")
    p.add_argument("--provider",choices=["local","gemini","grok","openai"],default=None,help="Brain provider (default: OMNI_PROVIDER env or local)")
    p.add_argument("command",nargs="*",help="Command to run once, e.g. omni time / omni open notepad")
    a=p.parse_args(argv)
    omni=Omni(provider=a.provider)
    if a.command:
        print(omni.handle(" ".join(a.command))); return 0
    print(f"OMNI {__version__} - type a command, 'tools' to list tools, 'quit' to exit.")
    while True:
        try: line=input("omni> ").strip()
        except (EOFError,KeyboardInterrupt): print(); return 0
        if line.lower() in ("quit","exit"): return 0
        if line: print(omni.handle(line))
if __name__=="__main__": sys.exit(main())
