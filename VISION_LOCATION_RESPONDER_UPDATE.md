# AidLine — Vision + Location + Responder Evidence Update

## Added in this build

- Citizen SOS address now has a separate **Door / Flat No.** field.
- **Street / Road / Area autocomplete dropdown** uses Mapbox Geocoding v6 with a debounce and India filter.
- Current-location lookup reverse-geocodes coordinates into a readable address where possible.
- Citizen SOS photos and road-hazard photos are analyzed by **Groq Vision** using `qwen/qwen3.8-27b`.
- Groq returns a short advisory summary, issue type, severity, access assessment, observations, and confidence.
- AI output is explicitly advisory. It never directly assigns a responder or changes a road's verified state.
- Control > Field Intelligence now shows the evidence image + Groq summary + human Confirm / Passable / Dispute controls.
- Control incident details also show citizen SOS evidence and its Groq summary.
- Assigned responders see citizen incident evidence plus road-hazard evidence and the AI summaries.
- Human road decisions update the linked evidence state (`HUMAN_CONFIRMED`, `HUMAN_OVERRIDDEN`, or `DISPUTED`).
- If Groq is unavailable or Chaos Lab disconnects the LLM, the emergency workflow continues and the UI asks for manual review.
- New Alembic migration persists AI evidence analysis on old and new databases.

## Required backend migration

The supplied one-click launcher already runs this automatically:

```powershell
alembic upgrade head
```

## Start

From the AidLine project root:

```powershell
.\start_aidline.ps1
```

or double-click/run:

```text
start_aidline.bat
```

Manual backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
alembic upgrade head
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --env-file .env
```

Manual frontend:

```powershell
cd frontend
npm install
npm run dev -- --host 0.0.0.0
```
