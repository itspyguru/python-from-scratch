"""Back up a folder to Google Drive (only changed files) and log every run to a Google Sheet.

Run:  python backup.py demo_folder
"""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import gspread
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# drive.file = only files this app creates; spreadsheets = read/write sheets
SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/spreadsheets",
]
FOLDER_MIME = "application/vnd.google-apps.folder"
STATE = Path("state.json")


def login():
    creds = None
    if Path("token.json").exists():
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
        creds = flow.run_local_server(port=0)
    Path("token.json").write_text(creds.to_json())
    return creds


def md5(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


def get_folder(drive, name, parent=None):
    q = f"name = '{name}' and mimeType = '{FOLDER_MIME}' and trashed = false"
    if parent:
        q += f" and '{parent}' in parents"
    found = drive.files().list(q=q, fields="files(id)").execute()["files"]
    if found:
        return found[0]["id"]
    body = {"name": name, "mimeType": FOLDER_MIME, "parents": [parent] if parent else []}
    return drive.files().create(body=body, fields="id").execute()["id"]


def upload(drive, path, parent, file_id=None):
    media = MediaFileUpload(str(path), resumable=True)
    if file_id:
        return drive.files().update(fileId=file_id, media_body=media, fields="id").execute()["id"]
    body = {"name": path.name, "parents": [parent]}
    return drive.files().create(body=body, media_body=media, fields="id").execute()["id"]


def backup(drive, source):
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    root = get_folder(drive, f"Backup - {source.name}")
    folder_ids = {Path("."): root}
    uploaded, size = 0, 0
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if path.is_dir():
            folder_ids[rel] = get_folder(drive, path.name, folder_ids[rel.parent])
            continue
        key, digest = str(rel), md5(path)
        old = state.get(key)
        if old and old["md5"] == digest:
            continue
        file_id = upload(drive, path, folder_ids[rel.parent], old["id"] if old else None)
        state[key] = {"id": file_id, "md5": digest}
        uploaded += 1
        size += path.stat().st_size
        print("uploaded", rel)
    STATE.write_text(json.dumps(state, indent=2))
    return uploaded, size


def log_run(creds, source, uploaded, size):
    gc = gspread.authorize(creds)
    title = "Backup log"
    try:
        sheet = gc.open(title)
    except gspread.SpreadsheetNotFound:
        sheet = gc.create(title)
        sheet.sheet1.append_row(["Date", "Folder", "Files uploaded", "Size (KB)"])
        sheet.sheet1.format("A1:D1", {"textFormat": {"bold": True}})
    when = datetime.now().strftime("%Y-%m-%d %H:%M")
    sheet.sheet1.append_row([when, source.name, uploaded, round(size / 1024, 1)])
    return sheet.url


if __name__ == "__main__":
    source = Path(sys.argv[1] if len(sys.argv) > 1 else "demo_folder")
    creds = login()
    drive = build("drive", "v3", credentials=creds)
    uploaded, size = backup(drive, source)
    print(f"{uploaded} changed file(s) uploaded")
    print("log:", log_run(creds, source, uploaded, size))
