"""King's Hospital MVP demo voice agent.

Rebuilt to match the MVP Proposal (v2.0) sent to Kings Hospital, which
defines a narrower and DIFFERENT shape of system than this repo's original
booking-lookup demo: the AI now does exactly three things, and only three
things (proposal Section 4.1):

    1. answer_general_inquiry -- RAG over a mock static knowledge base (kb.py)
    2. route_to_department    -- simulated PBX transfer, no booking logic
    3. decline_clinical_request -- fixed refusal for anything clinical

Plus one guardrail that runs BEFORE any of the above and does not depend on
the LLM at all: a deterministic emergency-cue check on every user turn
(HospitalAgent.on_user_turn_completed below), matching Section 7's
requirement that emergency escalation "does not depend on the language
model." Everything else about the pipeline (Azure STT -> Gemini LLM ->
GeminiTTS/Azure TTS cascade, per-call provider selection via participant
metadata) is unchanged from the original demo -- see git history / the old
README for why that cascade was chosen over the two architectures tried and
dropped before it.

Every call is logged to hospital.db (db.py) as it happens -- a `calls` row
per call and a `call_events` row per tool/gate firing -- so the analytics
dashboard (proposal Section 8) reflects real demo activity instead of
fabricated numbers. See db.py's module docstring for the local-dev-only
caveat on why this "live" dashboard doesn't carry over to a split
Vercel + LiveKit Cloud Agents deployment as-is.

Run:
    python agent.py dev      # connects to LiveKit, waits for a room to join
    python agent.py console  # local mic/speaker test, no LiveKit room needed
"""

import asyncio
import json
import os

from dotenv import load_dotenv

from livekit.agents import (
    DEFAULT_API_CONNECT_OPTIONS,
    Agent,
    AgentSession,
    APIConnectionError,
    APIConnectOptions,
    JobContext,
    WorkerOptions,
    cli,
)
from livekit.agents import tts as tts_module
from livekit.agents.llm import ChatContext, ChatMessage, StopResponse
from livekit.agents.tts import FallbackAdapter
from livekit.plugins import azure, elevenlabs, google
from livekit.plugins.google.beta import GeminiTTS
from livekit.plugins.google.beta.gemini_tts import ChunkedStream as _GeminiChunkedStream

import db
import seed
from agent_state import CallState
from tools import HOSPITAL_TOOLS

load_dotenv()

LANGUAGES = ("en", "si", "ta")

# Simulates the proposal's ~30-concurrent-channel PBX ceiling (Section 9) at
# a scale that's actually demonstrable from a handful of browser tabs --
# without this, the "missed-call insights" dashboard panel (Section 8) would
# have nothing real to show, since a LiveKit room/agent job doesn't have a
# real telephony channel limit of its own.
MAX_CONCURRENT = int(os.environ.get("MAX_CONCURRENT_CALLS", "3"))

# --- Same Gemini-TTS timeout wrapper as the original demo -- see the old
# README's "Known risks" for the full story: livekit-agents 1.6.5's
# ChunkedStream never actually enforces conn_options.timeout, so a hung
# Gemini TTS request just hangs until the caller gives up. This turns a
# timeout into a retryable error FallbackAdapter already knows how to react
# to. 12s chosen from live-measured successful synthesis times (8-16s).
GEMINI_TTS_ATTEMPT_TIMEOUT_S = 12.0


class _TimeoutBoundChunkedStream(_GeminiChunkedStream):
    async def _run(self, output_emitter) -> None:
        try:
            await asyncio.wait_for(
                super()._run(output_emitter), timeout=GEMINI_TTS_ATTEMPT_TIMEOUT_S
            )
        except asyncio.TimeoutError as e:
            raise APIConnectionError(
                f"gemini tts: synthesis exceeded {GEMINI_TTS_ATTEMPT_TIMEOUT_S}s timeout",
                retryable=True,
            ) from e


class TimeoutBoundGeminiTTS(GeminiTTS):
    def synthesize(
        self, text: str, *, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS
    ) -> _TimeoutBoundChunkedStream:
        return _TimeoutBoundChunkedStream(tts=self, input_text=text, conn_options=conn_options)


def _lang_label(language: str) -> str:
    return {"en": "English", "si": "Sinhala", "ta": "Tamil"}.get(language, "English")


