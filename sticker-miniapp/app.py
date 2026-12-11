import hashlib
import hmac
import io
import json
import os
import secrets
import time
import zipfile
from pathlib import Path
from urllib.parse import parse_qsl

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

load_dotenv()
import ai
import stickers

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
BOT_USERNAME = os.environ["TELEGRAM_BOT_USERNAME"]
PUBLIC_URL = os.environ["PUBLIC_URL"].rstrip("/")
DATA = Path("data")

app = FastAPI()


def check_init_data(init_data):
    if init_data == "dev" and os.getenv("ALLOW_DEV") == "1":
        return {"id": 1}
    fields = dict(parse_qsl(init_data))
    their_hash = fields.pop("hash", "")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    our_hash = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(our_hash, their_hash):
        raise HTTPException(401, "This request did not come from Telegram.")
    if time.time() - int(fields["auth_date"]) > 86400:
        raise HTTPException(401, "Session expired. Close and reopen the app.")
    return json.loads(fields["user"])


def user_folder(user):
    folder = DATA / str(user["id"])
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def file_url(user, name):
    return f"{PUBLIC_URL}/files/{user['id']}/{name}"


class StickerIn(BaseModel):
    prompt: str
    style: str = "cartoon"


@app.post("/api/generate")
async def generate(body: StickerIn, x_init_data: str = Header("")):
    user = check_init_data(x_init_data)
    raw, cost = await ai.generate_sticker(body.prompt[:300], body.style)
    sticker = stickers.make_sticker(raw)
    sid = secrets.token_hex(4)
    folder = user_folder(user)
    sticker.save(folder / f"{sid}.png")
    (folder / f"{sid}.webp").write_bytes(stickers.to_webp(sticker))
    info = {"id": sid, "prompt": body.prompt, "style": body.style, "cost": cost}
    (folder / f"{sid}.json").write_text(json.dumps(info))
    return {**info, "png": file_url(user, f"{sid}.png")}


@app.get("/api/stickers")
async def my_stickers(x_init_data: str = Header("")):
    user = check_init_data(x_init_data)
    folder = user_folder(user)
    newest_first = sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{**json.loads(p.read_text()), "png": file_url(user, f"{p.stem}.png")} for p in newest_first]


class PackIn(BaseModel):
    title: str
    sticker_ids: list[str]


@app.post("/api/pack")
async def telegram_pack(body: PackIn, x_init_data: str = Header("")):
    user = check_init_data(x_init_data)
    folder = user_folder(user)
    name = f"studio{secrets.token_hex(3)}_by_{BOT_USERNAME}"
    files = {f"s{i}": (folder / f"{sid}.webp").read_bytes() for i, sid in enumerate(body.sticker_ids)}
    stickers_json = [{"sticker": f"attach://{key}", "format": "static", "emoji_list": ["😀"]} for key in files]
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/createNewStickerSet",
            data={"user_id": user["id"], "name": name, "title": body.title, "stickers": json.dumps(stickers_json)},
            files=files,
        )
    result = r.json()
    if not result["ok"]:
        raise HTTPException(400, result["description"])
    return {"url": f"https://t.me/addstickers/{name}"}


@app.post("/api/whatsapp")
async def whatsapp_files(body: PackIn, x_init_data: str = Header("")):
    user = check_init_data(x_init_data)
    folder = user_folder(user)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for i, sid in enumerate(body.sticker_ids, 1):
            z.writestr(f"sticker_{i:02d}.webp", (folder / f"{sid}.webp").read_bytes())
        tray = Image.open(folder / f"{body.sticker_ids[0]}.png").resize((96, 96))
        tray_bytes = io.BytesIO()
        tray.save(tray_bytes, "PNG")
        z.writestr("tray.png", tray_bytes.getvalue())
    name = f"whatsapp-{secrets.token_hex(3)}.zip"
    (folder / name).write_bytes(buffer.getvalue())
    return {"url": file_url(user, name), "file_name": "whatsapp-stickers.zip"}


class ThumbIn(BaseModel):
    sticker_id: str
    scene: str
    title: str = ""


@app.post("/api/thumbnail")
async def thumbnail(body: ThumbIn, x_init_data: str = Header("")):
    user = check_init_data(x_init_data)
    folder = user_folder(user)
    png = (folder / f"{body.sticker_id}.png").read_bytes()
    raw, cost = await ai.make_thumbnail(png, body.scene, body.title)
    image = Image.open(io.BytesIO(raw)).convert("RGB").resize((1280, 720))
    name = f"thumb-{secrets.token_hex(4)}.jpg"
    image.save(folder / name, quality=90)
    return {"url": file_url(user, name), "cost": cost}


@app.get("/files/{user_id}/{name}")
async def files(user_id: str, name: str, download: int = 0):
    path = DATA / user_id / name
    if ".." in user_id + name or not path.is_file():
        raise HTTPException(404)
    headers = {"Access-Control-Allow-Origin": "https://web.telegram.org"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return FileResponse(path, headers=headers)


app.mount("/", StaticFiles(directory="static", html=True))
