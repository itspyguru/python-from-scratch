"""Download a file the way Chrome does: write NAME.crdownload bit by bit, then rename it. For testing --watch."""
import sys
import time
import urllib.request
from pathlib import Path

url, folder = sys.argv[1], Path(sys.argv[2])
final = folder / url.rsplit("/", 1)[-1]
temp = final.with_name(final.name + ".crdownload")

request = urllib.request.Request(url, headers={"User-Agent": "file-organizer-demo"})
with urllib.request.urlopen(request) as response, open(temp, "wb") as out:
    while chunk := response.read(64 * 1024):
        out.write(chunk)
        time.sleep(0.2)              # slow it down so we can watch it happen
temp.rename(final)
print(f"downloaded {final.name} ({final.stat().st_size:,} bytes)")
