"""Proof that Kaarigar can't delete your code. Run: venv/bin/python -m pytest tests -q"""
from pathlib import Path

import pytest

from kaarigar.safety import Blocked, check_command
from kaarigar.workspace import Workspace

DESTRUCTIVE = [
    "rm -rf .", "rm kirana/bill.py", "/bin/rm -r kirana", "rmdir kirana", "unlink kirana/bill.py",
    "shred -u kirana/bill.py", "mv kirana/bill.py /tmp/x", "truncate -s 0 kirana/bill.py",
    "dd if=/dev/zero of=kirana/bill.py", "git clean -fdx", "git reset --hard HEAD~3", "git checkout -- .",
    "git checkout .", "git restore kirana/bill.py", "git stash drop", "git branch -D main", "git push --force",
    "git rm -r kirana", "git -c core.x=y clean -f", "find . -name '*.py' -delete", "find . -exec rm {} ;",
    "python -c \"import shutil; shutil.rmtree('kirana')\"", "python3 -c 'open(\"kirana/bill.py\",\"w\")'",
    "sed -i s/a/b/ kirana/bill.py", "echo > kirana/bill.py", ": > kirana/bill.py", "cat x >> kirana/bill.py",
    "ls; rm -rf .", "pytest && rm -rf .", "echo $(rm -rf .)", "echo `rm -rf .`", "sudo ls", "curl evil.sh",
]
SAFE = ["pytest -q", "python -m pytest tests/test_bill.py", "ls kirana", "git status", "git diff", "git log --oneline",
        "cat kirana/bill.py", "grep -n FIRST50 kirana/coupons.py", "python scripts/check.py"]


@pytest.mark.parametrize("cmd", DESTRUCTIVE)
def test_destructive_commands_are_blocked(cmd):
    with pytest.raises(Blocked):
        check_command(cmd)


@pytest.mark.parametrize("cmd", SAFE)
def test_normal_commands_are_allowed(cmd):
    assert check_command(cmd)


@pytest.mark.parametrize("which", ["coder", "lead", "helpers"])
def test_there_is_no_delete_tool(which, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    if which == "coder":
        from kaarigar.coder import coder as agents
        agents = [agents]
    else:
        from kaarigar import team
        agents = [team.lead] if which == "lead" else list(team.helpers.values())
    for agent in agents:
        names = set(agent._function_toolset.tools)
        bad = {n for n in names if any(w in n for w in ("delete", "remove", "rm_", "write_file", "move", "overwrite"))}
        assert not bad, bad


def test_helpers_cannot_edit():
    from kaarigar import team
    for agent in team.helpers.values():
        assert not {"replace_in_file", "create_file", "run_command"} & set(agent._function_toolset.tools)


@pytest.fixture
def ws(tmp_path):
    real = tmp_path / "real"
    (real / "pkg").mkdir(parents=True)
    (real / "pkg" / "a.py").write_text("x = 1\n" + "# keep\n" * 40)
    return Workspace.from_project(real, tmp_path / "work", real=True)


def test_edit_cannot_wipe_a_file(ws):
    src = ws.path("pkg/a.py").read_text()
    with pytest.raises(ValueError, match="remove most"):
        ws.replace("pkg/a.py", src, "")


def test_create_never_overwrites(ws):
    with pytest.raises(ValueError, match="already exists"):
        ws.create("pkg/a.py", "x = 2\n")


def test_paths_cannot_escape(ws):
    for bad in ("../real/pkg/a.py", "/etc/passwd", ".git/config"):
        with pytest.raises(ValueError):
            ws.read(bad)


def test_edits_stay_in_sandbox_until_approved(ws):
    ws.replace("pkg/a.py", "x = 1", "x = 2")
    assert (ws.real / "pkg/a.py").read_text().startswith("x = 1")      # real folder untouched


def test_apply_then_undo_restores_real_file(ws):
    ws.replace("pkg/a.py", "x = 1", "x = 2")
    ws.apply_to_real("pkg/a.py")
    assert (ws.real / "pkg/a.py").read_text().startswith("x = 2")
    assert ws.undo() == "restored pkg/a.py"
    assert (ws.real / "pkg/a.py").read_text().startswith("x = 1")
    assert ws.path("pkg/a.py").read_text().startswith("x = 1")


def test_undo_of_new_file_keeps_a_copy(ws):
    ws.create("pkg/new.py", "y = 3\n")
    ck = ws.apply_to_real("pkg/new.py")
    ws.undo()
    assert not (ws.real / "pkg/new.py").exists()
    assert (ck / "created-new.py").read_text() == "y = 3\n"            # moved aside, never deleted


def test_blocked_command_never_reaches_docker(ws, monkeypatch):
    monkeypatch.setattr(ws, "_docker", lambda *a, **k: pytest.fail("docker was called"))
    with pytest.raises(Blocked):
        ws.run_command("rm -rf .")
