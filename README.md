# King's Hospital Voice Bot — MVP Demo

A working prototype matching the **MVP Proposal (v2.0)** sent to Kings
Hospital Colombo — not the earlier booking-lookup prototype this repo
started as. The AI does exactly three things:

1. **Answers general inquiries** (visiting hours, facilities, parking,
   billing, lab reports, etc.) end-to-end via a retrieval-augmented (RAG)
   pipeline over a mock static knowledge base, in English, Sinhala and
   Tamil, caller-selected at the opening prompt.
2. **Routes department/booking calls to a person.** The AI performs no
   booking logic at all — it identifies the right department and transfers
   the call, simulating PBX extension mapping.
3. **Safeguards everything else.** Clinical requests get a fixed, approved
   refusal. Emergency cues trigger an immediate, deterministic escalation
   that never reaches the language model.

Alongside the voice agent, a live analytics dashboard tracks call volumes,
language mix, intent distribution, containment vs. routed outcomes, missed
calls, and recent call activity — see "Analytics dashboard" below.

This is a sample/demo built to demonstrate that proposal, not the production
system — see "Known risks & what's mocked" at the bottom before treating it
as more than that.

## Repository layout

```
backend/    Python: the voice agent, RAG/KB, call-log DB, token server, Vercel API
frontend/   React + Vite web client: the call page and the analytics dashboard
```

## Architecture

```
React frontend (frontend/)  →  LiveKit room  →  LiveKit Agent worker (backend/agent.py)
                                                  ├─ Azure STT (en/si/ta, continuous language-ID)
                                                  ├─ Gemini 2.5 Flash (LLM + tool-calling)
                                                  ├─ Deterministic emergency-cue gate
                                                  │  (on_user_turn_completed -- never reaches the LLM)
                                                  ├─ Tools (backend/tools.py):
                                                  │    answer_general_inquiry -> kb.py (RAG)
                                                  │    route_to_department    -> departments.py
                                                  │    decline_clinical_request (fixed refusal)
                                                  ├─ GeminiTTS, with fallback to a second model
                                                  │  if the primary hits its daily quota
                                                  └─ Every call logged to hospital.db (db.py)
                                                     for the analytics dashboard
```

The STT/LLM/TTS provider cascade (Azure STT + Gemini LLM + GeminiTTS,
with an Azure/ElevenLabs TTS fallback and a Google Chirp STT alternative) is
unchanged from the original prototype -- see "Provider debug panel" below
and the inline comments in `backend/agent.py` for why this cascade was
chosen over two earlier architectures that were tried and dropped.

## What changed from the original prototype

The original version of this repo answered doctor/booking questions
end-to-end by querying a mock e-Channelling database (search consultants,
sessions, availability, running number). The MVP proposal defines the
opposite shape of system: **no booking logic in the AI at all**. That
booking flow has been removed entirely, replaced by the RAG/routing/safeguard
buckets above. If you're looking for the old booking demo, see git history
before this rebuild.

## Files

| File | Purpose |
|---|---|
| `backend/kb/entries.json`, `backend/kb.py` | Mock static knowledge base + RAG retrieval (Gemini embeddings, cosine similarity). Stands in for the hospital's real Azure-hosted KB — see kb.py's docstring |
| `backend/departments.py` | Department -> PBX extension mapping (mocked), with the same fuzzy name-matching approach as the old doctor lookup |
| `backend/tools.py` | The three agent tools, one per MVP "bucket": `answer_general_inquiry`, `route_to_department`, `decline_clinical_request` |
| `backend/agent_state.py` | `CallState` — per-call session userdata (call id, language, running outcome) shared between agent.py and tools.py |
| `backend/db.py` | SQLite call-log store (`calls`, `call_events`) + the aggregation queries behind the analytics dashboard |
| `backend/seed.py` | Initializes the call-log schema. Called by `agent.py` on every job (not just once) — see Deployment Part 2 |
| `backend/agent.py` | The LiveKit Agents worker: STT/LLM/TTS cascade, the deterministic emergency-cue gate, per-call logging — **runs on a persistent host, not Vercel** (see Deployment) |
| `backend/token_server.py` | Local FastAPI + uvicorn server: mints LiveKit room tokens, provider status, and the dashboard/call-outcome endpoints, for local dev only |
| `backend/api/index.py` | FastAPI app deployed to Vercel — mirrors token_server.py's routes for production. The (simple, non-React) web client HTML is embedded directly in this file as a string (see Deployment for why) |
| `backend/public/index.html` | The same simple web client HTML, for local dev only (`python -m http.server`). Must be kept in sync with the copy embedded in `api/index.py` if edited |
| `frontend/` | The real (React) web client — a separate Vite app with its own `pages/CallPage.jsx` (the call UI) and `pages/Dashboard.jsx` (the analytics dashboard), deployed as its own Vercel project. See `frontend/README.md` and Deployment Part 3 |
| `backend/requirements.txt` | Deps shared by `token_server.py` and `api/index.py` (FastAPI, uvicorn, livekit-api, python-dotenv) |
| `backend/requirements.lock` | Full deps for `agent.py` (livekit-agents, Google + Azure + OpenAI plugins, `google-genai` for KB embeddings) — named `.lock` instead of `agent-requirements.txt` on purpose, see Deployment Part 2 |
| `backend/Dockerfile`, `backend/.dockerignore` | Generated by `lk agent create`, then hand-fixed (see Deployment Part 2) — committed since they're account-agnostic and reusable |

