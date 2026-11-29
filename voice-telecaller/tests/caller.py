"""Headless test caller: joins a LiveKit room, speaks pre-made lines, records the agent's audio to agent.wav."""
import asyncio, os, sys, wave
from pathlib import Path
import numpy as np
from dotenv import load_dotenv
from livekit import api, rtc
from piper import PiperVoice

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")
LINES = sys.argv[1:] or ["Hi, what are your timings on Saturday?",
                         "Great. Can I book a cleaning this Saturday at 11 am? My name is Rahul."]
voice = PiperVoice.load(str(ROOT / "models/en_US-ryan-medium.onnx"))

def speech(text):
    pcm = b"".join(c.audio_int16_bytes for c in voice.synthesize(text))
    a = np.frombuffer(pcm, dtype=np.int16)
    return np.interp(np.arange(0, len(a), voice.config.sample_rate / 48000), np.arange(len(a)), a).astype(np.int16)

async def main():
    token = (api.AccessToken(os.getenv("LIVEKIT_API_KEY"), os.getenv("LIVEKIT_API_SECRET"))
             .with_identity("caller").with_grants(api.VideoGrants(room_join=True, room=f"call-{os.getpid()}")).to_jwt())
    room = rtc.Room()
    out = wave.open(str(ROOT / "tests/agent.wav"), "wb"); out.setnchannels(1); out.setsampwidth(2); out.setframerate(48000)
    heard = asyncio.Event()
    last_loud = [0.0]

    async def record(track):
        async for ev in rtc.AudioStream(track, sample_rate=48000, num_channels=1):
            data = ev.frame.data.tobytes(); out.writeframes(data)
            if np.abs(np.frombuffer(data, dtype=np.int16)).mean() > 300:
                heard.set(); last_loud[0] = asyncio.get_event_loop().time()

    room.on("track_subscribed", lambda t, *_: asyncio.ensure_future(record(t)) if t.kind == rtc.TrackKind.KIND_AUDIO else None)
    await room.connect(os.getenv("LIVEKIT_URL"), token)
    src = rtc.AudioSource(48000, 1)
    await room.local_participant.publish_track(rtc.LocalAudioTrack.create_audio_track("mic", src), rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))

    async def silence(sec):
        for _ in range(int(sec * 100)):
            await src.capture_frame(rtc.AudioFrame(np.zeros(480, np.int16).tobytes(), 48000, 1, 480))

    async def wait_reply(timeout=120):
        heard.clear()
        try: await asyncio.wait_for(heard.wait(), timeout)
        except asyncio.TimeoutError: print("no reply"); return
        while asyncio.get_event_loop().time() - last_loud[0] < 4.5:   # until the agent has been quiet for 4.5 s
            await silence(0.5)

    await wait_reply()                       # greeting
    for line in LINES:
        print("caller:", line)
        a = speech(line)
        for i in range(0, len(a) - 480, 480):
            await src.capture_frame(rtc.AudioFrame(a[i:i + 480].tobytes(), 48000, 1, 480))
        await silence(1)
        await wait_reply()
    out.close(); await room.disconnect()

asyncio.run(main())
