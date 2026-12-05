"""Beat: tool calls as blocks, and a diff you can read: line numbers on both sides, red out, green in."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from kaarigar.ui import console, diff_view, todo_view, tool_head, tool_tail

src = (Path(__file__).parent.parent / "demo/kirana/kirana/coupons.py").read_text()
console.print(todo_view(["Run the tests", "Read coupons.py", "Fix FIRST50", "Re-run the tests"], {0, 1}))
console.print(tool_head("read_file", {"path": "kirana/coupons.py"}))
console.print(tool_tail("read_file", src))
console.print(tool_head("run_tests", {}))
console.print(tool_tail("run_tests", "FAIL\n...\n5 failed, 5 passed in 0.04s"))
console.print(diff_view("kirana/coupons.py", src, src.replace("subtotal > 300", "subtotal >= 300")))
