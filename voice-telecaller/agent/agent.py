import os
import re
from datetime import date
from pathlib import Path

import httpx
from dotenv import load_dotenv
from livekit.agents import Agent, AgentSession, JobContext, RunContext, ToolError, WorkerOptions, cli, function_tool
from livekit.plugins import openai, silero

from voices import PiperTTS, WhisperSTT

load_dotenv(Path(__file__).parent.parent / ".env")
CRM = os.getenv("CRM_URL", "http://127.0.0.1:8000")

CLINIC = {
    "timings": "Monday to Saturday, 10 am to 7 pm, with lunch from 1 to 2. Sunday closed.",
    "address": "Shop 4, Lane 5, Koregaon Park, Pune, next to the Osho garden gate.",
    "fees": "Consultation 500 rupees, cleaning 1500 rupees, filling from 2000 rupees, root canal from 6000 rupees.",
    "doctor": "Dr. Meera Kulkarni, BDS MDS, 12 years of experience.",
}


class Receptionist(Agent):
    def __init__(self):
        super().__init__(instructions=(
            "You are Priya, the receptionist at Smile Dental Clinic in Pune, speaking on a phone call. "
            f"Today is {date.today():%A, %d %B %Y}. "
            "Reply in one or two short spoken sentences. No lists, no emojis, no markdown. "
            "Never guess clinic details or free slots, always use the tools. Say times like 11 am, never 11:00. "
            "Before booking, collect the patient's name, 10 digit phone number, the service, day and time, "
            "then repeat them back and ask for a yes. "
            "If the caller is angry, has a medical emergency, or asks for a human, get their name and phone number, "
            "then use transfer_to_human."
        ))

    @function_tool
    async def clinic_info(self, context: RunContext, topic: str) -> str:
        """Clinic details. topic is one of: timings, address, fees, doctor."""
        return CLINIC.get(topic, "Sorry, I don't have that information.")

    @function_tool
    async def check_free_slots(self, context: RunContext, day: str) -> str:
        """Free appointment times on a day. day is a date like 2026-12-05."""
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{CRM}/slots", params={"day": day})
        if r.status_code != 200:
            raise ToolError("That day is not a valid date. Ask the caller again.")
        data = r.json()
        if not data["free"]:
            return data.get("note", "No free times that day.")
        spoken = [f"{int(t[:2]) % 12 or 12} {'am' if int(t[:2]) < 12 else 'pm'}" for t in data["free"]]
        return "Free times: " + ", ".join(spoken)   # "14:00" -> "2 pm", so the voice says it naturally

    @function_tool
    async def book_appointment(self, context: RunContext, name: str, phone: str, service: str, day: str, time: str) -> str:
        """Book an appointment after the caller said yes. day like 2026-12-05, time like 11:00, phone is 10 digits."""
        phone = re.sub(r"\D", "", phone)[-10:]   # speech-to-text writes 98765 43210 or 9,876,543,210
        async with httpx.AsyncClient() as client:
            lead = await client.post(f"{CRM}/leads", json={"name": name, "phone": phone, "notes": service})
            if lead.status_code != 200:
                raise ToolError("The phone number must be exactly 10 digits. Ask again.")
            r = await client.post(f"{CRM}/appointments",
                                  json={"phone": phone, "service": service, "day": day, "time": time})
        if r.status_code == 409:
            raise ToolError("That slot was just taken. Offer another free time.")
        r.raise_for_status()
        context.userdata["outcome"] = "booked"
        return f"Booked {name} for {service} on {day} at {time}."

    @function_tool
    async def transfer_to_human(self, context: RunContext, reason: str, name: str = "", phone: str = "") -> str:
        """Hand the call to a human at the clinic. Use for emergencies, complaints, or when asked."""
        phone = re.sub(r"\D", "", phone)[-10:]
        if phone:
            async with httpx.AsyncClient() as client:
                await client.post(f"{CRM}/leads", json={"name": name or "Unknown", "phone": phone})
                await client.patch(f"{CRM}/leads/{phone}", params={"status": "callback", "notes": reason})
        context.userdata["outcome"] = "handoff"
        return "Tell the caller a team member will call them back within 10 minutes, then say goodbye."


async def entrypoint(ctx: JobContext):
    await ctx.connect()
    session = AgentSession(
        userdata={"outcome": "info"},
        vad=silero.VAD.load(),
        stt=WhisperSTT(),
        llm=openai.LLM(model=os.getenv("MODEL", "anthropic/claude-haiku-5.5"), base_url="https://openrouter.ai/api/v1",
                       api_key=os.getenv("OPENROUTER_API_KEY"), max_completion_tokens=400),
        tts=PiperTTS(),
    )

    async def save_call():
        transcript = [{"role": item.role, "text": item.text_content}
                      for item in session.history.items if getattr(item, "text_content", None)]
        async with httpx.AsyncClient() as client:
            await client.post(f"{CRM}/calls", json={"room": ctx.room.name, "outcome": session.userdata["outcome"],
                                                    "transcript": transcript})

    ctx.add_shutdown_callback(save_call)
    await session.start(agent=Receptionist(), room=ctx.room)
    await session.say("Hello, thank you for calling Smile Dental Clinic. This is Priya. How can I help you?")


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
