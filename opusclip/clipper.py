import json
import os
import subprocess
import sys

from dotenv import load_dotenv
from faster_whisper import WhisperModel
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()
OUT = "outputs"
MODEL = "google/gemini-4-hydrogen"


def transcribe(video):
    cache = f"{OUT}/transcript.json"
    if os.path.exists(cache):
        print("Using saved transcript")
        return json.load(open(cache))

    model = WhisperModel("small.en", device="cpu", compute_type="int8")
    segments, info = model.transcribe(video, word_timestamps=True, vad_filter=True,
                                      condition_on_previous_text=False)

    lines = []
    for seg in segments:
        print(f"[{seg.start:6.1f}s] {seg.text.strip()}", flush=True)
        words = [{"word": w.word.strip(), "start": w.start, "end": w.end} for w in seg.words]
        lines.append({"start": seg.start, "end": seg.end, "text": seg.text.strip(), "words": words})

    os.makedirs(OUT, exist_ok=True)
    json.dump(lines, open(cache, "w"), indent=1)
    return lines


class Clip(BaseModel):
    title: str
    start: float
    end: float
    hook_score: int = Field(ge=1, le=10)
    reason: str


class ClipList(BaseModel):
    clips: list[Clip]


PROMPT = """You are a YouTube Shorts editor. Below is the transcript of a long video,
one line per sentence, with the start and end time in seconds.

Pick the 3 to 5 best moments that work as a Short on their own:
- each clip is 30 to 60 seconds long
- it starts at the beginning of a sentence, with a line that makes people stop scrolling
- a viewer understands it without watching the rest of the video
- it ends after a complete thought and includes the payoff (the result or the answer)

For every clip give a short title (max 8 words), the start and end time in seconds,
a hook_score from 1 to 10 (how strong the first 3 seconds are), and one line of reason.

Reply with JSON only, in this shape:
{"clips": [{"title": "...", "start": 12.4, "end": 58.0, "hook_score": 8, "reason": "..."}]}

Transcript:
"""


def pick_clips(lines):
    cache = f"{OUT}/clips.json"
    if os.path.exists(cache):
        print("Using saved clips")
        return ClipList.model_validate_json(open(cache).read()).clips

    transcript = "\n".join(f"[{l['start']:.1f} - {l['end']:.1f}] {l['text']}" for l in lines)
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.getenv("OPENROUTER_API_KEY"))
    reply = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": PROMPT + transcript}],
    )
    text = reply.choices[0].message.content
    print(text)
    clips = ClipList.model_validate_json(text).clips
    open(cache, "w").write(text)
    return clips


def words_in(lines, start, end):
    words = [w for l in lines for w in l["words"]]
    return [w for w in words if w["start"] >= start - 0.2 and w["end"] <= end + 0.2]


def ass_time(seconds):
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


ASS_HEADER = """[Script Info]
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, Bold, Outline, Alignment, MarginV
Style: Default,Arial,80,&H00FFFFFF,&H00000000,1,5,2,380

[Events]
Format: Layer, Start, End, Style, Text
"""


def write_captions(words, clip_start, path):
    events = []
    for i in range(0, len(words), 3):
        group = words[i:i + 3]
        for j, word in enumerate(group):
            start = word["start"] - clip_start
            end = group[j + 1]["start"] - clip_start if j + 1 < len(group) else word["end"] - clip_start
            text = " ".join(
                "{\\c&H00FFFF&}" + w["word"] + "{\\c&HFFFFFF&}" if k == j else w["word"]
                for k, w in enumerate(group)
            )
            events.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,{text}")
    with open(path, "w") as f:
        f.write(ASS_HEADER + "\n".join(events) + "\n")


def cut(video, words, number):
    start, end = words[0]["start"], words[-1]["end"]
    ass = f"{OUT}/short_{number}.ass"
    write_captions(words, start, ass)
    out = f"{OUT}/short_{number}.mp4"
    vertical = (
        "[0:v]split[a][b];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20[bg];"
        "[b]scale=1080:-2[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,subtitles={ass}"
    )
    command = [
        "ffmpeg", "-y", "-ss", str(start), "-to", str(end), "-i", video,
        "-filter_complex", vertical,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac",
        out,
    ]
    subprocess.run(command, check=True, capture_output=True)
    return out


if __name__ == "__main__":
    video = sys.argv[1]
    lines = transcribe(video)
    print(len(lines), "lines")
    clips = pick_clips(lines)
    clips.sort(key=lambda c: c.hook_score, reverse=True)
    summary = []
    for number, clip in enumerate(clips, start=1):
        words = words_in(lines, clip.start, clip.end)
        if not words:
            print(f"Skipping '{clip.title}': no words in {clip.start}-{clip.end}")
            continue
        length = words[-1]["end"] - words[0]["start"]
        if not 20 <= length <= 75:
            print(f"Skipping '{clip.title}': {length:.0f} s long")
            continue
        print(f"Cutting {number}: {clip.title} ({length:.0f} s)")
        path = cut(video, words, number)
        summary.append({"file": path, "title": clip.title, "start": round(words[0]["start"], 1),
                        "end": round(words[-1]["end"], 1), "hook_score": clip.hook_score,
                        "reason": clip.reason})

    json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=2)
    print()
    for s in summary:
        print(f"{s['hook_score']:>2}/10  {s['start']:>6.1f}-{s['end']:<6.1f}  {s['title']}  ->  {s['file']}")
