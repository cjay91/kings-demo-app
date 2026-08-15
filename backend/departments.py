"""Department -> PBX extension mapping, standing in for the real hospital
PBX's extension plan (proposal Section 5.2/9: "the agent confirms the
department and transfers the call through PBX extension mapping, for
example extension 300 routing to 301"). No real PBX exists in this demo, so
route_to_department() in tools.py only *simulates* the transfer (announces
it, ends the call) -- see README's "known risks" for why that's the honest
framing rather than pretending a live transfer happens.

Fuzzy name matching reuses db.py's exact approach (rapidfuzz partial_ratio
against both English and Sinhala/Tamil text, same threshold rationale): a
caller says a department name approximately or in their own language/script,
and this still resolves to the right extension instead of only matching an
exact English substring.
"""

import re

from rapidfuzz import fuzz

# Threshold matches db.py's NAME_FUZZY_THRESHOLD -- same reasoning: legitimate
# near-miss department names score well above this, unrelated department
# names don't.
FUZZY_THRESHOLD = 80

# (extension, English name, Sinhala name, Tamil name)
DEPARTMENTS = [
    (301, "Cardiology", "හෘද රෝග", "இதயவியல்"),
    (302, "Orthopaedics", "අස්ථි රෝග", "எலும்பியல்"),
    (303, "Pediatrics", "ළමා රෝග", "குழந்தை மருத்துவம்"),
    (304, "Dermatology", "සම් රෝග", "தோலியல்"),
    (305, "ENT", "කන් නාසය උගුර රෝග", "காது மூக்கு தொண்டை"),
    (306, "General Medicine", "සාමාන්‍ය වෛද්‍ය", "பொது மருத்துவம்"),
    (307, "Gynaecology", "ස්ත්‍රී රෝග", "மகளிர் மருத்துவம்"),
    (308, "Channelling / Appointments", "Channelling / හමුවීම්", "Channelling / நேரம் பதிவு"),
    (309, "Billing", "බිල්පත් කවුළුව", "பில்லிங்"),
    (310, "Admissions", "ඇතුළත් වීමේ කවුළුව", "அனுமதி மேசை"),
]


def find_department(query: str) -> tuple[dict, bool] | None:
    """Returns ({"extension", "name", "name_si", "name_ta"}, is_fuzzy) for
    the best department match, or None if nothing clears FUZZY_THRESHOLD.
    Tries an exact substring match (either direction, in any of the three
    names) first, then falls back to fuzzy matching -- same two-stage
    approach as db.py's search_doctors_by_name."""
    q = query.strip().lower()
    if not q:
        return None

    for ext, name, name_si, name_ta in DEPARTMENTS:
        for n in (name.lower(), name_si, name_ta):
            # Word-boundary match for "the department name appears in the
            # caller's query" -- a bare substring check here let short
            # names like "ENT" spuriously match any word that merely
            # CONTAINS "ent" as a letter sequence (e.g. "appointment",
            # "different") -- confirmed live: "I need a cardiologist
            # appointment" matched ENT before this fix, purely because
            # "appointment" ends in "ent". `\b` still works correctly
            # around Sinhala/Tamil text -- Python's `re` treats Unicode
            # letters as word characters by default.
            # The reverse direction (`q in n`) stays a plain substring
            # check -- safe because there the QUERY is the short side (e.g.
            # a caller just saying "cardio"), not the department name.
            if re.search(rf"\b{re.escape(n)}\b", q) or q in n:
                return {"extension": ext, "name": name, "name_si": name_si, "name_ta": name_ta}, False

    scored = []
    for ext, name, name_si, name_ta in DEPARTMENTS:
        score = max(
            fuzz.partial_ratio(query, name),
            fuzz.partial_ratio(query, name_si),
            fuzz.partial_ratio(query, name_ta),
        )
        scored.append((score, ext, name, name_si, name_ta))
    scored.sort(reverse=True)

    if not scored or scored[0][0] < FUZZY_THRESHOLD:
        return None

    score, ext, name, name_si, name_ta = scored[0]
    return {"extension": ext, "name": name, "name_si": name_si, "name_ta": name_ta}, True
