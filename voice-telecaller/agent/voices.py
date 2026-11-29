"""Local speech-to-text (faster-whisper) and text-to-speech (Piper) for LiveKit Agents. No cloud, no sound card."""
import asyncio
import uuid
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from livekit import rtc
from livekit.agents import stt, tts
from livekit.agents.types import DEFAULT_API_CONNECT_OPTIONS
from piper import PiperVoice

MODELS = Path(__file__).parent.parent / "models"


class WhisperSTT(stt.STT):
    def __init__(self, model: str = "small.en"):
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))
        self.whisper = WhisperModel(model, device="cpu", compute_type="int8")

    async def _recognize_impl(self, buffer, *, language=None, conn_options=None) -> stt.SpeechEvent:
        frame = rtc.combine_audio_frames(buffer)
        audio = np.frombuffer(frame.data, dtype=np.int16).astype(np.float32) / 32768
        audio = audio.reshape(-1, frame.num_channels).mean(axis=1)          # stereo -> mono
        if frame.sample_rate != 16000:                                        # whisper wants 16 kHz
            audio = np.interp(np.arange(0, len(audio), frame.sample_rate / 16000), np.arange(len(audio)), audio)
        audio = audio.astype(np.float32)
        segments = await asyncio.to_thread(lambda: list(self.whisper.transcribe(audio, language="en", beam_size=1)[0]))
        text = " ".join(s.text.strip() for s in segments)
        return stt.SpeechEvent(type=stt.SpeechEventType.FINAL_TRANSCRIPT,
                               alternatives=[stt.SpeechData(language="en", text=text)])


class PiperTTS(tts.TTS):
    def __init__(self, voice: str = "en_US-amy-medium"):
        self.voice = PiperVoice.load(str(MODELS / f"{voice}.onnx"))
        super().__init__(capabilities=tts.TTSCapabilities(streaming=False),
                         sample_rate=self.voice.config.sample_rate, num_channels=1)

    def synthesize(self, text: str, *, conn_options=DEFAULT_API_CONNECT_OPTIONS) -> tts.ChunkedStream:
        return PiperStream(tts=self, input_text=text, conn_options=conn_options)


class PiperStream(tts.ChunkedStream):
    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        voice = self._tts.voice
        output_emitter.initialize(request_id=uuid.uuid4().hex, sample_rate=voice.config.sample_rate,
                                  num_channels=1, mime_type="audio/pcm")
        chunks = await asyncio.to_thread(lambda: [c.audio_int16_bytes for c in voice.synthesize(self._input_text)])
        for chunk in chunks:
            output_emitter.push(chunk)
        output_emitter.flush()
