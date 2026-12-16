# AidLine Final Verification

Prepared for the configured hackathon build.

## Verified

- Backend Python compile: PASS
- Alembic fresh-database upgrade through both migrations: PASS
- Backend automated tests: 18/18 PASS
- Real Uvicorn startup + `/health`: PASS
- Full mission smoke flow: SOS -> Control assignment -> R7 acknowledgement -> EN_ROUTE -> ARRIVED -> RESCUED -> responder released: PASS
- Control/Responder auth isolation: implemented with per-tab session storage
- Victim, Control and Responder realtime fallbacks: WebSocket + polling
- Chaos Lab operator access: enabled for CONTROL_OPERATOR
- Map failures: degrade without blocking operational state
- Groq failures: deterministic fallback without blocking SOS/dispatch
- TypeScript/TSX syntax parse across all 13 source files: PASS

## Provider configuration

- Mapbox browser map/geocoding: configured
- Mapbox server-side Directions: configured
- Groq advisory extraction: configured server-side only
- Mapillary token: configured but not required by the critical workflow

## Important test-environment note

The execution sandbox used to prepare this ZIP cannot resolve external provider hosts, so live authentication against Mapbox/Groq could not be performed from inside the sandbox. The application wiring, token format checks, startup, backend flow, and provider-failure fallback were tested. On a normal internet-connected machine, the configured provider calls will be attempted automatically.

A full `npm install` / Vite production build could not be run in the sandbox because npm registry packages were unavailable there. All 13 TypeScript/TSX source files passed TypeScript syntax parsing, and the backend + API integration tests passed.

## Start

From the project root on Windows PowerShell:

```powershell
.\start_aidline.ps1
```

Or double-click / run:

```text
start_aidline.bat
```

Manual backend:

```powershell
cd backend
if (!(Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
alembic upgrade head
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --env-file .env
```

Manual frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev -- --host 0.0.0.0
```

No desktop agent is required for AidLine.
