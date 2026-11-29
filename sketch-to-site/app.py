import base64, os
import streamlit as st
from openai import OpenAI

client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.getenv("OPENROUTER_API_KEY"))
PROMPT = """You are an award-winning web designer. Turn this hand-drawn sketch into one stunning HTML page.
Keep the sketch's layout, but make it look like a top Awwwards site:
- dark theme with a glowing gradient background, glassmorphism cards, big bold display font from Google Fonts
- smooth fade-in animations on load and lift effects on hover
- images from https://picsum.photos/seed/<word>/900/600, a person drawing becomes https://i.pravatar.cc/400?img=12
- write real, punchy content for every box
Reply with only the HTML (inline CSS), no markdown."""

st.title("Sketch to website")
sketch = st.file_uploader("Upload a photo of your sketch", type=["jpg", "png"])

if sketch:
    image = base64.b64encode(sketch.read()).decode()
    reply = client.chat.completions.create(
        model="anthropic/claude-haiku-5.5",
        messages=[{"role": "user", "content": [{"type": "text", "text": PROMPT},
                  {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image}"}}]}],
    )
    st.components.v1.html(reply.choices[0].message.content, height=900, scrolling=True)
