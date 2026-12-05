"""kaarigar: a coding agent in your terminal that fixes your Python and never deletes it.

    python cli.py <project>        work on a project (edits reach it only after you say yes)
    python cli.py --demo           a fresh copy of the buggy kirana shop, safe to break
    python cli.py --demo -p "fix the failing tests"     start with a first message
"""
import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from contextlib import AsyncExitStack, contextmanager
from pathlib import Path

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")   # our screen, our banner

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.input import create_input
from prompt_toolkit.keys import Keys
from prompt_toolkit.shortcuts.choice_input import ChoiceInput
from prompt_toolkit.styles import Style
from pydantic_ai import Agent, DeferredToolRequests, DeferredToolResults, ToolDenied
from pydantic_ai.messages import (FunctionToolCallEvent, FunctionToolResultEvent, PartDeltaEvent, PartStartEvent,
                                  RetryPromptPart, TextPart, TextPartDelta)
from pydantic_ai.usage import RunUsage
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from kaarigar import extend, ui
from kaarigar.team import MODEL_NAME, Deps, lead
from kaarigar.workspace import Workspace

HERE = Path(__file__).parent
BUILTIN = {"help": "what you can type", "cost": "tokens and money spent so far", "clear": "forget this conversation",
           "diff": "everything Kaarigar changed", "undo": "put back the last applied change", "todos": "the plan",
           "skills": "skills Kaarigar can load", "mcp": "MCP servers and their tools", "exit": "leave"}


def prices() -> tuple[float, float]:
    """$ per input and output token, from OpenRouter's public price list."""
    try:
        with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=10) as r:
            m = next(m for m in json.load(r)["data"] if m["id"] == MODEL_NAME)
        return float(m["pricing"]["prompt"]), float(m["pricing"]["completion"])
    except Exception:
        return 1e-6, 5e-6        # offline: a safe over-estimate


@contextmanager
def esc_stops(task: asyncio.Task):
    """While the model works, Esc (or Ctrl+C) cancels it. prompt_toolkit reads the raw keys for us."""
    if not sys.stdin.isatty():
        yield
        return
    inp = create_input()

    def on_keys():
        for k in inp.read_keys() + inp.flush_keys():
            if k.key in (Keys.Escape, Keys.ControlC):
                task.cancel()

    with inp.raw_mode(), inp.attach(on_keys):
        yield


class Menu(ChoiceInput):
    """prompt_toolkit's numbered menu, wiped when you answer: we print one clean line of our own instead."""

    def _create_application(self):
        app = super()._create_application()
        app.erase_when_done = True
        return app


class Slash(Completer):
    """Type / and the commands pop up with what they do."""

    def __init__(self, app):
        self.app = app

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        if not text.startswith("/") or " " in text:
            return
        for name, desc in self.app.command_list():
            if name.startswith(text[1:]):
                yield Completion("/" + name, start_position=-len(text), display="/" + name, display_meta=desc)


