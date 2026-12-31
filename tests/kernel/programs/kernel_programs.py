"""An extension whose programs write down what they were given."""

from __future__ import annotations

SHOW = '''\
import json, os, sys
kept = {name: value for name, value in os.environ.items() if name.startswith("FLOWKIT_")}
with open("seen.json", "w") as file:
    json.dump({"words": sys.argv[1:], "folder": os.getcwd(), "environment": kept}, file)
raise SystemExit(int(sys.argv[2]) if len(sys.argv) > 2 else 0)
'''
STAY = '''\
import pathlib, signal, sys, time
def end(number, frame):
    pathlib.Path("ended").write_text(signal.Signals(number).name)
    raise SystemExit(7)
signal.signal(signal.SIGTERM, end)
pathlib.Path("ready").write_text("")
time.sleep(60)
'''
FILES = {"programs/show.py": SHOW, "programs/stay.py": STAY,
         "contracts/view.yaml": "properties: {port: Port}\nsettings: {port: '8765'}\n"}
PROGRAMS = {
    "show": {"description": "Write down what it was given", "run": ["python3", "programs/show.py", "first"],
             "url": "http://127.0.0.1:{{settings.port}}/"},
    "stay": {"description": "Go on until it is stopped", "run": ["python3", "programs/stay.py"]},
}
SKILLS = {"view": {"description": "Look at it", "inputs": "contracts/view.yaml", "instructions": "method"}}
