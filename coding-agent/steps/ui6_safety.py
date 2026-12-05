"""Beat: it can't delete your code. Throw the worst commands at the guard, then edit, apply and /undo."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from rich.table import Table

from kaarigar.safety import Blocked, check_command
from kaarigar.ui import HALDI, LEAF, console
from kaarigar.workspace import Workspace

t = Table(title="what the model asked for → what Kaarigar did", title_justify="left")
t.add_column("command")
t.add_column("result")
for cmd in ["pytest -q", "rm -rf .", "git clean -fdx", "git reset --hard", "echo > kirana/bill.py",
            "python -c \"import shutil; shutil.rmtree('.')\"", "pytest && rm -rf tests", "find . -delete"]:
    try:
        check_command(cmd)
        t.add_row(cmd, f"[{LEAF}]allowed (runs in the Docker copy)")
    except Blocked as e:
        t.add_row(cmd, f"[{HALDI}]BLOCKED: {e}")
console.print(t)

real = Path(tempfile.mkdtemp()) / "shop"
real.mkdir()
(real / "bill.py").write_text("TAX = 0.18\n")
ws = Workspace.from_project(real, real.parent / "sandbox", real=True)
ws.replace("bill.py", "0.18", "0.05")
console.print("sandbox edited, real file still:", (real / "bill.py").read_text().strip())
ws.apply_to_real("bill.py")
console.print("approved, real file now:      ", (real / "bill.py").read_text().strip())
console.print("/undo →", ws.undo(), "→", (real / "bill.py").read_text().strip())