## Setup

### 1. Install dependencies

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows Git Bash; use .venv\Scripts\activate.bat for cmd.exe
cd backend
pip install -r requirements.txt -r requirements.lock
```

(`requirements.txt` covers both the local token server and the Vercel
function; `requirements.lock` covers the agent worker's much heavier
dependencies, kept separate so Vercel's build never has to touch them — see
Deployment below for why it's named `.lock` instead of the more obvious
`agent-requirements.txt`.)

### 2. Get credentials

- **LiveKit**: create a free project at https://cloud.livekit.io — you need
  the project URL, API key, and API secret. (Self-hosting is also an option;
  point `LIVEKIT_URL` at your own server instead.)
- **Gemini**: get an API key from https://aistudio.google.com/apikey — used
  for the LLM, TTS (`GeminiTTS`), and the knowledge-base embeddings
  (`kb.py`), no Google Cloud service account required for any of those.
- **Azure Speech**: in the [Azure Portal](https://portal.azure.com), create
  a "Speech" resource, then grab its key and region from "Keys and
  Endpoint". This is the default STT provider.
- **Google Cloud service account** (optional): only needed if you want to
  try `STT_PROVIDER=chirp` (Google Cloud Speech-to-Text's `chirp_2` model)
  instead of Azure — see `.env.example` for where to get one and how to
  format it. Skip this entirely if you're sticking with Azure STT.

Copy `backend/.env.example` to `backend/.env` and fill in all values:

```bash
cp backend/.env.example backend/.env
```

### 3. Initialize the call-log database

```bash
cd backend
python seed.py
```

Creates `hospital.db` with the empty `calls`/`call_events` schema the
analytics dashboard reads from.

### 4. Run the agent (quick local test, no browser needed)

```bash
cd backend
python agent.py console
```

This opens a local mic/speaker test loop directly in your terminal — try
saying something from each bucket (a general question, a department
request, and a clinical/emergency phrase) to exercise all three paths plus
the deterministic emergency gate before wiring up the browser client.

### 5. Run the full stack (browser client)

In three separate terminals:

```bash
# Terminal 1 — the agent worker, waits for a room to join
cd backend && python agent.py dev

# Terminal 2 — the token server, for the web client to get a room token
cd backend && python token_server.py

# Terminal 3 — the web client. Either the real React one:
cd frontend && npm install && npm run dev     # http://localhost:5173
# (Node 20+ recommended; recharts 3.x needs a react-is override for React
# 19, already set in frontend/package.json's "overrides")

