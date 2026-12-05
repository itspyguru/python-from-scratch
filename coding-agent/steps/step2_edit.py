"""Step 2: the agent's hands. A search/replace edit that refuses to guess.
Run: python steps/step2_edit.py"""
import sys; sys.path.insert(0, ".")
from pathlib import Path
from kaarigar.workspace import Workspace

ws = Workspace.from_project(Path("demo/kirana"), Path("work/kirana"))
tries = [
    ("text that is not there", "x"),                      # not found
    ("return", "yield"),                                  # appears 4 times: the agent must be more specific
    ("subtotal > 300", "subtotal >= 300 (("),             # syntax error: rejected before it hits the disk
    ("subtotal > 300", "subtotal >= 300"),                # a good edit
]
for old, new in tries:
    try:
        ws.replace("kirana/coupons.py", old, new); print("APPLIED:", old, "->", new)
    except (ValueError, SyntaxError) as e:
        print("REFUSED:", type(e).__name__, e)
print(ws.diff())
