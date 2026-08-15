# King's Hospital Voice Bot — Frontend

React + Vite web client for the voice agent. Deploys as its **own separate
Vercel project**, independent of the Python API project in the repo root —
see the main [README](../README.md#deployment) for why (short version:
Vercel's Python runtime treats a FastAPI app as a catch-all for static
files too, so mixing a real React build into that project risks the same
"file silently missing from the deployment" bugs already fought once
today).

## Local dev

```bash
npm install
npm run dev
```

Opens on `http://localhost:5173`. By default (`.env.development`) it calls
`http://localhost:8080/...` — run `backend/token_server.py` alongside this
for a fully local setup, or just point the `VITE_*` endpoint vars at the
deployed API instead. `recharts` 3.x needs a `react-is` peer override for
React 19 (already set in `package.json`'s `"overrides"`).

## Build

```bash
npm run build
```

Outputs to `dist/`.

## Deploying

1. Vercel dashboard → **Add New → Project** → import this same repo again
2. In the import screen, set **Root Directory** to `frontend`
3. Vercel auto-detects Vite — no other config needed
4. `.env.production` already points at the deployed API
   (`VITE_TOKEN_ENDPOINT`) — update it if that API's URL ever changes,
   since Vite bakes env vars in at build time, not read at runtime

## Structure

| Path | Purpose |
|---|---|
| `src/App.jsx` | Router shell — `/` (CallPage) and `/dashboard` (Dashboard) |
| `src/pages/CallPage.jsx` | The call UI: language select, call button, transcript, outcome badge |
| `src/pages/Dashboard.jsx` | The analytics dashboard — stat tiles + charts, polling the backend's dashboard-summary endpoint |
| `src/hooks/useVoiceAgent.js` | LiveKit Room lifecycle: token fetch, connect, mic publish, transcript + active-speaker state, post-call outcome lookup |
| `src/hooks/useDashboardData.js` | Polls the dashboard-summary endpoint every 5s |
| `src/hooks/useColorScheme.js` | Light/dark detection for chart colors (recharts needs concrete hex, not CSS vars) |
| `src/lib/vizPalette.js` | Chart color tokens — the dataviz skill's pre-validated (CVD-safe) reference palette |
| `src/components/LanguageSelect.jsx` | EN/SI/TA picker shown before connecting |
| `src/components/OutcomeBadge.jsx` | Shows the call's final outcome (contained/routed/safeguarded/emergency/missed) once logged |
| `src/components/CallButton.jsx` | Big connect/disconnect button, states for idle/connecting/connected |
| `src/components/StatusPill.jsx` | Connection status + who's currently speaking, per selected language |
| `src/components/Transcript.jsx` | Scrolling conversation view, per selected language |
| `src/components/Dashboard/StatTile.jsx` | KPI-row tile used on the dashboard |
| `src/App.css` | All styling for both pages |