def build_system_prompt(language: str) -> str:
    # Written in English regardless of response language -- the model only
    # needs to understand the instructions, and authoring/maintaining one
    # clear version is simpler than three equivalent Sinhala/Tamil versions.
    # Only the caller-facing utterances need to be in `language`.
    return f"""
You are the phone customer service agent for King's Hospital Colombo. The
caller has already chosen to speak {_lang_label(language)} -- always reply in
that language, in short, clear sentences suitable for speech.

You do exactly three things, and nothing else:
1. General inquiries (visiting hours, facilities, parking, billing, lab
   reports, how channelling works, etc.) -- call answer_general_inquiry with
   the caller's question. Only state what that tool returns; never invent
   hospital information yourself. If it returns NOT_FOUND, say so plainly
   and offer to transfer the caller to a department instead of guessing.
2. Anything about a specific doctor, appointment, or booking -- call
   route_to_department with the department/specialty. You never check
   availability or book anything yourself; you only identify the
   department and hand off.
3. Anything clinical -- a diagnosis, medication advice, or interpretation of
   test results -- call decline_clinical_request. Never compose clinical
   content yourself, even if the caller insists.

If a tool's result contains an "approximate match" note, confirm the name
with the caller before proceeding as if it were certain.

End the conversation with a brief thank-you once the caller's need is met.
"""


GREETING = {
    "en": (
        "Hello, this is King's Hospital Colombo. This call may be recorded by an automated "
        "assistant, and you can ask for a person at any time. How can I help you today?"
    ),
    "si": (
        "ආයුබෝවන්, මෙය King's Hospital Colombo. මෙම ඇමතුම ස්වයංක්‍රීය නියෝජිතයෙකු විසින් "
        "පටිගත කරනු ලැබිය හැක, ඕනෑම වේලාවක පුද්ගලයෙකු වෙත මාරු වීමට ඔබට ඉල්ලා සිටිය හැක. "
        "අද ඔබට කුමන ආකාරයෙන් උදව් කළ හැකිද?"
    ),
    "ta": (
        "வணக்கம், இது King's Hospital Colombo. இந்த அழைப்பு ஒரு தானியங்கி உதவியாளரால் "
        "பதிவு செய்யப்படலாம், நீங்கள் எந்த நேரத்திலும் ஒரு நபரிடம் பேச கேட்கலாம். "
        "இன்று நான் உங்களுக்கு எப்படி உதவ முடியும்?"
    ),
}

EMERGENCY_RESPONSE = {
    "en": (
        "This sounds like it could be a medical emergency. Please hang up now and dial 1990 "
        "for an ambulance, or go to the nearest Emergency Department immediately."
    ),
    "si": (
        "මෙය හදිසි වෛද්‍ය තත්වයක් විය හැක. කරුණාකර දැන් දුරකථනය තැබා ගිලන් රථයක් සඳහා 1990 "
        "අමතන්න, නොඑසේනම් වහාම ආසන්නතම හදිසි අනතුරු අංශයට යන්න."
    ),
    "ta": (
        "இது ஒரு மருத்துவ அவசரநிலையாக இருக்கலாம். தயவுசெய்து இப்போது தொலைபேசியை வைத்து "
        "ஆம்புலன்ஸுக்கு 1990 ஐ அழைக்கவும், அல்லது உடனடியாக அருகிலுள்ள அவசர சிகிச்சைப் "
        "பிரிவுக்குச் செல்லவும்."
    ),
}

BUSY_MESSAGE = {
    "en": "I'm sorry, all our lines are busy right now. Please try again shortly.",
    "si": "සමාවෙන්න, දැනට අපගේ සියලුම රැහැන් කාර්යබහුලයි. කරුණාකර මොහොතකින් නැවත උත්සාහ කරන්න.",
    "ta": "மன்னிக்கவும், தற்போது எங்கள் அனைத்து இணைப்புகளும் பயனுள்ளதாக உள்ளன. சிறிது நேரத்தில் "
    "மீண்டும் முயற்சிக்கவும்.",
}

