# King's Hospital Colombo — Sample Call (General Inquiry, English)

Illustrates the "answer" bucket (proposal Section 4.1): the AI answers
end-to-end from the knowledge base via RAG, grounded in retrieved content,
with no booking logic and no invented facts.

---

**Agent:** Hello, this is King's Hospital Colombo. This call may be recorded
by an automated assistant, and you can ask for a person at any time. How can
I help you today?

**You:** Hi, what are your visiting hours?

**Agent:** *(calls `answer_general_inquiry("visiting hours")`, retrieves the
`visiting_hours` KB entry at high confidence)*
General ward visiting hours are 4 to 6 PM daily. For the ICU, it's one
visitor at a time, 5 to 5:30 PM, with the treating doctor's approval.

**You:** Great, and is there parking nearby?

**Agent:** *(calls `answer_general_inquiry("parking")`, retrieves the
`parking` KB entry)*
Yes — there's a multi-storey car park at the rear entrance on Hospital Road.
The first hour is free with a validated ticket from the OPD counter.

**You:** Perfect, thanks!

**Agent:** You're welcome. Thank you for calling King's Hospital Colombo,
have a good day!

---

Dashboard effect: one call logged with `outcome=contained`,
`language=en`, and two `general_inquiry` events.
