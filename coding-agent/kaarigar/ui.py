"""Kaarigar's look. Everything you see in the terminal is drawn here, nothing else prints.

The idea (the same one every polished agent CLI uses): finished things scroll up as normal text, and ONE live
region at the bottom redraws ~12 times a second: the streaming reply, the running tool, the crew of sub-agents
and the spinner. Rich draws it, prompt_toolkit reads your keys.
"""
import difflib
import math
import time
from dataclasses import dataclass, field

from rich.console import Console, Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from pydantic_ai.usage import RunUsage

# ---------------------------------------------------------------------------------- identity
# Kaarigar (कारीगर) = a master craftsman. The look is a workshop at dusk: kesar orange on kajal black.
SAFFRON = "#ff9f43"   # kesar   - the accent: logo, prompt, spinner, approval boxes
TEAL = "#2bb3a3"      # neem    - tools and helpers at work
LEAF = "#7bd88f"      # patta   - success, added lines
HALDI = "#ffd166"     # haldi   - warnings, blocked commands
CHILLI = "#ff6b6b"    # mirchi  - errors, removed lines
ASH = "#7f8c8d"       # raakh   - quiet text
INK = "#e8e6e3"       # the words
GRADIENT = ["#ffd166", "#ffb454", "#ff9f43", "#ff8a4c", "#ff7657", "#ff6b6b"]   # haldi → kesar → mirchi
PROMPT = "▸"
TAGLINE = "measures twice, edits once"
SPIN = "◜◠◝◞◡◟"                       # the chisel turn: an arc going round
SPARK = "✦"                           # Kaarigar speaking
VERBS = ["Measuring twice", "Chiselling", "Sanding", "Planing", "Soldering", "Tightening the nuts", "Polishing",
         "Filing", "Hammering", "Levelling", "Sharpening chisels", "Oiling the hinges", "Checking the joints",
         "Marking with chalk", "Squaring up", "Fitting the joint"]
MASCOT = ["    ✦     ", "▄▄▄▄▄▄▄▄▄ ", " ▀██████▀▀", "   ████   ", " ▄██████▄ "]   # the anvil, with a spark
WORDMARK = ["█▄▀ ▄▀█ ▄▀█ █▀█ █ █▀▀ ▄▀█ █▀█", "█ █ █▀█ █▀█ █▀▄ █ █▄█ █▀█ █▀▄"]
SAY = {   # the voice: a calm workshop master, short and plain
    "stopped": "Tools down. Nothing half-done reached your files. What should I do instead?",
    "clean": "The workbench is clean: nothing has changed yet.",
    "no_plan": "No plan on the board yet.",
    "bye": "Workshop closed",
    "shelf": "on the shelf",
}
DOLLAR_TO_RUPEE = 88

console = Console(highlight=False)


