import asyncio
import sys

from dotenv import load_dotenv

load_dotenv()
import ai

raw, cost = asyncio.run(ai.generate_sticker(sys.argv[1], "cartoon"))
open("raw.png", "wb").write(raw)
print("saved raw.png, cost:", cost)
