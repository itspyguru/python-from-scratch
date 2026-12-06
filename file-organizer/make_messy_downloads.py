"""Make a realistic messy Downloads folder to practise on (safe: it's just a demo folder)."""
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

FOLDER = Path(sys.argv[1] if len(sys.argv) > 1 else "demo-downloads")

# (file name, date it was "downloaded")
FILES = [
    ("Aadhaar card scan.pdf", "2026-09-04"),
    ("electricity-bill-oct.pdf", "2026-10-12"),
    ("electricity-bill-oct (1).pdf", "2026-10-12"),          # downloaded twice
    ("Resume_Final_FINAL_v3.docx", "2026-11-02"),
    ("Python Notes ch1-5.pdf", "2026-09-20"),
    ("sales-report-november.xlsx", "2026-12-01"),
    ("IMG_20261108_183244.jpg", "2026-11-08"),
    ("IMG_20261108_183301.jpg", "2026-11-08"),
    ("WhatsApp Image 2026-10-31 at 21.04.17.jpeg", "2026-10-31"),
    ("Screenshot 2026-11-24 101532.png", "2026-11-24"),
    ("Screenshot 2026-12-03 184409.png", "2026-12-03"),
    ("दिवाली पोस्टर.png", "2026-10-28"),                      # Hindi file name
    ("meme.webp", "2026-11-15"),
    ("project-backup.zip", "2026-09-30"),
    ("fonts (2).zip", "2026-11-18"),
    ("lofi beats - study mix.mp3", "2026-10-03"),
    ("voice note 17.m4a", "2026-12-02"),
    ("VSCodeUserSetup-x64-1.107.0.exe", "2026-11-11"),
    ("python-3.13.1-amd64.exe", "2026-09-02"),
    ("android-studio.dmg", "2026-10-22"),
    ("birthday video.mp4", "2026-11-30"),
    ("index.html", "2026-11-05"),
    ("data.json", "2026-12-04"),
    ("notes.txt", "2026-12-05"),
    ("README", "2026-10-09"),                                  # no extension at all
    ("big-movie.mkv.crdownload", "2026-12-06"),               # still downloading (Chrome)
    ("ubuntu-26.04-desktop.iso.part", "2026-12-06"),          # still downloading (Firefox)
]

# A real screenshot of our game Lumina (it sits next to this script)
LUMINA = Path(__file__).resolve().parent / "lumina-aurora.png"


def main():
    if FOLDER.exists():
        shutil.rmtree(FOLDER)
    FOLDER.mkdir(parents=True)
    for name, day in FILES:
        path = FOLDER / name
        path.write_bytes(f"demo file: {name}\n".encode() * 200)
        when = datetime.strptime(day, "%Y-%m-%d").replace(hour=12).timestamp()
        os.utime(path, (when, when))   # set the "modified" date
    if LUMINA.exists():
        shot = FOLDER / "Screenshot 2026-11-26 Lumina aurora level.png"
        shutil.copy(LUMINA, shot)
        when = datetime(2026, 11, 26, 20).timestamp()
        os.utime(shot, (when, when))
    print(f"Made {len(list(FOLDER.iterdir()))} messy files in {FOLDER}/")


if __name__ == "__main__":
    main()
