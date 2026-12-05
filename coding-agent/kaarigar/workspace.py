"""Kaarigar's world: your real project, and a sandbox copy where all the work happens.

- The model reads, edits and tests the SANDBOX copy (work/<name>). Your real folder is never touched by a tool.
- An edit reaches your real folder only after you approve it, and only after the old file is saved as a checkpoint,
  so /undo can always put it back.
- Every path the model gives is resolved and must stay inside the project.
- Tests and commands run in Docker: no network, no secrets, 512 MB, a time limit, only the sandbox copy mounted.
"""
import json
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from kaarigar.safety import Blocked, check_command

SANDBOX_IMAGE = "coding-agent-sandbox"
SKIP = {".git", "__pycache__", ".pytest_cache", "venv", ".venv", ".kaarigar", "node_modules"}


@dataclass
class Workspace:
    root: Path                      # the sandbox copy the agent works in
    real: Path | None = None        # your real project (None = sandbox only, as in the early steps)
    pending: list[str] = field(default_factory=list)

    @classmethod
    def from_project(cls, project: Path, work: Path, real: bool = False) -> "Workspace":
        """Copy the project into a fresh sandbox folder and start a git repo there, so we can show a diff at the end."""
        project = project.resolve()
        if work.exists():
            shutil.rmtree(work)          # only ever our own sandbox copy under work/
        shutil.copytree(project, work, ignore=shutil.ignore_patterns(*SKIP))
        git = ["git", "-c", "user.name=kaarigar", "-c", "user.email=kaarigar@example.com"]
        subprocess.run(["git", "init", "-q"], cwd=work, check=True)
        subprocess.run(git + ["add", "-A"], cwd=work, check=True)
        subprocess.run(git + ["commit", "-qm", "before kaarigar"], cwd=work, check=True)
        return cls(work.resolve(), project if real else None)

    # ------------------------------------------------------------------ the agent's eyes
    def path(self, rel: str, base: Path | None = None) -> Path:
        base = base or self.root
        p = (base / rel).resolve()
        if p != base and base not in p.parents:
            raise ValueError(f"{rel} is outside the project")
        if any(part in SKIP for part in p.relative_to(base).parts):
            raise ValueError(f"{rel} is not part of the source")
        return p

    def files(self) -> list[str]:
        out = []
        for p in sorted(self.root.rglob("*")):
            rel = p.relative_to(self.root)
            if p.is_file() and not any(part in SKIP for part in rel.parts):
                out.append(str(rel))
        return out

    def read(self, rel: str, start: int = 1, end: int | None = None) -> str:
        lines = self.path(rel).read_text().splitlines()
        end = end or len(lines)
        return "\n".join(f"{n:4} | {lines[n - 1]}" for n in range(max(start, 1), min(end, len(lines)) + 1))

    def grep(self, text: str) -> list[str]:
        hits = []
        for rel in self.files():
            for n, line in enumerate(self.path(rel).read_text(errors="ignore").splitlines(), 1):
                if text in line:
                    hits.append(f"{rel}:{n}: {line.strip()}")
        return hits[:50]

    # ------------------------------------------------------------------ the agent's hands (no delete, ever)
    def preview_replace(self, rel: str, old: str, new: str) -> tuple[str, str]:
        """Check an edit without writing it: returns (before, after) of the whole file, or raises with the reason."""
        p = self.path(rel)
        src = p.read_text()
        count = src.count(old)
        if count == 0:
            raise ValueError(f"the text to replace was not found in {rel}; read the file again and copy it exactly")
        if count > 1:
            raise ValueError(f"the text appears {count} times in {rel}; include more surrounding lines")
        if not old.strip():
            raise ValueError("old text is empty")
        after = src.replace(old, new)
        if len(after.strip()) == 0 or len(after) < len(src) * 0.5 and len(src) > 200:
            raise ValueError("this edit would remove most of the file; Kaarigar only makes small, targeted edits")
        if rel.endswith(".py"):
            compile(after, rel, "exec")   # a syntax error is rejected before it reaches the disk (SWE-agent's linter idea)
        return src, after

    def replace(self, rel: str, old: str, new: str) -> None:
        _, after = self.preview_replace(rel, old, new)
        self.path(rel).write_text(after)
        self.pending.append(rel)

    def preview_create(self, rel: str, content: str) -> str:
        p = self.path(rel)
        if p.exists():
            raise ValueError(f"{rel} already exists; Kaarigar never overwrites a file, edit it with replace_in_file")
        if rel.endswith(".py"):
            compile(content, rel, "exec")
        return content

    def create(self, rel: str, content: str) -> None:
        self.preview_create(rel, content)
        p = self.path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        self.pending.append(rel)

    # ------------------------------------------------------------------ proof: Docker only
    def _docker(self, argv: list[str], timeout: int) -> tuple[int, str]:
        cmd = ["docker", "run", "--rm", "--network", "none", "--memory", "512m", "--pids-limit", "128",
               "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
               "-v", f"{self.root}:/work", "-e", "PYTHONDONTWRITEBYTECODE=1", SANDBOX_IMAGE] + argv
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return 124, f"timed out after {timeout} s"
        return r.returncode, (r.stdout + r.stderr).strip()[-4000:]

    def run_tests(self, target: str = "", timeout: int = 60) -> tuple[bool, str]:
        if target:
            self.path(target.split("::")[0])   # the target must be inside the project too
        code, out = self._docker(["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header", "-rN"]
                                 + ([target] if target else []), timeout)
        return code == 0, out

    def run_command(self, command: str, timeout: int = 60) -> str:
        argv = check_command(command)          # raises Blocked for anything that could delete or overwrite
        code, out = self._docker(argv, timeout)
        return f"exit {code}\n{out}"

    def diff(self) -> str:
        return subprocess.run(["git", "diff", "-U3"], cwd=self.root, capture_output=True, text=True).stdout

    # ------------------------------------------------------------------ your real folder: checkpoint, then apply
    def _ckpt_dir(self) -> Path:
        return self.real / ".kaarigar" / "checkpoints"

    def apply_to_real(self, rel: str) -> Path | None:
        """Copy one approved file from the sandbox to your real project, saving the old version first."""
        if self.real is None:
            return None
        src = self.path(rel)
        dst = self.path(rel, self.real)
        ck = self._ckpt_dir() / time.strftime("%Y%m%d-%H%M%S") / f"{len(list(self._ckpt_dir().glob('*'))) if self._ckpt_dir().exists() else 0:03d}"
        ck.mkdir(parents=True, exist_ok=True)
        meta = {"file": rel, "existed": dst.exists()}
        if dst.exists():
            shutil.copy2(dst, ck / "before")
        (ck / "meta.json").write_text(json.dumps(meta))
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return ck

    def checkpoints(self) -> list[Path]:
        d = self._ckpt_dir() if self.real else None
        return sorted(p for p in d.glob("*/*") if (p / "meta.json").exists()) if d and d.exists() else []

    def undo(self) -> str:
        """Put back the file from the newest checkpoint (in the real project and the sandbox). Nothing is deleted:
        a file Kaarigar created is moved into the checkpoint folder instead."""
        cps = [c for c in self.checkpoints() if not (c / "undone").exists()]
        if not cps:
            return "nothing to put back: every file is as you left it"
        ck = cps[-1]
        meta = json.loads((ck / "meta.json").read_text())
        rel = meta["file"]
        for base in (self.real, self.root):
            dst = self.path(rel, base)
            if meta["existed"]:
                shutil.copy2(ck / "before", dst)
            elif dst.exists():
                shutil.move(dst, ck / ("created-" + dst.name))    # kept, never deleted
        (ck / "undone").write_text("1")
        return f"restored {rel}"
