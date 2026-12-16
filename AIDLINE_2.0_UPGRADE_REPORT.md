# AidLine 2.0 — Upgrade and Verification Report

## Scope completed in this pass

- Preserved the existing React/Vite/TypeScript + FastAPI + SQLAlchemy + SQLite product and all three portals.
- Preserved the existing AidLine Pulse architecture, event ledger, truth states, deterministic invariant checks, reconciliation, Chaos Lab, decision support, optional ML/LLM paths, map integration and existing operational APIs.
- Replaced permissive wildcard CORS with configurable exact-origin allowlisting. Local Vite and preview origins are allowed by default; LAN/deployment origins must be added to `CORS_ORIGINS`.
- Added baseline API security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy`.
- Added a production-mode guard that refuses the development JWT secret or a secret shorter than 32 characters when demo authentication is disabled.
- Added PWA metadata, a vector app icon and an offline shell page.
- Added a conservative service worker that caches only the static offline page, manifest and icon. It does not cache API responses, WebSocket traffic or evidence.
- Added responsive layout refinements, focus visibility, reduced-motion handling, mobile command-centre layout adjustments and touch interaction refinements.
- Added tests for security headers and CORS origin restriction.
- Removed embedded `.env` files and generated Python/TypeScript build artifacts from the distributable.

## Verification performed in this environment

| Check | Result |
|---|---|
| Python backend tests (`pytest -q`) before this pass | 22 passed |
| Python backend tests after this pass | **25 passed**, 2 FastAPI `on_event` deprecation warnings |
| Python compile check | **Passed** (`python -m compileall -q app alembic`) |
| Alembic migration check | **Passed** on a fresh temporary SQLite database; `alembic upgrade head` and `alembic check` reported no outstanding operations |
| Real Uvicorn startup / health check | **Passed**; server started and `/health` returned `status: ONLINE` |
| Frontend production build | **Not verified**. `node_modules` was absent; `npm run build` failed because React, Vite, Mapbox and type packages were not installed. `npm ci` was attempted but timed out while reaching the package registry; partial dependencies were removed from the release. |
| Browser/mobile/PWA runtime | Not verified in a browser in this environment |

## Existing capabilities retained

The supplied project already contained the Citizen, Control and Responder portals; incident creation/assignment/lifecycle; WebSocket updates and polling fallbacks; SQLite persistence; event and truth-state handling; invariant blocking; exception/reconciliation logic; offline action queue; evidence and bridge APIs; field-access reports; Mapbox integration; deterministic route-risk fallback; Chaos Lab; decision support; advisory ML and optional LLM extraction/analysis; and six-language localization.

The existing README and architecture documentation remain the source for detailed endpoint and workflow behavior.

## Explicit limitations — not represented as completed

- Demo login is not production authentication. There is no verified external identity provider, account recovery, MFA or production user provisioning.
- `NEED_ASSISTANCE` is not present in the supplied incident action contract and was not added in this pass.
- Offline action queue and reconciliation behavior exist in the supplied app, but this pass did not independently prove all lost-ACK, duplicate replay and conflict scenarios.
- The PWA shell does not provide offline dispatch, background GPS, guaranteed push notifications or emergency message delivery.
- Evidence bytes remain on the local filesystem; production requires private object storage, retention controls and malware/content inspection.
- Rate limiting, abuse prevention, WebSocket authentication/authorization hardening, encrypted backups, production observability, real identity verification and independent security review remain required before a real emergency-service pilot.
- Mapbox/Mapillary, LLM and other external providers remain optional and require credentials/configuration where applicable.
- This remains a demonstration/hackathon platform, not certified emergency infrastructure. Never rely on it as the sole channel for a real emergency.

## Required credential hygiene

The uploaded archive contained populated backend and frontend `.env` files. They have been removed from this deliverable. Invalidate/rotate the previously embedded Groq API key and JWT signing secret before using the project again. Restrict any Mapbox public token to the intended browser origins. Create local `.env` files from the supplied templates.

## Windows startup

From the extracted project root:
```powershell
.\start_aidline.ps1
```
or:
```powershell
start_aidline.bat
```

Manual startup is documented in `README.md`. For LAN testing, configure both frontend API/WS URLs and the backend CORS allowlist.
