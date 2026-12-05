"""Step 1: the agent's eyes. List, read and search a project, with every path kept inside it.
Run: python steps/step1_look.py"""
import sys; sys.path.insert(0, ".")
from pathlib import Path
from kaarigar.workspace import Workspace

ws = Workspace.from_project(Path("demo/kirana"), Path("work/kirana"))
print("FILES:", ws.files())
print(ws.read("kirana/coupons.py"))
print("SEARCH 'FIRST50':", ws.grep("FIRST50"))
for bad in ["../../.env", "/etc/passwd"]:
    try:
        ws.read(bad)
    except ValueError as e:
        print("BLOCKED:", e)