def tokens(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def shimmer(word: str, t: float, base: str = SAFFRON) -> Text:
    """A light that sweeps across the word, so the spinner never looks frozen."""
    pos = (t * 14) % (len(word) + 8) - 4
    out = Text()
    for i, ch in enumerate(word):
        out.append(ch, style=f"bold {INK}" if abs(i - pos) < 1.6 else base)
    return out


# ---------------------------------------------------------------------------------- the pieces
def short_path(p: str) -> str:
    from pathlib import Path
    p = str(Path(p)).replace(str(Path.home()), "~")
    return p if len(p) <= 48 else "…/" + "/".join(p.split("/")[-3:])


def gradient(line: str) -> Text:
    """Colour a line left to right, haldi → kesar → mirchi."""
    out = Text()
    n = max(len(line) - 1, 1)
    for i, ch in enumerate(line):
        out.append(ch, style=f"bold {GRADIENT[round(i / n * (len(GRADIENT) - 1))]}")
    return out


def banner(project: str, model: str) -> Panel:
    """The anvil, the wordmark, and where you are."""
    art = Table.grid(padding=(0, 2))
    art.add_column()
    art.add_column()
    right = [Text(""), gradient(WORDMARK[0]), gradient(WORDMARK[1]), Text(""),
             Text.assemble((TAGLINE, f"italic {INK}"), ("  ·  fixes your Python, never deletes it", ASH))]
    for m, r in zip(MASCOT, right):
        art.add_row(Text(m, style=HALDI if SPARK in m else SAFFRON), r)
    info = Text.assemble(("\nproject  ", ASH), (short_path(project), INK), ("\nmodel    ", ASH), (model, INK),
                         ("\nsandbox  ", ASH), ("docker · no network · your files change only when you say yes", INK),
                         ("\n\n/help  commands   esc  stop   ctrl+d  close the workshop", ASH))
    return Panel(Group(art, info), border_style=SAFFRON, padding=(1, 2), expand=False)


TOOL_LABELS = {"read_file": "Read", "search": "Search", "list_files": "List", "run_tests": "Test",
               "replace_in_file": "Edit", "create_file": "Create", "run_command": "Run", "delegate": "Crew",
               "show_diff": "Diff", "plan": "Plan", "todo_done": "Tick", "load_skill": "Skill",
               "read_skill_file": "Skill file"}


def short_tool(name: str, args: dict) -> str:
    """read_file + {path: x} -> 'Read x', for the crew panel."""
    label = TOOL_LABELS.get(name, name.replace("_", " "))
    detail = next(iter(args.values()), "") if args else ""
    return f"{label} {detail}".strip()


def tool_head(name: str, args: dict) -> Text:
    """◆ Read kirana/coupons.py"""
    label = TOOL_LABELS.get(name, name)
    detail = (args.get("path") or args.get("text") or args.get("command") or args.get("target") or args.get("name")
              or args.get("question") or args.get("code") or args.get("item") or "")
    if name == "read_file" and args.get("start"):
        detail += f":{args['start']}-{args.get('end') or ''}"
    if name == "delegate":
        detail = ", ".join(j.get("role", "?") for j in args.get("jobs", []))
    return Text.assemble(("\n◆ ", TEAL), (label, f"bold {INK}"), (" " + str(detail) if detail else "", ASH))


def tool_tail(name: str, content, failed: bool = False) -> Text:
    """  └ 31 lines"""
    s = str(content)
    if s.startswith("BLOCKED"):
        return Text.assemble(("  └ ", ASH), ("⛔ " + s[9:].splitlines()[0][:105], HALDI))
    if failed:
        msg = s.splitlines()[0][:110] if s else "failed"
        return Text.assemble(("  └ ", ASH), ("✗ " + msg, CHILLI))
    if name == "read_file":
        msg = f"{len(s.splitlines())} lines"
    elif name == "search":
        msg = f"{len(s.splitlines())} hits" if s.strip() and not s.startswith("no ") else "no hits"
    elif name == "run_tests":
        last = s.strip().splitlines()[-1] if s.strip() else ""
        ok = s.startswith("PASS")
        return Text.assemble(("  └ ", ASH), (last.strip("= ")[:100], LEAF if ok else CHILLI))
    else:
        lines = [l.strip().lstrip("#").strip() for l in s.strip().splitlines() if l.strip().lstrip("#").strip()]
        msg = lines[0][:100] if lines else "done"
        if name == "load_skill":
            msg = f"loaded ({len(s.splitlines())} lines)"
    return Text.assemble(("  └ ", ASH), (msg, ASH))


def diff_view(path: str, before: str, after: str) -> Panel:
    """A coloured diff with real line numbers on both sides, like a code review."""
    a, b = before.splitlines(), after.splitlines()
    grid = Table.grid(padding=(0, 1))
    grid.add_column(justify="right", style=ASH)
    grid.add_column(justify="right", style=ASH)
    grid.add_column()
    added = removed = 0
    for group in difflib.SequenceMatcher(None, a, b).get_grouped_opcodes(2):
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                for k in range(i2 - i1):
                    grid.add_row(str(i1 + k + 1), str(j1 + k + 1), Text("  " + a[i1 + k], style=ASH))
            if tag in ("replace", "delete"):
                for k in range(i1, i2):
                    removed += 1
                    grid.add_row(str(k + 1), "", Text("- " + a[k], style=f"{INK} on #4a1d1d"))
            if tag in ("replace", "insert"):
                for k in range(j1, j2):
                    added += 1
                    grid.add_row("", str(k + 1), Text("+ " + b[k], style=f"{INK} on #1d4a2b"))
        grid.add_row("", "", Text("  ⋯", style=ASH))
    title = Text.assemble((path, f"bold {INK}"), (f"  +{added}", LEAF), (f" -{removed}", CHILLI))
    return Panel(grid, title=title, title_align="left", border_style=ASH, padding=(0, 1))


def todo_view(todos: list[str], done: set[int]) -> Text:
    out = Text()
    for i, t in enumerate(todos):
        if i in done:
            out.append("  ☑ ", LEAF).append(t, f"{ASH} strike")
        elif i == min(set(range(len(todos))) - done, default=-1):
            out.append("  ☐ ", SAFFRON).append(t, f"bold {INK}")
        else:
            out.append("  ☐ ", ASH).append(t, INK)
        out.append("\n")
    out.rstrip()
    return out


# ---------------------------------------------------------------------------------- the crew panel
@dataclass
class Member:
    role: str
    brief: str
    started: float = field(default_factory=time.time)
    tool: str = "thinking"
    calls: int = 0
    tin: int = 0
    tout: int = 0
    state: str = "running"      # running | done | failed | stopped
    finished: float | None = None
    note: str = ""

    @property
    def secs(self) -> float:
        return (self.finished or time.time()) - self.started


ROLE_COLOURS = {"explorer": TEAL, "tester": SAFFRON, "reviewer": "#b39ddb"}


@dataclass
class Crew:
    """The live table of sub-agents. Running rows spin; finished rows fold to one line."""
    price: tuple[float, float]
    members: list[Member] = field(default_factory=list)
    spent: RunUsage = field(default_factory=RunUsage)   # every finished helper's tokens, folded into the lead's

    def cost(self, m: Member) -> float:
        return m.tin * self.price[0] + m.tout * self.price[1]

    def row(self, m: Member, t: float) -> Text:
        colour = ROLE_COLOURS.get(m.role, TEAL)
        mark = {"done": ("✓", LEAF), "failed": ("✗", CHILLI), "stopped": ("■", ASH)}.get(
            m.state, (SPIN[int(t * 10) % len(SPIN)], colour))
        line = Text.assemble(("  " + mark[0] + " ", mark[1]), (f"{m.role:<9}", f"bold {colour}"))
        w = max(14, min(36, console.width - 82))     # the brief shrinks on narrow terminals, numbers never wrap
        if m.state == "running":
            line.append(f"{m.brief[:w]:<{w}} ", INK).append(f"{m.tool[:24]:<24} ", ASH)
        else:
            line.append(f"{(m.note or m.brief)[:w + 25]:<{w + 25}} ", INK if m.state == "done" else CHILLI)
        line.append(f"{m.secs:5.1f}s  ", ASH).append(f"↑{tokens(m.tin):>6} ↓{tokens(m.tout):>5}  ", ASH)
        line.append(f"{m.calls:>2} tools  ", ASH).append(f"${self.cost(m):.4f}", ASH)
        return line

    def total(self) -> Text:
        tin, tout = sum(m.tin for m in self.members), sum(m.tout for m in self.members)
        running = sum(m.state == "running" for m in self.members)
        c = sum(self.cost(m) for m in self.members)
        head = f"{running} running" if running else f"{len(self.members)} finished"
        return Text.assemble(("  ─ crew ", ASH), (head, f"bold {INK}"), (
            f" · ↑{tokens(tin)} ↓{tokens(tout)} · {sum(m.calls for m in self.members)} tools · "
            f"${c:.4f} (₹{c * DOLLAR_TO_RUPEE:.2f})", ASH))

    def render(self, t: float) -> Group:
        return Group(*[self.row(m, t) for m in self.members], self.total())


# ---------------------------------------------------------------------------------- the live region
class Screen:
    """Owns the one Live region. Call .print() for anything that should stay on screen."""

    def __init__(self, price: tuple[float, float]):
        self.price = price
        self.live: Live | None = None
        self.stream = ""            # the reply being typed right now
        self.active: Text | None = None
        self.crew: Crew | None = None
        self.busy_since = 0.0
        self.verb = VERBS[0]
        self.tin = self.tout = 0    # finished tokens this turn (the lead + finished crews)

    # what the live region shows, redrawn every tick
    def __rich__(self):
        t = time.time()
        parts = []
        if self.stream:
            tail = "\n".join(self.stream.splitlines()[-14:])    # only the newest lines live; the rest prints when done
            g = Table.grid(padding=(0, 1))
            g.add_column(width=1)
            g.add_column()
            g.add_row(Text(SPARK, SAFFRON), Markdown(tail))
            parts.append(g)
        if self.active is not None:
            parts.append(self.active)
        if self.crew:
            parts.append(self.crew.render(t))
        tin = self.tin + (sum(m.tin for m in self.crew.members if m.state == "running") if self.crew else 0)
        tout = self.tout + (sum(m.tout for m in self.crew.members if m.state == "running") if self.crew else 0)
        secs = t - self.busy_since
        verb = VERBS[int(secs // 4 + self.busy_since) % len(VERBS)]     # a new verb every 4 s
        spin = Text.assemble((SPIN[int(t * 10) % len(SPIN)] + " ", SAFFRON), shimmer(verb + "…", t),
                             (f"  {secs:.0f}s · ↑ {tokens(tin)} ↓ {tokens(tout)} · esc to stop", ASH))
        parts.append(Text(""))
        parts.append(spin)
        return Group(*parts)

    def start(self):
        self.busy_since = time.time()
        self._live()

    def _live(self):
        # always a NEW Live: a restarted one remembers its old height and would move up over lines printed meanwhile
        self.live = Live(self, console=console, refresh_per_second=12, transient=True)
        self.live.start()

    def stop(self):
        if self.live:
            self.live.stop()
            self.live = None

    def pause(self):
        """Stop drawing (to ask you something), keeping the timer."""
        self.stop()
        self.paused = True

    def resume(self):
        if getattr(self, "paused", False):
            self.paused = False
            self._live()

    def print(self, *things):
        (self.live.console if self.live else console).print(*things)

    # the reply streams in the live region, then is printed for good when the model moves on
    def text_delta(self, s: str):
        self.stream += s

    def flush_text(self):
        if self.stream.strip():
            g = Table.grid(padding=(0, 1))
            g.add_column(width=1)
            g.add_column()
            g.add_row(Text(SPARK, SAFFRON), Markdown(self.stream.strip()))
            self.print(g)
            self.print()
        self.stream = ""
