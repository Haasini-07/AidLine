
# AidLine
**When every second matters, stay connected to help.** Hackathon build for PS8 (compound-failure survival) + PS4 (dangerous exceptions) + PS5 (safe time-pressure decision support).

## Requirements
- Python 3.11–3.13 recommended
- Node.js 20+ (tested here with Node 22)

## Backend — exact Windows PowerShell startup
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
alembic upgrade head
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --env-file .env
```
Health: `http://localhost:8000/health` • API docs: `http://localhost:8000/docs`

## Frontend — exact startup
```powershell
cd frontend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm install
npm run dev -- --host 0.0.0.0
```
Local: `http://localhost:5173/victim`, `/control`, `/responder`.

Copy `frontend/.env.example` to `frontend/.env`. For LAN, replace localhost with the host computer IP, e.g. `VITE_API_URL=http://192.168.1.20:8000` and `VITE_WS_URL=ws://192.168.1.20:8000`. Other devices then open `http://192.168.1.20:5173/victim`, `/control`, `/responder`. Allow ports 5173/8000 through the host firewall if needed.

## One-click Windows launcher
From the project root run `start_aidline.bat` or right-click `start_aidline.ps1` → Run with PowerShell. Manual startup remains supported and is preferable for debugging.

## ML setup
```powershell
cd ml
..\backend\.venv\Scripts\python.exe generate_data.py
..\backend\.venv\Scripts\python.exe train.py
```
Synthetic assumptions are encoded in `generate_data.py`; metrics are calculated on a held-out test set and written to `ml/metrics/metrics.json`. The live demo's decision support remains deterministic-safe and exposes ML as advisory; Disconnecting the ML service proves fallback operation.

## Optional LLM
Set `LLM_API_KEY`, `LLM_PROVIDER`, and `LLM_MODEL` in the backend environment. The included provider boundary deliberately falls back to deterministic extraction unless a provider adapter is configured. No API key is exposed to the frontend and no critical operation depends on an LLM.

## Demo truthfulness
Real components include the frontend/backend, SQLite, WebSockets, event ledger, deduplication, truth state, invariant blocking, offline local queue/reconciliation behavior, decision planning, routing logic and ML training pipeline. Responders, control centres, network/ACK failures, SMS fallback, SOS surge and external emergency infrastructure are simulations.

## Database migrations
AidLine now includes Alembic. `alembic upgrade head` creates the full schema on a fresh database and safely adds the new persisted Bridge/Evidence/Access tables to the existing demo SQLite schema. The runtime still calls `Base.metadata.create_all()` as a boot-safety fallback for this hackathon build, but migrations are now the explicit schema history going forward.

```powershell
cd backend
.venv\Scripts\Activate.ps1
alembic upgrade head
```

Back up a real non-demo database before any schema migration.


### Keys actually needed for this build
- `APP_SECRET` (backend): required for signed demo JWTs; use a long random value.
- `VITE_MAPBOX_TOKEN` (frontend): optional but required for live map tiles; use a public Mapbox `pk.` token.
- `MAPBOX_TOKEN` (backend): optional but required for Mapbox Directions in route-risk; a valid Mapbox `pk.` or server-side `sk.` token works. Never put `sk.` in the frontend.
- `LLM_API_KEY`, `LLM_PROVIDER`, `LLM_MODEL`: optional/advisory. The critical rescue workflow works without them.
- `GROQ_API_KEY`: used server-side for advisory emergency-text extraction, with deterministic fallback on provider failure.
- `VITE_MAPILLARY_TOKEN`: configured for optional future street-level imagery; the critical workflow does not depend on it.

If Control stays on a loading screen after an upgrade, run `alembic upgrade head` from `backend`. The repair migration updates older persistence tables without deleting incident history. Control/Responder now also keep the core state feed alive if an optional field-intelligence endpoint fails.

## Tests
```powershell
cd backend
.venv\Scripts\Activate.ps1
pytest -q
```

## AidLine Pulse
AidLine Pulse is the resilience layer behind the three portals: Event Ledger → Truth Engine → Exception/Invariant safety → Recovery → Decision Support. Facts and safety are deterministic. ML is advisory. LLM output is optional explanation/extraction only; the operator remains responsible for high-impact decisions.

## Portal design
- `/victim`: mobile-first emergency request, citizen-friendly delivery language, status progression and emergency-call fallback.
- `/responder`: mobile-first field mission, persistent responder identity, visible connection/offline queue and large mission actions.
- `/control`: desktop operations workspace for incidents, teams, system health, exceptions, Chaos Lab and decision support.

## What works without AI
SOS creation, realtime dispatch, responder lifecycle, WebSockets, SQLite/event evidence, truth states, invariant blocking, Chaos Lab, offline queue/reconciliation, control-centre failover and deterministic decision scoring do not require an LLM. ML and LLM can both be disabled in Chaos Lab.

