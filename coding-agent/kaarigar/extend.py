"""Teach Kaarigar new tricks without touching its code: commands, skills and MCP servers.

Everything lives in a .kaarigar/ folder. Kaarigar reads two of them, and the closer one wins on a name clash:
    ~/.config/kaarigar/     yours, in every project
    <project>/.kaarigar/    this project's, shared with the team in git

    commands/<name>.md          a slash command: frontmatter (description, args) + a prompt with {arg} holes
    skills/<name>/SKILL.md      a skill: frontmatter (name, description) + instructions, plus any files beside it
    mcp.json                    MCP servers: {"servers": {"name": {"run": [...]} or {"url": "..."}}}

The agent's file tools can't read or edit .kaarigar/, so the model can never rewrite its own rules.
"""
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path



def frontmatter(text: str) -> tuple[dict, str]:
    """A tiny reader for the '---' header: key: value lines, and [a, b] lists. Enough for our files."""
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            v = v.strip()
            meta[k.strip()] = [x.strip() for x in v[1:-1].split(",") if x.strip()] if v.startswith("[") else v
    return meta, m.group(2).strip()


def layers(project: Path) -> list[tuple[str, Path]]:
    """Where to look, weakest first, so a later (closer) layer overwrites an earlier one."""
    user = Path(os.getenv("KAARIGAR_HOME", Path.home() / ".config" / "kaarigar"))
    return [("user", user), ("project", project / ".kaarigar")]


# ------------------------------------------------------------------------------ commands
@dataclass
class Command:
    name: str
    description: str
    args: list[str]
    template: str
    source: str

    def expand(self, line: str) -> str:
        """'/explain kirana/bill.py' -> the prompt with {path} filled in. The last arg takes the rest of the line."""
        words = line.split(maxsplit=len(self.args) - 1) if self.args else []
        values = dict(zip(self.args, words))
        missing = [a for a in self.args if a not in values]
        if missing:
            raise ValueError(f"/{self.name} needs: {' '.join('<' + a + '>' for a in self.args)}")
        return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), self.template)


def load_commands(project: Path) -> dict[str, Command]:
    found = {}
    for source, base in layers(project):
        for f in sorted((base / "commands").glob("*.md")):
            meta, body = frontmatter(f.read_text())
            args = meta.get("args", [])
            found[f.stem] = Command(f.stem, meta.get("description", ""), args if isinstance(args, list) else [args],
                                    body, source)
    return found


# ------------------------------------------------------------------------------ skills
@dataclass
class Skill:
    name: str
    description: str
    folder: Path
    source: str

    def load(self) -> str:
        """The full instructions, plus a list of the extra files the skill brought (read only on demand)."""
        _, body = frontmatter((self.folder / "SKILL.md").read_text())
        extras = [str(p.relative_to(self.folder)) for p in sorted(self.folder.rglob("*"))
                  if p.is_file() and p.name != "SKILL.md"]
        if extras:
            body += "\n\nFiles in this skill (use read_skill_file to open one):\n" + "\n".join(f"- {e}" for e in extras)
        return body

    def file(self, rel: str) -> str:
        p = (self.folder / rel).resolve()
        if self.folder.resolve() not in p.parents:
            raise ValueError(f"{rel} is outside the skill")
        return p.read_text()


def load_skills(project: Path) -> dict[str, Skill]:
    found = {}
    for source, base in layers(project):
        for f in sorted((base / "skills").glob("*/SKILL.md")):
            meta, _ = frontmatter(f.read_text())
            name = meta.get("name", f.parent.name)
            found[name] = Skill(name, meta.get("description", ""), f.parent, source)
    return found


def skills_menu(skills: dict[str, Skill]) -> str:
    """What the model sees up front: one line per skill. The full text costs tokens only when it's loaded."""
    if not skills:
        return ""
    return ("Skills you can load with load_skill when a task matches:\n"
            + "\n".join(f"- {s.name}: {s.description}" for s in skills.values()))


# ------------------------------------------------------------------------------ MCP servers
@dataclass
class Server:
    name: str
    run: list[str] | None = None        # stdio: the command that starts it
    url: str | None = None              # or HTTP: where it listens
    ask: bool = True                    # every call goes through the approval prompt unless the config says false
    env: dict = field(default_factory=dict)
    cwd: Path | None = None
    source: str = ""


def load_servers(project: Path) -> dict[str, Server]:
    found = {}
    for source, base in layers(project):
        f = base / "mcp.json"
        if not f.exists():
            continue
        for name, cfg in json.loads(f.read_text()).get("servers", {}).items():
            env = {k: os.path.expandvars(v) for k, v in cfg.get("env", {}).items()}   # secrets come from your env, not the file
            found[name] = Server(name, cfg.get("run"), cfg.get("url"), cfg.get("ask", True), env, base.resolve(), source)
    return found


def toolset(server: Server):
    """(the raw MCP client, the toolset the agent gets). One per server; tools are named <server>_<tool> so they never clash with ours."""
    from fastmcp.client.transports import StdioTransport
    from pydantic_ai.mcp import MCPToolset

    if server.run:
        prog = sys.executable if server.run[0] == "python" else server.run[0]   # "python" = the one running Kaarigar
        client = StdioTransport(prog, server.run[1:], env={**os.environ, **server.env} if server.env else None,
                                cwd=str(server.cwd))
    else:
        client = server.url
    raw = MCPToolset(client, id=server.name)
    ts = raw.prefixed(server.name.replace("-", "_"))
    return raw, (ts.approval_required() if server.ask else ts)
