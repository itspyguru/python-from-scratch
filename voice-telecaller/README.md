# pyGuru Voice AI Telecaller

An AI receptionist for a dental clinic that **talks on a call**: it answers questions, checks free slots, books
appointments into a CRM, and hands angry or urgent callers to a human. Speech-to-text and the voice run **locally on
CPU** (faster-whisper + Piper), so voice costs nothing; the brain is a cheap LLM through OpenRouter.

Built on camera in the pyGuru series **Real-World AI Agents with Python** (#03).

```
browser call page ──WebRTC──► LiveKit server ◄──► agent worker
                                                   │  VAD (Silero) → STT (faster-whisper, local)
                                                   │  LLM (OpenRouter) + tools → TTS (Piper, local)
                                                   ▼
                                         FastAPI CRM (SQLite): slots, leads, appointments, call logs
                                                   ▲
                                         Streamlit dashboard
```

## Run it

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python -m piper.download_voices --download-dir models en_US-amy-medium
cp .env.example .env                      # add your OpenRouter key

docker run -d --name livekit --network host livekit/livekit-server --dev --bind 127.0.0.1 --node-ip 127.0.0.1
uvicorn crm.main:app --port 8000          # CRM + call page at http://localhost:8000
python agent/agent.py start               # the receptionist
cd dashboard && streamlit run app.py      # calls, leads, appointments
```

Open http://localhost:8000 and press **Call the clinic**.

| Path | What it does |
|---|---|
| `agent/voices.py` | local STT (faster-whisper) and TTS (Piper) adapters for LiveKit Agents |
| `agent/agent.py` | the receptionist: instructions, tools (clinic info, free slots, booking, human handoff), call log |
| `crm/` | FastAPI + SQLite CRM, LiveKit token endpoint, the browser call page |
| `dashboard/` | Streamlit dashboard |
| `tests/caller.py` | a headless test caller that speaks pre-made lines |

Clinic, doctor and numbers are fictional. Real phone numbers need a SIP trunk (explained in the video, not included).
