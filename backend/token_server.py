"""Tiny local server that mints LiveKit room-join tokens for the web client.

In a real deployment this would sit behind your normal auth (so only
legitimate patients get a token); for this sample it just hands one out on
request.

Run:
    python token_server.py
Then open public/index.html (it calls http://localhost:8080/token).
"""

import json
import os
import re
import uuid

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from livekit import api

import db
import provider_status

load_dotenv()

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
)

LIVEKIT_API_KEY = os.environ["LIVEKIT_API_KEY"]
LIVEKIT_API_SECRET = os.environ["LIVEKIT_API_SECRET"]
LIVEKIT_URL = os.environ["LIVEKIT_URL"]
ROOM_PREFIX = "kings-hospital"
CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
STT_PROVIDERS = {"azure", "chirp"}
TTS_PROVIDERS = {"azure", "gemini", "elevenlabs"}
LLM_PROVIDERS = {"gemini"}
LANGUAGES = {"en", "si", "ta"}


@app.get("/token")
def token(
    client_id: str | None = Query(default=None),
    stt_provider: str | None = Query(default=None),
    tts_provider: str | None = Query(default=None),
    language: str | None = Query(default=None),
):
    # Mirrors api/index.py -- each caller gets their own room (named from a
    # fresh client_id generated on every connect(), not persisted across a
    # refresh -- see useVoiceAgent.js), not one shared hardcoded room, so
    # local dev matches production behavior.
    if client_id and CLIENT_ID_RE.match(client_id):
        suffix = client_id
    else:
        suffix = uuid.uuid4().hex[:8]

    identity = f"patient-{suffix}"
    room_name = f"{ROOM_PREFIX}-{suffix}"

    metadata = {}
    if stt_provider in STT_PROVIDERS:
        metadata["stt_provider"] = stt_provider
    if tts_provider in TTS_PROVIDERS:
        metadata["tts_provider"] = tts_provider
    if language in LANGUAGES:
        metadata["language"] = language

    access_token = (
        api.AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        .with_identity(identity)
        .with_name(identity)
        .with_grants(api.VideoGrants(room_join=True, room=room_name))
        .with_metadata(json.dumps(metadata))
    )

    return {
        "token": access_token.to_jwt(),
        "url": LIVEKIT_URL,
        "room": room_name,
        "identity": identity,
    }


@app.get("/provider_status")
def get_provider_status():
    return {
        "stt": {p: provider_status.check("stt", p) for p in sorted(STT_PROVIDERS)},
        "tts": {p: provider_status.check("tts", p) for p in sorted(TTS_PROVIDERS)},
        "llm": {p: provider_status.check("llm", p) for p in sorted(LLM_PROVIDERS)},
    }


@app.get("/calls/{call_id}")
def get_call(call_id: str):
    """Looked up by the frontend right after a call ends, to show a final
    outcome badge (contained/routed/safeguarded/emergency) -- call_id is the
    LiveKit room name, which the frontend already gets back from /token."""
    call = db.get_call(call_id)
    if call is None:
        raise HTTPException(status_code=404, detail="call not found")
    return call


@app.get("/dashboard/summary")
def dashboard_summary():
    """Backs the analytics dashboard (proposal Section 8). Only reflects
    real activity from calls that ran against THIS hospital.db -- see
    db.py's module docstring for why that's local-dev-only once agent.py
    and this server are deployed to separate infrastructure."""
    return {
        "call_volumes_by_hour": db.call_volumes_by_hour(),
        "language_mix": db.language_mix(),
        "intent_distribution": db.intent_distribution(),
        "outcome_summary": db.outcome_summary(),
        "missed_calls_by_hour": db.missed_calls_by_hour(),
        "recent_calls": db.recent_calls(),
    }


if __name__ == "__main__":
    port = int(os.environ.get("TOKEN_SERVER_PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
