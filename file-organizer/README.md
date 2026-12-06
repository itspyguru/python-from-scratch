# Automatic file organizer (pyGuru Build #9)

Sort a messy Downloads folder into `Images/2026-12`, `Documents/2026-11`, ... by file type and month,
put it all back with `--undo`, or keep it sorted live with watchdog.

```bash
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

python make_messy_downloads.py      # makes demo-downloads/ with 28 messy files
python organizer.py demo-downloads              # dry run: only prints the plan
python organizer.py demo-downloads --move       # really moves (writes .organizer-log.json)
python organizer.py demo-downloads --undo       # moves everything back
python organizer.py demo-downloads --watch      # sorts what's there, then every new file

# test --watch with a real download that behaves like Chrome (.crdownload, then rename)
python download_like_chrome.py https://www.python.org/ftp/python/3.13.1/python-3.13.1-embed-amd64.zip demo-downloads
```

With no folder it uses `~/Downloads`. Try it on the demo folder first.

Rules:
- The extension picks the folder (`RULES` dict); names starting with `Screenshot` go to `Screenshots`; unknown → `Other`.
- The month comes from the file's modified time.
- Partial downloads (`.crdownload`, `.part`, `.tmp`, `.download`) and hidden files are skipped; in `--watch` a file is
  moved only once its size stops changing.
- Never overwrites, never deletes: a clash becomes `name (1).ext`. Every move is logged before the next one.

## Run it at login (optional)

- **Linux:** `crontab -e`, add `@reboot /full/path/venv/bin/python /full/path/organizer.py ~/Downloads --watch`
- **Windows:** `schtasks /create /tn "FileOrganizer" /sc onlogon /tr "C:\path\venv\Scripts\pythonw.exe C:\path\organizer.py --watch"`
- **macOS:** a LaunchAgent plist with `RunAtLoad` (or add a small `.command` file to Login Items).

Known limits: the log is rewritten after every move, so 5,000 files take ~15 s; undo after a name clash can swap which
copy gets the `(1)` (both files are kept).
