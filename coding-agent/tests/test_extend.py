"""Commands, skills and MCP config load from .kaarigar/, and the closer folder wins."""
from pathlib import Path

import pytest

from kaarigar import extend

DEMO = Path(__file__).parent.parent / "demo" / "kirana"


def test_demo_commands_and_skills_load(monkeypatch, tmp_path):
    monkeypatch.setenv("KAARIGAR_HOME", str(tmp_path))
    assert set(extend.load_commands(DEMO)) == {"review", "explain"}
    assert set(extend.load_skills(DEMO)) == {"write-tests", "python-style"}
    assert "examples.md" in extend.load_skills(DEMO)["write-tests"].load()


def test_command_args_fill_the_template():
    cmd = extend.load_commands(DEMO)["explain"]
    assert "kirana/bill.py" in cmd.expand("kirana/bill.py")
    with pytest.raises(ValueError, match="<path>"):
        cmd.expand("")


def test_project_beats_user(monkeypatch, tmp_path):
    (tmp_path / "commands").mkdir()
    (tmp_path / "commands" / "review.md").write_text("---\ndescription: mine\n---\nuser version")
    (tmp_path / "commands" / "standup.md").write_text("---\ndescription: daily\n---\nwhat changed?")
    monkeypatch.setenv("KAARIGAR_HOME", str(tmp_path))
    cmds = extend.load_commands(DEMO)
    assert cmds["review"].source == "project" and cmds["standup"].source == "user"


def test_skill_files_cannot_escape():
    skill = extend.load_skills(DEMO)["write-tests"]
    with pytest.raises(ValueError):
        skill.file("../../mcp.json")


def test_mcp_config(monkeypatch):
    monkeypatch.setenv("KAARIGAR_HOME", str(DEMO.parent.parent / "examples" / "kaarigar-home"))
    servers = extend.load_servers(DEMO)
    assert servers["kirana-ops"].ask and servers["kirana-ops"].run
    assert servers["deepwiki"].url.startswith("https://") and not servers["deepwiki"].ask
