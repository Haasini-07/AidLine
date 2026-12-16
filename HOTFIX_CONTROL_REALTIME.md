# AidLine Control + Realtime Hotfix (2026-09-26)

## Root causes fixed
1. **Control blank-screen React crash:** `useMemo()` was called only after `state` loaded, changing hook order between renders.
2. **Cross-tab auth collision:** Control and Responder shared one `localStorage` JWT. Logging into R7/R8/R9 overwrote the Control token and caused hidden 401/403 failures. Auth is now tab-scoped with `sessionStorage`.
3. **All-or-nothing portal loading:** Control/Responder/Victim bundled critical state requests with optional field/bridge requests. One failing optional API could stop mission updates. Critical state now loads independently.
4. **Victim realtime fragility:** victim updates depended too heavily on WebSocket delivery. A 3-second state polling fallback was added.
5. **Responder action confusion:** only the valid next mission transition is now enabled.
6. **Rescue-team assignment UX:** Control now reads real responder status/current ownership and disables unavailable teams before sending invalid assignments.
7. **Chaos Lab role mismatch:** the UI defaulted to `CONTROL_OPERATOR`, but Chaos endpoints required `ADMIN`. Control operators can now run demo Chaos/Reset actions.
8. **Old SQLite schema issue:** the original Alembic migration could be marked applied while pre-existing persistence tables still missed newer columns. A repair migration was added.
9. **Map-key confusion:** current code is Mapbox, not MapTiler/Mapillary. Invalid `MLY|...`/non-Mapbox values no longer bring down the operational UI.
10. **Backend `.env` loading:** dotenv is loaded explicitly and launchers use `--env-file .env`.

## Exact environment setup
### `frontend/.env`
```env
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
VITE_EMERGENCY_PHONE=112
VITE_MAPBOX_TOKEN=pk.YOUR_PUBLIC_MAPBOX_TOKEN
VITE_MAPILLARY_TOKEN=
```

### `backend/.env`
```env
DATABASE_URL=sqlite:///./crisistruth.db
APP_SECRET=REPLACE_WITH_A_LONG_RANDOM_SECRET
DEMO_AUTH_ENABLED=true
MAPBOX_TOKEN=pk.YOUR_MAPBOX_TOKEN
LLM_PROVIDER=groq
LLM_API_KEY=
LLM_MODEL=openai/gpt-oss-20b
GROQ_API_KEY=
SENTRY_DSN=
LOG_LEVEL=INFO
```

For this build, `APP_SECRET` is the important backend application secret. `MAPBOX_TOKEN` enables live Mapbox Directions; without it, route-risk safely falls back. `GROQ_API_KEY` / `LLM_API_KEY` enable advisory text extraction, but are never required for the rescue state machine. `SENTRY_DSN` and Mapillary are optional.

## Run after replacing your existing project
### Backend PowerShell
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
alembic upgrade head
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --env-file .env
```

### Frontend PowerShell
```powershell
cd frontend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm install
npm run dev -- --host 0.0.0.0
```

Then open Control, Victim, and each responder in **separate tabs**. Tab-scoped auth now lets Control + R7 + R8 + R9 stay logged in simultaneously.

## Quick smoke test
1. Victim sends SOS.
2. Control sees incident within ~3 seconds even if WebSocket is unavailable.
3. Control assigns an AVAILABLE team.
4. Open Responder tab and sign in with that exact team id (for example R7).
5. Responder buttons progress in order: Accept Mission → En Route → Arrived → Rescued.
6. Victim status follows the same progression.
7. Control team becomes AVAILABLE again after RESCUED.
8. Chaos Lab works from the normal Control Operator session.
