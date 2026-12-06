"""Automatic file organizer: sort a messy Downloads folder by type and month, undo it, or keep it sorted live."""
import argparse
import json
import shutil
import time
from datetime import datetime
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

RULES = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic"],
    "Documents": [".pdf", ".docx", ".doc", ".txt", ".xlsx", ".pptx", ".csv"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz"],
    "Audio": [".mp3", ".wav", ".m4a"],
    "Videos": [".mp4", ".mkv", ".mov"],
    "Installers": [".exe", ".msi", ".dmg", ".deb", ".apk", ".iso"],
    "Code": [".py", ".js", ".html", ".css", ".json"],
}
# flip it: ".pdf" -> "Documents"
EXT_TO_FOLDER = {ext: folder for folder, exts in RULES.items() for ext in exts}
PARTIAL = {".crdownload", ".part", ".tmp", ".download"}   # still downloading
LOG_NAME = ".organizer-log.json"


def folder_for(file):
    """Which folder should this file go to? e.g. Images/2026-11"""
    if file.name.startswith("Screenshot"):
        kind = "Screenshots"
    else:
        kind = EXT_TO_FOLDER.get(file.suffix.lower(), "Other")
    month = datetime.fromtimestamp(file.stat().st_mtime).strftime("%Y-%m")
    return Path(kind) / month


def safe_target(target):
    """Never overwrite: report.pdf -> report (1).pdf -> report (2).pdf"""
    n = 1
    new = target
    while new.exists():
        new = target.with_name(f"{target.stem} ({n}){target.suffix}")
        n += 1
    return new


def should_skip(file):
    return (not file.is_file()
            or file.name.startswith(".")
            or file.suffix.lower() in PARTIAL)


def load_log(base):
    log_file = base / LOG_NAME
    return json.loads(log_file.read_text(encoding="utf-8")) if log_file.exists() else []


def save_log(base, log):
    (base / LOG_NAME).write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")


def move_one(base, file, dry_run):
    target = safe_target(base / folder_for(file) / file.name)
    print(f"{'[dry run] ' if dry_run else ''}{file.name}  ->  {target.relative_to(base)}")
    if dry_run:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(file), str(target))
    log = load_log(base)                 # write the log after every move, so a crash can't lose it
    log.append({"from": str(file), "to": str(target), "at": datetime.now().isoformat(timespec="seconds")})
    save_log(base, log)


def organize(base, dry_run):
    files = sorted(f for f in base.iterdir() if not should_skip(f))
    for file in files:
        move_one(base, file, dry_run)
    skipped = [f.name for f in base.iterdir() if f.is_file() and f.suffix.lower() in PARTIAL]
    print(f"\n{len(files)} files {'would be moved' if dry_run else 'moved'}, "
          f"{len(skipped)} still downloading: {skipped}")


def undo(base):
    log = load_log(base)
    for entry in reversed(log):          # last move first
        moved, original = Path(entry["to"]), Path(entry["from"])
        if not moved.exists():
            print(f"missing, skipped: {moved.name}")
            continue
        back = safe_target(original)
        shutil.move(str(moved), str(back))
        print(f"{moved.relative_to(base)}  ->  {back.name}")
    # remove the folders we made, only if they are empty now
    ours = set(RULES) | {"Screenshots", "Other"}
    for folder in sorted(base.rglob("*"), reverse=True):
        if folder.is_dir() and folder.relative_to(base).parts[0] in ours and not any(folder.iterdir()):
            folder.rmdir()
    save_log(base, [])
    print(f"\n{len(log)} moves undone")


class NewFileHandler(FileSystemEventHandler):
    def __init__(self, base):
        self.base = base

    def on_created(self, event):
        self.handle(Path(event.src_path))

    def on_moved(self, event):           # Chrome renames x.crdownload -> x when done
        self.handle(Path(event.dest_path))

    def handle(self, file):
        if file.parent != self.base or should_skip(file):
            return
        wait_until_finished(file)
        if file.exists():
            move_one(self.base, file, dry_run=False)


def wait_until_finished(file, seconds=1):
    """A file is finished when its size stops changing."""
    size = -1
    while file.exists() and file.stat().st_size != size:
        size = file.stat().st_size
        time.sleep(seconds)


def watch(base):
    organize(base, dry_run=False)        # sort what is already there
    observer = Observer()
    observer.schedule(NewFileHandler(base), str(base), recursive=False)
    observer.start()
    print(f"\nWatching {base} ... press Ctrl+C to stop")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


def main():
    parser = argparse.ArgumentParser(description="Sort a folder by file type and month")
    parser.add_argument("folder", nargs="?", default=str(Path.home() / "Downloads"))
    parser.add_argument("--move", action="store_true", help="really move (default is a dry run)")
    parser.add_argument("--undo", action="store_true", help="put everything back")
    parser.add_argument("--watch", action="store_true", help="keep sorting new files live")
    args = parser.parse_args()
    base = Path(args.folder).expanduser().resolve()
    if not base.is_dir():
        parser.error(f"folder not found: {base}")

    if args.undo:
        undo(base)
    elif args.watch:
        watch(base)
    else:
        organize(base, dry_run=not args.move)


if __name__ == "__main__":
    main()
