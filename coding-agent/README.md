# ⚒ Kaarigar: a coding agent for your terminal

*measures twice, edits once.* Fixes your Python and never deletes it.

```bash
venv/bin/python cli.py --demo        # a fresh copy of the buggy kirana shop; try "fix the failing tests"
venv/bin/python cli.py path/to/your/project
venv/bin/python -m pytest tests -q   # 58 tests: destructive commands blocked, undo, extensions
```

It plans, sends read-only helpers in parallel (with a live crew panel showing tokens and cost), asks "May I apply this
edit?" with a line-numbered diff, runs tests in Docker, and keeps a checkpoint so `/undo` works. Esc stops it. Type `/`
for commands. Add your own in `.kaarigar/commands/*.md`, skills in `.kaarigar/skills/<name>/SKILL.md`, and MCP
servers in `.kaarigar/mcp.json` (project) or `~/.config/kaarigar/` (you).

UI beats (each runs on its own): `steps/ui1_stream.py` (streaming), `ui2_spinner.py`, `ui3_blocks.py` (tool rows +
diff), `ui4_approve.py` (menu), `ui5_crew.py` (live sub-agents), `ui6_safety.py` (blocked commands + undo),
`ui7_extend.py` (commands, skills, MCP). Filming: `record/drive.py out.cast` drives the real CLI, `agg` renders it.

## The first spike (agent core)

A small Cursor/Claude-Code-style agent: it reads and searches a project, edits with exact search/replace, asks you
before every edit, runs pytest in a Docker sandbox (no network, no secrets, 512 MB, time limit) and shows the git diff.

```bash
uv venv venv -p 3.12 && uv pip install -p venv/bin/python -r requirements.txt
docker build -t coding-agent-sandbox sandbox_image     # pytest inside, no network at run time
cp .env.example .env                                   # OPENROUTER_API_KEY=..., MODEL=anthropic/claude-haiku-5.5
```

The agent-core steps run on their own, so you can see what each piece does:

| Step | Run | You see |
|---|---|---|
| 1 eyes | `venv/bin/python steps/step1_look.py` | file list, a numbered file, search hits, `../../.env` BLOCKED |
| 2 hands | `venv/bin/python steps/step2_edit.py` | not found / appears 3 times / syntax error refused, then one good edit and its diff |
| 3 proof | `venv/bin/python steps/step3_tests.py` | 5 failed, 5 passed, from inside the Docker sandbox |
| 4 brain (read-only) | `venv/bin/python steps/step4_diagnose.py` | the model explains all 4 bugs with file:line, edits nothing |
| 5 human in the loop | `venv/bin/python steps/step5_approve.py` | first edit refused with a reason, the agent redoes it with a comment |
| 6 the whole agent | `venv/bin/python fix.py demo/kirana` (add `--yes` to auto-approve) | approve each edit, git diff, ALL PASS, tokens and $ |

`demo/kirana/` is our own buggy kirana-billing project (4 bugs, 5 failing tests). The agent works on a copy in
`work/`, never on the original. Runs are logged to `runs/`.
