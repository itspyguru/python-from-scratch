"""Kaarigar never deletes your code. This file is the guard for every shell command the model asks for.

Three walls, so one mistake is never enough:
1. There is no delete tool at all. Files change only by an exact search/replace, or by creating a NEW file.
2. Every command is parsed (shlex) and checked against the rules below before it runs.
3. Allowed commands still run only inside a Docker copy of the project, never on your real folder.
"""
import shlex

# programs that delete, move or overwrite files, whatever their arguments
BLOCKED_PROGRAMS = {
    "rm", "rmdir", "unlink", "shred", "mv", "dd", "truncate", "srm", "wipe", "trash", "trash-put",
    "chmod", "chown", "sudo", "su", "mkfs", "fdisk", "kill", "pkill", "killall", "reboot", "shutdown",
    "curl", "wget", "ssh", "scp", "nc",          # no network either (the sandbox has none, this says why)
}
# git sub-commands that throw work away
BLOCKED_GIT = [
    ("clean",), ("reset", "--hard"), ("checkout", "--"), ("checkout", "."), ("restore",), ("stash", "drop"),
    ("stash", "clear"), ("branch", "-D"), ("branch", "-d"), ("push",), ("rm",), ("filter-branch",), ("filter-repo",),
    ("rebase",), ("gc", "--prune=now"), ("reflog", "expire"), ("update-ref", "-d"),
]
SHELL_TRICKS = [">", ">>", "|", ";", "&&", "||", "`", "$(", "&"]   # redirects can truncate; chains can hide a second command
FIND_DELETE = {"-delete", "-exec", "-execdir", "-ok"}
PY_INLINE = {"-c"}   # python -c "import shutil; shutil.rmtree(...)" is a delete in disguise


class Blocked(Exception):
    """The command was refused. The message goes back to the model so it can choose another way."""


def check_command(command: str) -> list[str]:
    """Return the parsed argv if the command is allowed, or raise Blocked with the reason."""
    for t in SHELL_TRICKS:
        if t in command:
            raise Blocked(f"'{t}' is not allowed: run one plain command, no redirects or chains")
    try:
        argv = shlex.split(command)
    except ValueError as e:
        raise Blocked(f"could not parse the command: {e}")
    if not argv:
        raise Blocked("empty command")
    prog = argv[0].rsplit("/", 1)[-1]
    if prog in BLOCKED_PROGRAMS:
        raise Blocked(f"'{prog}' can delete, move or overwrite files, so Kaarigar never runs it")
    if prog == "git":
        rest, args = argv[1:], []
        while rest and rest[0].startswith("-"):            # skip git's own options: -c key=val, -C dir, --no-pager
            rest = rest[2:] if rest[0] in ("-c", "-C") else rest[1:]
        args = rest
        for rule in BLOCKED_GIT:
            if args[:1] == [rule[0]] and all(r in args for r in rule[1:]):
                raise Blocked(f"'git {' '.join(rule)}' throws work away, so Kaarigar never runs it")
    if prog == "find" and FIND_DELETE & set(argv):
        raise Blocked("find with -delete/-exec is not allowed")
    if prog.startswith("python") and PY_INLINE & set(argv):
        raise Blocked("python -c is not allowed: write a file and run that instead")
    if prog in {"sed", "perl"} and any(a.startswith("-i") for a in argv):
        raise Blocked(f"{prog} -i rewrites files in place; use replace_in_file so you can approve it")
    return argv
