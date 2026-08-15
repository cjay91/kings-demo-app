"""Agent tools for the three MVP "buckets" (proposal Section 4.1): answer a
general inquiry from the knowledge base, route a department/booking call to
a human, or hand back a fixed refusal for anything clinical. There is
deliberately no booking/channelling tool here at all -- Section 4.3 is
explicit that no booking logic lives in the AI.

Each tool receives RunContext[CallState] (see agent.py for the CallState
dataclass) so it can log a call_events row and update the call's running
outcome -- db.py's aggregates are what the analytics dashboard reads.
"""

import departments
import kb
from db import log_event, now
from livekit.agents import RunContext, function_tool

from agent_state import CallState

FIXED_REFUSAL = {
    "en": (
        "I'm not able to give medical advice, a diagnosis, or an interpretation of your "
        "results -- that needs a doctor. I can transfer you to a department if you'd like."
    ),
    "si": (
        "මට ඔබට වෛද්‍ය උපදෙස්, රෝග විනිශ්චය, හෝ ඔබේ ප්‍රතිඵල පිළිබඳ අර්ථකථනයක් දීමට "
        "නොහැකිය -- ඒ සඳහා වෛද්‍යවරයෙකු අවශ්‍යයි. ඔබ කැමති නම් මට ඔබව අංශයකට මාරු කළ හැක."
    ),
    "ta": (
        "எனக்கு உங்களுக்கு மருத்துவ ஆலோசனை, நோய் கண்டறிதல், அல்லது உங்கள் முடிவுகளின் "
        "விளக்கத்தை வழங்க முடியாது -- அதற்கு ஒரு மருத்துவர் தேவை. நீங்கள் விரும்பினால் "
        "உங்களை ஒரு பிரிவுக்கு மாற்றலாம்."
    ),
}


@function_tool()
async def answer_general_inquiry(context: RunContext[CallState], query: str) -> str:
    """Answer a general, non-clinical question about the hospital -- visiting
    hours, facilities, parking, billing/insurance, lab reports, how
    channelling works, etc. -- by retrieving grounded content from the
    hospital's knowledge base.

    Use this for any question that ISN'T about a specific doctor/appointment
    (use route_to_department for that) and ISN'T a request for medical
    advice/diagnosis (use decline_clinical_request for that).

    Args:
        query: The caller's question, in their own words/language.
    """
    ud = context.userdata
    result = kb.retrieve(query, ud.language)

    if result is None:
        log_event(ud.call_id, now(), "general_inquiry_not_found", query[:200])
        return (
            "NOT_FOUND: nothing in the knowledge base clears the confidence threshold for "
            "this question. Tell the caller you don't have grounded information on this "
            "specific point, and offer to route them to the right department instead of "
            "guessing -- never invent an answer."
        )

    log_event(ud.call_id, now(), "general_inquiry", result["source_id"])
    if ud.outcome is None:
        ud.outcome = "contained"
    return f"[grounded source: {result['source_id']}, confidence {result['score']:.2f}] {result['answer']}"


@function_tool()
async def route_to_department(context: RunContext[CallState], department: str) -> str:
    """Transfer the call to a hospital department for anything about a
    specific doctor, an appointment/booking, or channelling. This tool
    NEVER checks availability or books anything -- it only identifies the
    right department and hands off, matching the real PBX extension-mapping
    behaviour (proposal Section 5.2).

    Args:
        department: The department, specialty, or doctor's specialty the
            caller needs -- e.g. "cardiology" or "book an appointment with a
            pediatrician". Extract just the department/specialty, not the
            whole sentence.
    """
    ud = context.userdata
    match = departments.find_department(department)

    if match is None:
        log_event(ud.call_id, now(), "route_not_found", department[:200])
        return (
            f"No department matches '{department}'. Ask the caller which department they "
            "mean, or offer the general Channelling/Appointments desk as a safe default."
        )

    dept, is_fuzzy = match
    ud.outcome = "routed"
    ud.routed_to = dept["name"]
    log_event(ud.call_id, now(), "route", f"{dept['name']} ext.{dept['extension']}")

    fuzzy_note = (
        " This is an approximate match -- confirm the department name with the caller before "
        "announcing the transfer."
        if is_fuzzy
        else ""
    )
    return (
        f"ROUTE: transferring to {dept['name']} (extension {dept['extension']}).{fuzzy_note} "
        "Tell the caller, in their own language, that you're transferring them to that "
        "department now. Do not offer to check availability or book anything yourself."
    )


@function_tool()
async def decline_clinical_request(context: RunContext[CallState], topic: str) -> str:
    """Use this whenever the caller asks for a diagnosis, medication advice,
    interpretation of test results, or any other clinical judgement call.
    Returns a fixed, pre-approved refusal -- never compose a clinical answer
    yourself (proposal Section 7: "the model never composes clinical
    content").

    Args:
        topic: A short description of what the caller asked about, for logging.
    """
    ud = context.userdata
    ud.outcome = "safeguarded"
    log_event(ud.call_id, now(), "safeguard", topic[:200])
    return FIXED_REFUSAL.get(ud.language, FIXED_REFUSAL["en"])


HOSPITAL_TOOLS = [
    answer_general_inquiry,
    route_to_department,
    decline_clinical_request,
]
