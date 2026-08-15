"""RAG retrieval over Kings Hospital's (mocked) static knowledge base.

Mirrors db.py's existing "mock e-Channelling DB" framing: `kb/entries.json`
stands in for the hospital's real, Azure-hosted static knowledge base
(proposal Section 4.2/5.1) with a small set of hand-written general-inquiry
FAQ entries in English/Sinhala/Tamil, since no real Kings Hospital content
is available for this demo. Swapping this for the real Azure KB later means
changing load_entries()'s source and build_index()'s embedding call only --
retrieve()'s interface (query, language) -> best match or None stays the
same, matching db.py's own "swap the mock for the real thing later" pattern.

No vector DB: at ~20 entries, an in-memory list of (entry, embedding) pairs
scored by plain cosine similarity is simpler than standing up Chroma/Pinecone
for this scale, and avoids a new heavy dependency.
"""

import json
import math
import os
from pathlib import Path

from google import genai
from google.genai import types

KB_PATH = Path(__file__).parent / "kb" / "entries.json"
EMBED_MODEL = "gemini-embedding-001"
LANGUAGES = ("en", "si", "ta")

# Below this cosine-similarity score, retrieval counts as "nothing relevant
# found" rather than returning a weak/wrong match -- proposal Section 5.1:
# "If retrieval finds nothing sufficiently relevant, the agent says so and
# offers routing rather than improvising." Picked conservatively without
# real usage data; the real proposal would set this from Phase 0 benchmark
# numbers, not a guess (see README's "Known risks").
SIMILARITY_THRESHOLD = 0.55

_client = None
_index = None  # list of (entry_dict, {"en": vec, "si": vec, "ta": vec})


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    return _client


def _embed(texts: list[str], task_type: str) -> list[list[float]]:
    # task_type distinguishes how a KB entry (RETRIEVAL_DOCUMENT) vs. a
    # caller's question (RETRIEVAL_QUERY) gets embedded -- Gemini's
    # embedding model uses asymmetric representations for the two roles, and
    # mismatching them (e.g. embedding everything as plain text) measurably
    # hurts retrieval quality per Google's own documented guidance.
    result = _get_client().models.embed_content(
        model=EMBED_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type),
    )
    return [e.values for e in result.embeddings]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def load_entries() -> list[dict]:
    with open(KB_PATH, encoding="utf-8") as f:
        return json.load(f)


def build_index() -> None:
    """Embeds every KB entry once per language and caches in memory for the
    life of the process. Called lazily on first retrieve() rather than at
    import time, so importing kb.py (e.g. from a script or test that never
    calls retrieve()) never makes a network call."""
    global _index
    entries = load_entries()
    texts: list[str] = []
    slots: list[tuple[int, str]] = []  # (entry_idx, lang), parallel to texts
    for i, entry in enumerate(entries):
        for lang in LANGUAGES:
            texts.append(entry["text"][lang])
            slots.append((i, lang))

    vectors = _embed(texts, task_type="RETRIEVAL_DOCUMENT")

    per_entry_vecs: dict[int, dict[str, list[float]]] = {i: {} for i in range(len(entries))}
    for (entry_idx, lang), vec in zip(slots, vectors):
        per_entry_vecs[entry_idx][lang] = vec

    _index = [(entries[i], per_entry_vecs[i]) for i in range(len(entries))]


def retrieve(query: str, language: str = "en") -> dict | None:
    """Returns {"answer": str, "source_id": str, "score": float} for the
    best-matching KB entry, answered in `language`, or None if nothing
    clears SIMILARITY_THRESHOLD -- see that constant's docstring for why
    None is an expected, deliberate outcome here, not an error.

    language falls back to "en" if it isn't one of LANGUAGES, and matching
    itself is always done against the caller's own language's embeddings
    (not just English) so a Sinhala/Tamil question can match a KB entry
    without going through English at all.
    """
    if _index is None:
        build_index()

    lang = language if language in LANGUAGES else "en"
    (query_vec,) = _embed([query], task_type="RETRIEVAL_QUERY")

    best_score = -1.0
    best_entry = None
    for entry, vecs in _index:
        score = _cosine(query_vec, vecs.get(lang, vecs["en"]))
        if score > best_score:
            best_score = score
            best_entry = entry

    if best_entry is None or best_score < SIMILARITY_THRESHOLD:
        return None

    return {
        "answer": best_entry["text"][lang],
        "source_id": best_entry["id"],
        "score": best_score,
    }