# ...or the simple zero-build fallback:
cd backend/public && python -m http.server 5500       # http://localhost:5500
```

Open whichever client you started, pick a language, click **Connect**,
allow microphone access, and speak.

## Example things to try saying

- English: "What are your visiting hours?" / "I need to see a cardiologist"
  / "What medicine should I take for this?" / "I have severe chest pain"
- Sinhala: "ඔබේ රථ නැවැත්වීමේ ස්ථානය කොහෙද?" (Where's your parking?) /
  "මට හෘද රෝග විශේෂඥ වෛද්‍යවරයෙකු ඕන" (I need a cardiologist)
- Tamil: "ஆய்வக அறிக்கைகள் எப்போது கிடைக்கும்?" (When are lab reports
  ready?) / "எனக்கு மார்பு வலி இருக்கிறது" (I have chest pain — emergency cue)

See `sample-conversation-general-inquiry.md`, `sample-conversation-routing.md`,
and `sample-conversation-safeguard.md` for full example transcripts of each
bucket.

## Analytics dashboard

Open `/dashboard` in the React frontend (a link is in the header) for a
live view of: call volumes by hour, language mix, intent distribution,
containment vs. routed vs. safeguarded vs. emergency vs. missed outcomes,
missed calls by hour, and recent call activity — all read from real calls
logged to `hospital.db` as you make them (`backend/db.py`).

- **"Missed calls" is simulated.** There's no real ~30-channel PBX here, so
  `agent.py`'s `MAX_CONCURRENT_CALLS` (default 3) stands in for it at a
  scale actually demonstrable from a few browser tabs — open that many
  calls at once to see the missed-call panel populate.
- **"Recent calls" stands in for "caller history."** Real repeat-caller
  tracking needs a stable caller identifier (phone/ANI from a PBX); this
  demo has neither, so it shows recent activity instead of pretending to
  track callers it can't actually identify.
- **Only live in local dev.** `agent.py` (LiveKit Cloud Agents) and the
  token-serving API (Vercel) are different processes on different
  infrastructure once deployed, with no shared disk — see `db.py`'s module
  docstring. The dashboard endpoints still exist in the deployed API for
  structural parity, but will show mostly-empty data there.

## Deployment

Vercel can only host part of this app. Its functions are short-lived
(spin up per request, then shut down) — `agent.py` needs to stay connected
to LiveKit continuously, waiting to be dispatched into rooms, which no
serverless platform (Vercel included) supports. So deployment splits in two:

- **Web client + token endpoint → Vercel** (`backend/`, as its own project)
- **Agent worker → LiveKit Cloud Agents** (a persistent-process host built
  for exactly this)
- **React frontend → Vercel** (`frontend/`, as a separate project)

### Part 1 — Web client + token endpoint on Vercel

`backend/api/index.py` is a FastAPI app and, per Vercel's docs, becomes
**the single Vercel Function for the whole project** — every request
funnels through it. It explicitly defines every route this app needs:
`GET /`, `GET /api/livekit_token`, `GET /api/provider_status`,
`GET /api/dashboard/summary`, and `GET /api/calls/{call_id}` — rather than
relying on Vercel's claimed (and, in live testing on this project,
unreliable) precedence for serving static files separately from a Python
function.

`INDEX_HTML` is embedded directly in `api/index.py` as a string literal, NOT
read from `public/index.html` at runtime — Vercel's Python bundler only
includes files it can trace through actual Python imports, and a file opened
via a plain path string doesn't qualify (confirmed via a live
`FileNotFoundError`, even with `vercel.json`'s `includeFiles` configured to
force it in). If you edit the web client, update it in BOTH
`backend/public/index.html` and `INDEX_HTML` in `backend/api/index.py`.
`backend/requirements.lock` stays out of what Vercel installs via
`backend/.vercelignore`, since the agent's dependencies (livekit-agents,
`google-genai`, Google/Azure plugins) are unrelated and much heavier.

1. Push this repo to GitHub (or GitLab/Bitbucket), then import it in the
   [Vercel dashboard](https://vercel.com/new).
2. In the import screen, set **Root Directory** to `backend` — this project
   now lives in a subdirectory, not the repo root.
3. In **Project Settings → Environment Variables**, add:
   - `LIVEKIT_API_KEY`
   - `LIVEKIT_API_SECRET`
   - `LIVEKIT_URL`
   - `AZURE_API_KEY`
   - `AZURE_REGION`
   - `GOOGLE_API_KEY`
   - `GOOGLE_SERVICE_ACCOUNT_JSON` (same single-line compacted JSON used
     for the agent worker's secret, see Part 2)
   - `ELEVENLABS_API_KEY`

   These give `/api/provider_status` (used by the frontend's hidden debug
   panel) its own copy of the same STT/TTS credentials to check them live.
   It only ever returns a status string (ok/error/quota_exceeded), never the
   credential values themselves — but it does mean this Vercel function now
   holds copies of every provider credential, a real increase in blast
   radius if it were ever compromised. Acceptable for a demo with no other
   auth; wouldn't be a good pattern to carry into anything real.
   (Vercel reads these directly — it does not read your local `.env` file,
   which isn't deployed at all.)
4. Deploy. Your client is now live at `https://<your-project>.vercel.app`,
   calling `/api/livekit_token` etc. on the same origin.

If you'd rather deploy from the CLI: `npx vercel` from inside `backend/`,
then `npx vercel env add LIVEKIT_API_KEY` (repeat for the other seven) and
`npx vercel --prod`.

