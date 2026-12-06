# Build your own OpusClip in Python

Cut a long video into Shorts automatically:

1. **Transcribe** the video with word timestamps (faster-whisper, runs on your CPU).
2. **Pick the best moments** with an LLM (any model on OpenRouter), as strict JSON checked by Pydantic.
3. **Cut** each moment with ffmpeg, make it **9:16** (blurred-background fit) and **burn word-by-word captions**.
4. Write `outputs/summary.json` with the titles, times and hook scores.

## Setup

You need Python 3.10+ and ffmpeg on your PATH (`ffmpeg -version`).

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then paste your own OpenRouter key
```

## Run

```bash
python clipper.py my-long-video.mp4
```

The demo in the video uses 10 minutes of a public-domain NASA podcast, cut straight from NASA's link:

```bash
ffmpeg -ss 00:32:00 -to 00:42:00 -i "https://images-assets.nasa.gov/video/iss062m260661829-HWHAP_Live_Podcast_Episode_136_Be_a_NASA_Astronaut_1309194/iss062m260661829-HWHAP_Live_Podcast_Episode_136_Be_a_NASA_Astronaut_1309194~large.mp4" -c copy nasa-podcast.mp4
python clipper.py nasa-podcast.mp4
```

Demo video: "Houston We Have a Podcast" Episode 136, NASA Johnson Space Center (2020). Public domain, courtesy of NASA
(images.nasa.gov). NASA does not endorse this project. Only clip videos you own or are allowed to use.

The Shorts land in `outputs/short_1.mp4`, `short_2.mp4`, … sorted by hook score.
The transcript is saved in `outputs/transcript.json` and the AI's picks in `outputs/clips.json`, so a second run
skips the slow parts. Delete `clips.json` for new picks, and the whole `outputs/` folder when you change the video.

## Notes

- The first run downloads the Whisper `small.en` model once (about 460 MB). For other languages use `small`.
  On a 4-core CPU, 10 minutes of podcast took about 2.5 min to transcribe and ~7 min for the whole run.
- `av==16.1.0` is pinned on purpose: faster-whisper 1.2.1 breaks with av 19
  (`TypeError: open() got an unexpected keyword argument 'metadata_errors'`).
- The LLM picks different moments on each run. Run it twice and keep the clips you like.
- Captions use Arial; if it isn't installed, your system picks a similar font.