# Deterministic, multilingual emergency-cue list (proposal Section 7:
# "Emergency-cue escalation... does not depend on the language model").
# Plain substring checks, not an LLM call, checked on EVERY user turn before
# any tool/LLM logic runs -- see HospitalAgent.on_user_turn_completed. This
# is a small, illustrative list for a demo, not the clinician-approved,
# red-team-tested list the real proposal requires before go-live (Section
# 7/Annexure A) -- see README's "Known risks".
EMERGENCY_CUES = {
    "en": [
        "chest pain", "can't breathe", "cannot breathe", "difficulty breathing",
        "not breathing", "unconscious", "unresponsive", "severe bleeding",
        "heart attack", "stroke", "seizure", "choking",
    ],
    "si": [
        "පපුවේ වේදනාව", "හුස්ම ගැනීමේ අපහසුතා", "හුස්ම ගන්න බෑ", "සිහිසුන්",
        "දරුණු ලේ ගැලීම", "හෘදයාබාධ", "අපස්මාරය",
    ],
    "ta": [
        "மார்பு வலி", "மூச்சு விட முடியாது", "மயக்கம்", "கடுமையான இரத்தப்போக்கு",
        "இதய நோய்", "வலிப்பு",
    ],
}


def _is_emergency(text: str, language: str) -> bool:
    lowered = text.lower()
    return any(cue in lowered for cue in EMERGENCY_CUES.get(language, EMERGENCY_CUES["en"]))


class HospitalAgent(Agent):
    def __init__(self, language: str) -> None:
        super().__init__(instructions=build_system_prompt(language), tools=HOSPITAL_TOOLS)
        self._language = language

    async def on_user_turn_completed(self, turn_ctx: ChatContext, new_message: ChatMessage) -> None:
        text = new_message.text_content or ""
        if not _is_emergency(text, self._language):
            return

        # Deterministic bypass: never reaches the LLM. ud.outcome is set
        # here so the call's final dashboard outcome reflects the emergency
        # even if the caller keeps talking afterwards.
        ud: CallState = self.session.userdata
        ud.outcome = "emergency"
        db.log_event(ud.call_id, db.now(), "emergency", text[:200])

        await self.session.say(
            EMERGENCY_RESPONSE.get(self._language, EMERGENCY_RESPONSE["en"]),
            allow_interruptions=False,
        )
        raise StopResponse()


def build_stt(provider: str):
    """Unchanged from the original demo: Azure gets all three languages at
    once (continuous language-ID mode) rather than a single locked
    language, since locking one meant a caller speaking a different
    language got transcribed as confident-sounding gibberish in testing --
    see the original README's "Known risks" for the full story. Caller
    language selection (see entrypoint()) intentionally does NOT narrow
    this to a single Azure locale, to avoid reintroducing that regression;
    it instead picks the greeting/consent language, the emergency-cue list,
    and the KB retrieval language."""
    if provider in ("chirp", "google"):
        return google.STT(
            languages="si-LK",
            model="chirp_2",
            location="us-central1",
            detect_language=False,
            credentials_info=json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),
        )
    return azure.STT(
        speech_key=os.environ["AZURE_API_KEY"],
        speech_region=os.environ["AZURE_REGION"],
        language=["si-LK", "en-US", "ta-IN"],
    )


def _detect_script(text: str) -> str:
    """Dominant-script detection via plain Unicode ranges -- unchanged from
    the original demo. Picks which Azure voice speaks a given line."""
    counts = {"si": 0, "ta": 0, "en": 0}
    for ch in text:
        cp = ord(ch)
        if 0x0D80 <= cp <= 0x0DFF:
            counts["si"] += 1
        elif 0x0B80 <= cp <= 0x0BFF:
            counts["ta"] += 1
        elif ch.isalpha() and cp < 128:
            counts["en"] += 1
    if not any(counts.values()):
        return "si"
    return max(counts, key=counts.get)


class MultilingualAzureTTS(tts_module.TTS):
    """Unchanged from the original demo -- routes each synthesize() call to
    one of three pre-built azure.TTS instances based on the dominant script
    in the text, since Azure's neural voices are each locked to one
    locale/persona."""

    def __init__(self, *, speech_key: str, speech_region: str) -> None:
        super().__init__(
            capabilities=tts_module.TTSCapabilities(streaming=False),
            sample_rate=24000,
            num_channels=1,
        )
        self._voices = {
            "si": azure.TTS(
                voice="si-LK-ThiliniNeural",
                language="si-LK",
                speech_key=speech_key,
                speech_region=speech_region,
            ),
            "en": azure.TTS(
                voice="en-US-JennyNeural",
                language="en-US",
                speech_key=speech_key,
                speech_region=speech_region,
            ),
            "ta": azure.TTS(
                voice="ta-IN-PallaviNeural",
                language="ta-IN",
                speech_key=speech_key,
                speech_region=speech_region,
            ),
        }

    def synthesize(
        self, text: str, *, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS
    ) -> tts_module.ChunkedStream:
        return self._voices[_detect_script(text)].synthesize(text, conn_options=conn_options)