class App:
    def __init__(self, project: Path, sandbox: Path):
        self.project = project
        self.ws = Workspace.from_project(project, sandbox, real=True)
        self.price = prices()
        self.screen = ui.Screen(self.price)
        self.commands = extend.load_commands(project)
        self.skills = extend.load_skills(project)
        self.servers = extend.load_servers(project)
        self.mcp = {name: extend.toolset(s) for name, s in self.servers.items()}   # name -> (raw, toolset)
        self.mcp_status: dict[str, str] = {}
        self.deps = Deps(self.ws, self.screen, self.skills,
                         crew_toolsets=[ts for n, (_, ts) in self.mcp.items() if not self.servers[n].ask])
        self.history = []
        self.usage = RunUsage()      # the whole session
        self.always: set[str] = set()   # tools you said "don't ask again" for

    def command_list(self):
        return list(BUILTIN.items()) + [(c.name, c.description) for c in self.commands.values()]

    def cost(self, u: RunUsage) -> float:
        return u.input_tokens * self.price[0] + u.output_tokens * self.price[1]

    def toolbar(self):
        u = self.usage
        n_tools = sum(len(v) for v in self.mcp_tools.values()) if hasattr(self, "mcp_tools") else 0
        return HTML(f" <b>⚒ kaarigar</b>  {MODEL_NAME.split('/')[-1]} · {self.project.name} · sandbox ✓ · "
                    f"↶ {len(self.ws.checkpoints())} · ↑{ui.tokens(u.input_tokens)} ↓{ui.tokens(u.output_tokens)} · "
                    f"${self.cost(u):.4f} · {len(self.skills)} skills · {n_tools} mcp tools ")

    # -------------------------------------------------------------------------- one turn of the conversation
    async def turn(self, prompt: str):
        s = self.screen
        turn_usage = RunUsage()
        results = None
        names: dict[str, str] = {}
        s.tin = s.tout = 0
        stopped = False
        s.start()
        try:
            while True:
                task = asyncio.current_task()
                with esc_stops(task):
                    result = await self.stream(prompt, results, turn_usage, names)
                self.history = result.all_messages()
                if not isinstance(result.output, DeferredToolRequests):
                    break
                s.pause()
                results = DeferredToolResults()
                for call in result.output.approvals:
                    results.approvals[call.tool_call_id] = await self.approve(call)
                prompt = None
                s.resume()
        except asyncio.CancelledError:
            s.flush_text()
            s.print(Text("■ " + ui.SAY["stopped"], ui.HALDI))
            stopped = True
            asyncio.current_task().uncancel()
        finally:
            s.crew = None
            s.stop()
            self.usage.incr(turn_usage)
        secs = time.time() - s.busy_since
        ui.console.print(Text(f"  {'■' if stopped else '✓'} {secs:.0f}s · ↑{ui.tokens(turn_usage.input_tokens)} ↓{ui.tokens(turn_usage.output_tokens)}"
                              f" · {turn_usage.requests} calls · ${self.cost(turn_usage):.4f}", ui.ASH))
        ui.console.print()

    async def stream(self, prompt, results, usage, names):
        """Run the lead, drawing text as it streams and every tool call as it happens."""
        s = self.screen
        toolsets = [ts for _, ts in self.mcp.values()]
        async with lead.iter(prompt, deps=self.deps, message_history=self.history, deferred_tool_results=results,
                             usage=usage, toolsets=toolsets) as run:
            async for node in run:
                if Agent.is_model_request_node(node):
                    async with node.stream(run.ctx) as events:
                        async for ev in events:
                            if isinstance(ev, PartStartEvent) and isinstance(ev.part, TextPart):
                                s.text_delta(ev.part.content)
                            elif isinstance(ev, PartDeltaEvent) and isinstance(ev.delta, TextPartDelta):
                                s.text_delta(ev.delta.content_delta)
                    s.tin, s.tout = usage.input_tokens, usage.output_tokens
                elif Agent.is_call_tools_node(node):
                    s.flush_text()
                    async with node.stream(run.ctx) as events:
                        async for ev in events:
                            if isinstance(ev, FunctionToolCallEvent):
                                if ev.part.tool_call_id in names:     # an approved call coming back: already shown
                                    continue
                                names[ev.part.tool_call_id] = ev.part.tool_name
                                head = ui.tool_head(ev.part.tool_name, ev.part.args_as_dict())
                                if ev.part.tool_name == "delegate":
                                    s.print(head)
                                else:
                                    s.active = head
                            elif isinstance(ev, FunctionToolResultEvent):
                                self.show_result(ev, names)
                    s.tin, s.tout = usage.input_tokens, usage.output_tokens
            s.flush_text()
            return run.result

    def show_result(self, ev, names):
        s = self.screen
        name = names.get(ev.tool_call_id, "?")
        failed = isinstance(ev.part, RetryPromptPart)
        content = ev.part.model_response() if failed else ev.part.content
        if s.active is not None:
            s.print(s.active)
            s.active = None
        elif name not in ("delegate", "plan", "todo_done"):
            s.print(ui.tool_head(name, {}))       # a call that waited for approval: name it again above its result
        if name in ("plan", "todo_done") and not failed:
            s.print(ui.todo_view(self.deps.todos, self.deps.done))
        elif name == "delegate":
            pass                      # the crew panel already folded into lines
        else:
            s.print(ui.tool_tail(name, content, failed or str(content).startswith("BLOCKED")))

    # -------------------------------------------------------------------------- the approval prompt
    async def approve(self, call):
        args = call.args_as_dict()
        name = call.tool_name
        if name in self.always:
            return True
        if name == "replace_in_file":
            try:
                before, after = self.ws.preview_replace(args["path"], args["old"], args["new"])
            except (ValueError, SyntaxError) as e:
                return ToolDenied(f"that edit would fail: {e}")
            ui.console.print(ui.diff_view(args["path"], before, after))
            what = f"May I apply this edit to {args['path']}?"
        elif name == "create_file":
            ui.console.print(Panel(Syntax(args.get("content", ""), "python", line_numbers=True, theme="ansi_dark"),
                                   title=f"new file {args.get('path')}", title_align="left", border_style=ui.LEAF))
            what = f"May I create {args.get('path')}?"
        else:   # an MCP tool
            ui.console.print(Panel(Text(json.dumps(args, indent=2, ensure_ascii=False), ui.INK),
                                   title=f"MCP tool {name}", title_align="left", border_style=ui.TEAL))
            what = f"May I call {name}?"
        if args.get("why"):
            ui.console.print(Text("  why: " + args["why"], ui.ASH))
        style = Style.from_dict({"selected-option": f"bold {ui.SAFFRON}", "frame.border": ui.SAFFRON})
        menu = Menu(message=what, options=[
            ("yes", "Yes, go ahead"), ("always", f"Yes, and stop asking about {name} today"),
            ("no", "No, I'll tell you what to do instead")], style=style, show_frame=True)
        pick = await asyncio.to_thread(menu.prompt)
        if pick == "always":
            self.always.add(name)
        if pick == "no":
            told = await PromptSession().prompt_async(HTML(f"<style fg='{ui.SAFFRON}'>  what instead? </style>"))
            ui.console.print(Text("  ✗ no: " + (told or "ask me first"), ui.CHILLI))
            return ToolDenied(told or "The user said no. Ask them what they want.")
        ui.console.print(Text("  ✓ yes" + (f", and no more asking about {name} today" if pick == "always" else ""), ui.LEAF))
        return True

    # -------------------------------------------------------------------------- slash commands
    async def slash(self, line: str) -> bool:
        name, _, rest = line[1:].partition(" ")
        c = ui.console
        if name == "help":
            t = Table.grid(padding=(0, 2))
            for n, d in BUILTIN.items():
                t.add_row(Text("/" + n, ui.SAFFRON), Text(d, ui.INK))
            for cmd in self.commands.values():
                t.add_row(Text("/" + cmd.name + "".join(f" <{a}>" for a in cmd.args), ui.TEAL),
                          Text(f"{cmd.description}  ({cmd.source})", ui.INK))
            c.print(Panel(t, title="commands", title_align="left", border_style=ui.ASH))
            c.print(Text("  esc stops the agent · your own commands live in .kaarigar/commands/", ui.ASH))
        elif name == "cost":
            u = self.usage
            d = self.cost(u)
            c.print(Text(f"  {u.requests} model calls · ↑ {u.input_tokens:,} in · ↓ {u.output_tokens:,} out · "
                         f"${d:.4f} (₹{d * ui.DOLLAR_TO_RUPEE:.2f}) · {MODEL_NAME}", ui.INK))
        elif name == "clear":
            self.history = []
            c.clear()
            c.print(ui.banner(str(self.project), MODEL_NAME))
        elif name == "diff":
            changed = subprocess.run(["git", "diff", "--name-only"], cwd=self.ws.root, capture_output=True, text=True).stdout.split()
            changed += subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=self.ws.root,
                                      capture_output=True, text=True).stdout.split()
            if not changed:
                c.print(Text("  " + ui.SAY["clean"], ui.ASH))
            for f in changed:
                before = subprocess.run(["git", "show", f"HEAD:{f}"], cwd=self.ws.root, capture_output=True, text=True).stdout
                c.print(ui.diff_view(f, before, self.ws.path(f).read_text()))
        elif name == "undo":
            c.print(Text("  ↶ " + self.ws.undo(), ui.SAFFRON))
        elif name == "todos":
            c.print(ui.todo_view(self.deps.todos, self.deps.done) if self.deps.todos else Text("  " + ui.SAY["no_plan"], ui.ASH))
        elif name == "skills":
            for sk in self.skills.values():
                c.print(Text.assemble(("  ✦ ", ui.TEAL), (sk.name, f"bold {ui.INK}"), (f"  {sk.description}", ui.ASH),
                                      (f"  ({sk.source})", ui.ASH)))
        elif name == "mcp":
            for n, srv in self.servers.items():
                ok = self.mcp_status.get(n, "?")
                c.print(Text.assemble(("  ● ", ui.LEAF if ok == "connected" else ui.CHILLI), (n, f"bold {ui.INK}"),
                                      (f"  {ok} · {'stdio: ' + ' '.join(srv.run) if srv.run else srv.url} · "
                                       f"{'asks first' if srv.ask else 'trusted'} ({srv.source})", ui.ASH)))
                for t in self.mcp_tools.get(n, []):
                    c.print(Text.assemble(("      └ ", ui.ASH), (f"{n.replace('-', '_')}_{t.name}", ui.TEAL),
                                          (f"  {(t.description or '').splitlines()[0][:70]}", ui.ASH)))
        elif name == "exit":
            return False
        elif name in self.commands:
            try:
                prompt = self.commands[name].expand(rest)
            except ValueError as e:
                c.print(Text("  " + str(e), ui.CHILLI))
                return True
            c.print(Text(f"  /{name} → {prompt.splitlines()[0][:90]}…", ui.ASH))
            await self.turn(prompt)
        else:
            c.print(Text(f"  no command /{name}. /help lists them.", ui.CHILLI))
        return True

    # -------------------------------------------------------------------------- the loop
    async def main(self, first: str | None):
        async with AsyncExitStack() as stack:
            self.mcp_tools = {}
            for n, (raw, _) in self.mcp.items():          # start each MCP server once, for the whole session
                try:
                    await stack.enter_async_context(raw)
                    self.mcp_tools[n] = await raw.list_tools()
                    for t in self.mcp_tools[n]:              # the tool row says which server it came from
                        ui.TOOL_LABELS[f"{n.replace('-', '_')}_{t.name}"] = f"{n} · {t.name}"
                    self.mcp_status[n] = "connected"
                except Exception as e:
                    self.mcp_status[n] = f"failed: {e}"[:60]
            self.mcp = {n: v for n, v in self.mcp.items() if self.mcp_status[n] == "connected"}
            ui.console.print(ui.banner(str(self.project), MODEL_NAME))
            if self.commands or self.skills or self.servers:
                ui.console.print(Text(f"  {ui.SAY['shelf']}: {len(self.commands)} commands · {len(self.skills)} skills · "
                                      f"{len(self.mcp)} MCP servers ({sum(len(v) for v in self.mcp_tools.values())} tools)", ui.ASH))
            ui.console.print()
            session = PromptSession(completer=Slash(self), complete_while_typing=True, bottom_toolbar=self.toolbar,
                                    style=Style.from_dict({"bottom-toolbar": "bg:#2b2d31 #c8c6c3 noreverse",
                                                           "placeholder": "#6b6f76"}))
            while True:
                if first:
                    line, first = first, None
                    ui.console.print(Text.assemble((ui.PROMPT + " ", f"bold {ui.SAFFRON}"), (line, ui.INK)))
                else:
                    try:
                        line = (await session.prompt_async(HTML(f"<style fg='{ui.SAFFRON}'><b>{ui.PROMPT} </b></style>"),
                                                           placeholder=HTML("fix the failing tests  ·  /help"))).strip()
                    except (EOFError, KeyboardInterrupt):
                        break
                if not line:
                    continue
                if line.startswith("/"):
                    if not await self.slash(line):
                        break
                else:
                    await self.turn(line)
        u = self.usage
        ui.console.print(Text(f"{ui.SAY['bye']} · {u.requests} calls · ${self.cost(u):.4f} · checkpoints in "
                              + ui.short_path(f"{self.project}/.kaarigar/checkpoints"), ui.ASH))


def main():
    ap = argparse.ArgumentParser(description="kaarigar: a coding agent that never deletes your code")
    ap.add_argument("project", nargs="?", type=Path)
    ap.add_argument("--demo", action="store_true", help="work on a fresh copy of demo/kirana")
    ap.add_argument("-p", "--prompt", help="first message")
    a = ap.parse_args()
    if a.demo:
        os.environ.setdefault("KAARIGAR_HOME", str(HERE / "examples" / "kaarigar-home"))   # the free remote MCP servers
        project = HERE / "work" / "kirana"
        if project.exists():
            shutil.rmtree(project)        # only our own demo copy under work/
        shutil.copytree(HERE / "demo" / "kirana", project, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    elif a.project:
        project = a.project.resolve()
    else:
        ap.error("give a project folder, or --demo")
    app = App(project, HERE / "work" / f"sandbox-{project.name}")
    asyncio.run(app.main(a.prompt))


if __name__ == "__main__":
    main()
