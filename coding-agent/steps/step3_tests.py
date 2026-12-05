"""Step 3: proof. Run pytest inside a Docker sandbox: no network, no secrets, a time limit.
Run: python steps/step3_tests.py"""
import sys; sys.path.insert(0, ".")
from pathlib import Path
from kaarigar.workspace import Workspace

ws = Workspace.from_project(Path("demo/kirana"), Path("work/kirana"))
ok, out = ws.run_tests()
print("PASS" if ok else "FAIL"); print(out)
ok, out = ws.run_tests("tests/test_split.py")
print("\nONE FILE:", "PASS" if ok else "FAIL"); print(out.splitlines()[-1])
