
import os
import io
import wave
import secrets
import asyncio

import edge_tts
import miniaudio
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI(title="NEXUS Persian TTS")

VOICE = "fa-IR-FaridNeural"
TOKEN = os.getenv("NEXUS_TOKEN", "")


class SpeakRequest(BaseModel):
    text: str


@app.get("/")
def home():
    return {"ok": True, "service": "NEXUS Edge TTS"}


@app.get("/health")
def health():
    return {"ok": True, "voice": VOICE}


@app.post("/speak")
async def speak(
    request: SpeakRequest,
    x_nexus_token: str = Header(default="")
):
    if not TOKEN or not secrets.compare_digest(x_nexus_token, TOKEN):
        raise HTTPException(status_code=401, detail="Unauthorized")

    text = request.text.strip()

    if not text:
        raise HTTPException(status_code=400, detail="Text is empty")

    if len(text) > 1500:
        raise HTTPException(status_code=400, detail="Text is too long")

    try:
        audio = io.BytesIO()

        communicate = edge_tts.Communicate(
            text,
            VOICE,
            rate="+0%",
            volume="+0%"
        )

        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio.write(chunk["data"])

        mp3_data = audio.getvalue()

        if not mp3_data:
            raise RuntimeError("Empty audio")

        decoded = miniaudio.decode(
            mp3_data,
            output_format=miniaudio.SampleFormat.SIGNED16,
            nchannels=1,
            sample_rate=24000
        )

        wav_buffer = io.BytesIO()

        with wave.open(wav_buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(decoded.samples)

        return Response(
            content=wav_buffer.getvalue(),
            media_type="audio/wav",
            headers={"Cache-Control": "no-store"}
        )

    except Exception as error:
        print("TTS ERROR:", str(error))
        raise HTTPException(
            status_code=502,
            detail="Persian TTS failed"
        )