## UI / field-intelligence update
The Citizen portal can submit non-SOS road/access reports. These enter AidLine as `FIELD_REPORTED` evidence and are explicitly unverified. Control sees them in Field Access, and responders with an active mission receive them as Route Intelligence. A completed citizen SOS can be cleared locally with **Make a new request** without deleting the backend incident history.

## V5 Rebuilt experience
- Citizen ↔ assigned responder incident bridge (realtime WebSocket refresh)
- Citizen SOS camera evidence and road-block camera evidence
- Browser voice assistant using Web Speech API; it can fill the description and read live status aloud, but never sends SOS without a tap
- Rebuilt Citizen visual system, motion, responsive layouts and desktop custom cursor
- Responder citizen-bridge panel
- Evidence API (`/api/evidence`) with 5 MB image cap; public evidence remains UNVERIFIED by default

### Windows PowerShell — backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
alembic upgrade head
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --env-file .env
```
On later runs after pulling code changes, activate the existing `.venv`, run `alembic upgrade head`, then start uvicorn.

### Windows PowerShell — frontend
```powershell
cd frontend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm install
npm run dev -- --host 0.0.0.0
```
Open `/victim`, `/control`, and `/responder` on port 5173. For LAN testing, set `VITE_API_URL` and `VITE_WS_URL` in `frontend/.env` to the laptop's current hotspot IPv4 and restart Vite.

### Browser permissions
Camera, microphone, geolocation and speech recognition depend on browser/device permission and browser support. For phone camera/microphone APIs, some mobile browsers require a secure context (HTTPS); localhost is normally treated as secure, while a raw LAN HTTP address may not be. The file-picker fallback still works for evidence.

## V6 Official Product Layer

V6 adds operational GIS, responder verification of crowdsourced road intelligence, and an optional operational incident analyzer while preserving the AidLine Pulse safety model.

### Mapbox setup
Create `frontend/.env` from `.env.example` and set:

```env
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
VITE_EMERGENCY_PHONE=112
VITE_MAPBOX_TOKEN=pk.YOUR_PUBLIC_MAPBOX_TOKEN
```

For LAN testing, replace localhost in API/WS values with the laptop IPv4 address. The Mapbox browser token should begin with `pk.` and should be restricted to your allowed HTTP origins before public deployment. A Mapillary token beginning `MLY|` is a different service and must not be pasted into `VITE_MAPBOX_TOKEN`. Never expose a Mapbox `sk.` token to Vite.

Maps show operational context (incident coordinates, field-access reports, and control-centre context). V6 does not claim turn-by-turn emergency routing or road closure truth from the basemap provider.

### Operational AI Analyzer
Control operators can request an incident analysis. It summarizes only recorded operational signals and operator checks. It does not diagnose patients, rank human worth, predict survival, or autonomously dispatch. The deterministic analysis path works without an LLM; an LLM remains optional/advisory.

### Field-report truth semantics
Citizen road reports enter as `FIELD_REPORTED`. Responders can confirm blocked, mark passable, or dispute. Contradictions become `DISPUTED` rather than being silently overwritten.

### What remains production hardening
This hackathon build is a functioning product demonstration, not a certified emergency-service deployment. Production rollout would additionally require identity/RBAC, audit retention policy, encrypted object storage for evidence, rate limiting/abuse controls, hardened CORS/HTTPS, production database/message broker, observability, GIS/routing provider SLAs, accessibility/security audits, and validation with real emergency-response organizations.


## AidLine 2.0 hardening notes

- Browser CORS is restricted to the exact local Vite/preview origins by default. For LAN testing, add the frontend origin to `CORS_ORIGINS` in `backend/.env` (comma-separated, no wildcard).
- API responses include baseline browser security headers. `X-Request-ID` remains exposed for support/debugging.
- Demo login remains a deliberate hackathon shortcut. It is **not real identity verification**; do not expose demo role selection to public users or use it for live emergency operations. A production identity provider and user lifecycle are still required.
- If `DEMO_AUTH_ENABLED=false`, startup now rejects the development fallback secret and secrets shorter than 32 characters.
- The PWA manifest and installable shell are included. The service worker caches only the static offline page, manifest and icon; it deliberately does not cache incident APIs, WebSockets, or private evidence. Offline shell availability does not mean live dispatch works offline.
- `.env` files are excluded from the distributable archive. Copy the `.env.example` templates and supply your own credentials. Any credential previously embedded in an older AidLine ZIP should be rotated before reuse.

### LAN CORS example
If the laptop's LAN address is `192.168.1.20`, add this origin to `backend/.env`:
```env
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://192.168.1.20:5173
```
Keep `VITE_API_URL` and `VITE_WS_URL` in `frontend/.env` pointed at that same laptop address.
