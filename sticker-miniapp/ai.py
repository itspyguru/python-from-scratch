import base64
import os

import httpx

MODEL = "google/gemini-3.1-flash-lite-image"

STYLES = {
    "cartoon": "cute cartoon style, bold clean dark outlines, flat vibrant colours",
    "3d": "glossy 3D render, soft studio lighting, toy-like clay look",
    "pixel": "pixel art, crisp retro game sprite, limited palette",
    "anime": "anime style, clean line art, cel shading, expressive face",
    "doodle": "hand-drawn marker doodle, thick wobbly lines, playful",
}

GREEN_SCREEN = (
    "One subject, centred, filling about 80% of the frame. "
    "The background must be one flat solid pure green colour (#00FF00) "
    "with no shadow, no gradient, no border and no text."
)


async def ask_for_image(content, aspect="1:1"):
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
            json={
                "model": MODEL,
                "modalities": ["image", "text"],
                "image_config": {"aspect_ratio": aspect},
                "usage": {"include": True},
                "messages": [{"role": "user", "content": content}],
            },
        )
    r.raise_for_status()
    data = r.json()
    url = data["choices"][0]["message"]["images"][0]["image_url"]["url"]
    image = base64.b64decode(url.split(",", 1)[1])
    return image, data["usage"]["cost"]


async def generate_sticker(prompt, style):
    text = f"Sticker illustration: {prompt}. {STYLES[style]}. {GREEN_SCREEN}"
    return await ask_for_image(text)


async def make_thumbnail(sticker_png, scene, title):
    b64 = base64.b64encode(sticker_png).decode()
    text = (
        "Make a YouTube thumbnail with this character on the right; "
        "keep the character exactly as it is. "
        f"Background: {scene}. "
        f"On the left, big bold white title text with a dark outline: '{title}'."
    )
    content = [
        {"type": "text", "text": text},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
    ]
    return await ask_for_image(content, aspect="16:9")
