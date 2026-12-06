# Automate Google Drive + Google Sheets with Python

`backup.py` copies a folder to Google Drive, including subfolders. It uploads only the files that changed
(it compares md5 hashes and remembers them in `state.json`), and it updates files instead of making copies.
Every run is logged as a row in a Google Sheet. Run it every day with cron or Windows Task Scheduler.

Built with `google-api-python-client`, `google-auth-oauthlib` and `gspread`, using the safe `drive.file`
scope: the app only sees the files it created.

## Run it

1. Google Cloud: create a project, enable the **Google Drive API** and **Google Sheets API**, set up the
   OAuth consent screen (add yourself as a test user), create an OAuth **Desktop** client and download it
   as `credentials.json` into this folder.
2. Install and run:

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python backup.py demo_folder   # or any folder path
```

The first run opens your browser to sign in and saves `token.json`. If you change `SCOPES`, delete
`token.json` and sign in again (otherwise you get a 403 insufficientPermissions error).

## Schedule it

- Linux/Mac: `crontab -e`, then `0 9 * * * cd /path/to/drive-sheets-automation && venv/bin/python backup.py /path/to/folder`
- Windows: Task Scheduler → Create Basic Task → Daily → start `venv\Scripts\python.exe` with argument
  `backup.py C:\path\to\folder` and "Start in" set to this folder.

In OAuth "Testing" mode Google expires the refresh token after 7 days; publish the consent screen to keep it signed in.

`demo_folder/` is the sample folder used in the video. These are teaching builds, not production replacements.