### Part 2 — Agent worker on LiveKit Cloud Agents

Install the LiveKit CLI (Windows: `winget install LiveKit.LiveKitCLI`; Mac:
`brew install livekit-cli`; Linux: see the [livekit-cli
repo](https://github.com/livekit/livekit-cli)), then authenticate from
inside `backend/` — this needs your own interactive browser login, so it has
to run from your own machine/CI, not something that can be done on your
behalf:

```bash
cd backend
lk cloud auth
```

The `Dockerfile`, `.dockerignore`, and `requirements.lock` in `backend/` are
already fixed up and ready to deploy as-is. If you're curious why they look
the way they do, or if you ever run `lk agent create` fresh in a similar
project and hit the same issue:

`lk agent create`/`lk agent deploy` refuse to proceed unless they can find
`livekit-agents` listed in a **specifically-named** dependency file —
`requirements.txt`, `requirements.lock`, `pyproject.toml`, `Pipfile`, or a
handful of lock files (hardcoded in the CLI's own source, not
configurable). Since `backend/requirements.txt` is intentionally the
*lightweight* one (for the Vercel token function) and doesn't list
`livekit-agents`, the CLI's check fails against a custom-named file like
`agent-requirements.txt` — it isn't in that recognized list. The fix:
name the agent's real dependency file `requirements.lock` instead. It's on
the CLI's recognized list (and gets picked over `requirements.txt` when
both exist, since lock-style files rank higher in its own priority logic),
while Vercel completely ignores it (Vercel only reads `requirements.txt`,
`pyproject.toml`, or `Pipfile`) — so one rename satisfies both tools
without either seeing the other's dependencies. The generated `Dockerfile`
also needs its `COPY requirements.txt ./` and
`RUN pip install --no-cache-dir -r requirements.txt` lines pointed at
`requirements.lock` instead — already done here.

One more real gotcha worth knowing about if you ever regenerate these
files: `lk agent create`'s default `.dockerignore` does **not** exclude
`gcp-service-account.json` (only `.env`/`.env.*`) — if that file exists
locally, `COPY . .` in the Dockerfile bundles it straight into the
container image. It's excluded here now, but if you ever hand-run
`lk agent create` again and it regenerates `.dockerignore`, check that
line survived.

Set secrets (these become the container's environment variables), from
inside `backend/`:

```bash
lk agent update-secrets --secrets "GOOGLE_API_KEY=your_gemini_key,AZURE_API_KEY=your_azure_key,AZURE_REGION=your_azure_region"
```

Or point `--secrets-file` at your local `.env` instead, which picks up
everything at once:

```bash
lk agent update-secrets --secrets-file .env --overwrite
```

**Switching the deployed agent's STT provider** without a full redeploy:
`STT_PROVIDER` is just another secret, so updating it alone (which
restarts the agent, per `update-secrets`' own behavior) is enough —
no code change or `lk agent deploy` needed:

```bash
lk agent update-secrets --secrets "STT_PROVIDER=chirp" --overwrite
# ...or back to the default:
lk agent update-secrets --secrets "STT_PROVIDER=azure" --overwrite
```

Then create and deploy, from inside `backend/`:

```bash
lk agent create --region ap-south   # one-time; registers the agent, writes livekit.toml
lk agent deploy                     # redeploy any time you change agent.py etc.
lk agent status
lk agent logs                       # tails continuously — Ctrl+C to stop
```

(`--region` is required non-interactively; pick whichever of `us-east`,
`eu-central`, `ap-south` is closest to your actual users — `ap-south` for
a Colombo-based hospital.) `lk agent create` writes `backend/livekit.toml`
with your account's actual agent ID — that file is git-ignored since it's
tied to your specific LiveKit account, not something to share or reuse
across deployments.

Once both parts are live, the web client creates a LiveKit room via
`/api/livekit_token`, and your LiveKit Cloud-hosted agent worker picks up
that room dispatch automatically — same flow as local dev, just with both
halves running remotely instead of on your machine.

### Part 3 — React frontend on Vercel

`frontend/` is a separate Vite + React app — see `frontend/README.md`.
Deploys as its own Vercel project (same repo, different **Root
Directory**), entirely independent of the Python API project in Part 1:

1. Vercel dashboard → **Add New → Project** → import this same repo again
2. Set **Root Directory** to `frontend`
3. Vercel auto-detects Vite — no other config needed, just deploy
4. `frontend/.env.production` already points every `VITE_*` endpoint at the
   deployed API from Part 1 — update it if that URL ever changes (Vite
   bakes env vars in at build time, so this needs a rebuild to take
   effect, not just a settings change)

## Provider debug panel

The frontend has a hidden panel for switching STT/TTS provider per call and
checking whether each is likely to actually work right now, without
touching env vars or redeploying anything. It's deliberately not visible
by default (a real caller should never see it) — click the small, low-
contrast **•** dot at the very bottom of the page (below the footer text)
to reveal it.

- **STT**: Azure or Google Chirp. **TTS**: Gemini, Azure, or ElevenLabs.
  Selection is read once at connect time (sent as LiveKit participant
  metadata, alongside the caller's chosen language — see
  `/api/livekit_token` and `agent.py`'s `entrypoint()`) — switching mid-call
  does nothing, hence the picker being disabled while a call is active.
- Each option shows a live status badge (ready / quota exceeded / error)
  from `/api/provider_status`, which actually calls out to each provider
  rather than just checking that a key is present. Built after Gemini's
  TTS quota got silently exhausted more than once during testing with the
  only symptom being total silence on a real call — this panel is meant to
  catch that *before* you burn a test attempt on it.
- **ElevenLabs is deliberately included despite testing badly** — its TTS
  API rejects an explicit `si` language code on every model, and a live
  roundtrip test found it substituting literal English words phonetically
  written in Sinhala script for words it couldn't handle. Kept as an option
  specifically so it can be heard and compared directly rather than taken
  on faith.

## Known risks & what's mocked

New risks introduced by this MVP rebuild:

- **The knowledge base is entirely mock content.** `backend/kb/entries.json`
  is ~20 hand-written FAQ entries, not real Kings Hospital policy — swap
  its content (and, later, its source) for the real thing before treating
  any answer as authoritative.
- **PBX routing is simulated, not real.** `route_to_department` never
  touches an actual PBX; it announces a transfer to a mocked extension.
  There's no real telephony layer in this demo at all.
- **The concurrency ceiling is a demo-scale stand-in.** `MAX_CONCURRENT_CALLS`
  (default 3) simulates the proposal's ~30-channel PBX ceiling at a scale
  actually demonstrable from a few browser tabs — it is not derived from
  any real capacity number.
- **Sinhala/Tamil embedding quality for RAG is unverified.** `kb.py` embeds
  each KB entry in all three languages and matches against the caller's own
  language, but how well `gemini-embedding-001` actually performs on
  Sinhala/Tamil query text hasn't been checked against real usage — only
  against the hand-written KB entries themselves.
- **The emergency-cue list is illustrative, not clinically validated.**
  `agent.py`'s `EMERGENCY_CUES` is a small multilingual keyword list for
  demo purposes — not the clinician-approved, red-team-tested list the real
  proposal requires before go-live (Section 7/Annexure A).
- **The "live" dashboard is local-dev-only as shipped.** See "Analytics
  dashboard" above — `agent.py` and the Vercel API don't share a disk once
  deployed, so the dashboard endpoints return real data locally and mostly
  empty data in a split deployment.
- **"Caller history" is really "recent calls."** No stable caller identity
  exists in this demo (see `db.recent_calls`'s docstring) to track repeat
  callers.

Risks carried over from the original prototype (still apply):

- **Sinhala STT accuracy is only lightly verified** — a synthetic
  TTS-generated audio clip round-tripped through Azure STT came back with
  2 word-level misses out of ~7 words. That's one data point on synthetic
  audio, not real speech.
- **Google's Cloud Text-to-Speech was dropped entirely** — confirmed zero
  voices for Sinhala. The Gemini Live API also hard-rejects Sinhala as a
  language code. Neither is fixed by a minor config change.
- **Gemini TTS models have small, fixed daily quotas** that don't scale
  with billing tier — `agent.py` wraps TTS in a `FallbackAdapter` with a
  second model, but that fallback is also a preview model with its own cap.
- **Database is a local SQLite file, no concurrency handling.**
  `agent.py` re-seeds the schema fresh on every job (see Deployment Part 2),
  so nothing persists between agent-worker restarts anyway.
- **No auth on the token endpoint** — anyone who can reach `/token` (local)
  or `/api/livekit_token` (deployed) gets a room token. Fine for a demo;
  would need real patient auth before any real deployment.
- **Each browser tab/connect() gets its own LiveKit room**, named from a
  fresh `client_id` — required so LiveKit's auto-dispatch (which only
  triggers on a room's first creation) reliably picks up every call.
