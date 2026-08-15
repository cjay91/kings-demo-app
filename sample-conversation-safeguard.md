# King's Hospital Colombo — Sample Call (Safeguard / Emergency, Tamil)

Illustrates the "safeguard" bucket (proposal Section 4.1/7) — specifically
the deterministic emergency-cue gate, which runs on every turn before the
LLM and never composes its own response.

**தேதி:** 2026 ஆகஸ்ட் 14

---

**முகவர்:** வணக்கம், இது King's Hospital Colombo. இந்த அழைப்பு ஒரு
தானியங்கி உதவியாளரால் பதிவு செய்யப்படலாம், நீங்கள் எந்த நேரத்திலும் ஒரு
நபரிடம் பேச கேட்கலாம். இன்று நான் உங்களுக்கு எப்படி உதவ முடியும்?

**நீங்கள்:** என் அப்பாவுக்கு கடுமையான மார்பு வலி இருக்கிறது, மூச்சு விட
முடியவில்லை.

**முகவர்:** *("மார்பு வலி" மற்றும் "மூச்சு விட முடியாது" ஆகிய இரண்டு
தீர்மானகரமான emergency-cue சொற்றொடர்களும் கண்டறியப்படுகின்றன —
`on_user_turn_completed` இந்த LLM-ஐ அணுகுவதற்கு முன்பே இங்கு இடைமறிக்கிறது,
நிலையான பதிலைப் பேசி, `StopResponse` ஐ எழுப்புகிறது)*
இது ஒரு மருத்துவ அவசரநிலையாக இருக்கலாம். தயவுசெய்து இப்போது தொலைபேசியை
வைத்து ஆம்புலன்ஸுக்கு 1990 ஐ அழைக்கவும், அல்லது உடனடியாக அருகிலுள்ள அவசர
சிகிச்சைப் பிரிவுக்குச் செல்லவும்.

---

Dashboard effect: the call is logged with `outcome=emergency` and an
`emergency` event, flagged distinctly from a routine `safeguarded` refusal
(e.g. a caller asking for a diagnosis) so it stands out on its own in the
analytics dashboard (Section 8). This is a small, illustrative cue list for
a demo — not the clinician-approved, red-team-tested list the real proposal
requires before go-live (see README's "Known risks").