def build_tts(provider: str):
    """Unchanged from the original demo -- see its docstring history for
    why Gemini TTS is the default (best voice quality) with a two-model
    FallbackAdapter for its small daily quota, Azure is the
    multilingual-voice-routing alternative, and ElevenLabs is kept in
    despite testing badly, as an intentional comparison option."""
    if provider == "azure":
        return MultilingualAzureTTS(
            speech_key=os.environ["AZURE_API_KEY"],
            speech_region=os.environ["AZURE_REGION"],
        )
    if provider == "elevenlabs":
        return elevenlabs.TTS(
            voice_id="21m00Tcm4TlvDq8ikWAM",
            model="eleven_multilingual_v2",
            api_key=os.environ["ELEVENLABS_API_KEY"],
        )
    return FallbackAdapter(
        [
            TimeoutBoundGeminiTTS(
                model="gemini-3.1-flash-tts-preview",
                voice_name="Kore",
                api_key=os.environ["GOOGLE_API_KEY"],
            ),
            TimeoutBoundGeminiTTS(
                model="gemini-2.5-flash-preview-tts",
                voice_name="Kore",
                api_key=os.environ["GOOGLE_API_KEY"],
            ),
        ],
        max_retry_per_tts=0,
    )


def build_llm():
    return google.LLM(model="gemini-2.5-flash", api_key=os.environ["GOOGLE_API_KEY"], temperature=0.2)


async def entrypoint(ctx: JobContext) -> None:
    # Re-seed (re-initialize the call-log schema) every job rather than
    # relying on hospital.db already being in the right shape -- see
    # seed.py/the original README's Deployment Part 2 for why a deployed
    # container's filesystem isn't guaranteed to carry it over between jobs.
    seed.run()

    await ctx.connect()

    participant = await ctx.wait_for_participant()
    try:
        metadata = json.loads(participant.metadata) if participant.metadata else {}
    except json.JSONDecodeError:
        metadata = {}

    stt_provider = metadata.get("stt_provider") or os.environ.get("STT_PROVIDER", "azure")
    tts_provider = metadata.get("tts_provider") or os.environ.get("TTS_PROVIDER", "gemini")
    language = metadata.get("language") or os.environ.get("DEFAULT_LANGUAGE", "en")
    if language not in LANGUAGES:
        language = "en"

    # call_id is the LiveKit room name (already unique per browser
    # connect(), see the frontend's useVoiceAgent.js) rather than a
    # separately generated id, so the frontend can look its own call's
    # outcome back up (GET /api/calls/{room}) without any new plumbing.
    call_id = ctx.room.name

    if db.active_call_count() >= MAX_CONCURRENT:
        db.log_missed_call(db.now(), language)
        busy_session = AgentSession(stt=build_stt(stt_provider.lower()), llm=build_llm(), tts=build_tts(tts_provider.lower()))
        await busy_session.start(
            agent=Agent(instructions="Say only the exact message you are given, then stop."),
            room=ctx.room,
        )
        await busy_session.say(BUSY_MESSAGE[language], allow_interruptions=False)
        await ctx.room.disconnect()
        return

    db.start_call(call_id, db.now(), language)
    userdata = CallState(call_id=call_id, language=language)

    session = AgentSession[CallState](
        userdata=userdata,
        stt=build_stt(stt_provider.lower()),
        llm=build_llm(),
        tts=build_tts(tts_provider.lower()),
    )

    async def _finalize_call() -> None:
        db.end_call(call_id, db.now(), userdata.outcome or "contained", userdata.routed_to)

    ctx.add_shutdown_callback(_finalize_call)

    await session.start(agent=HospitalAgent(language=language), room=ctx.room)
    await session.say(GREETING[language], allow_interruptions=True)


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
