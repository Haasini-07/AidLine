# AidLine — Persistence Correctness Pass

This work session intentionally completed **one** prioritized section only:
**A. Persistence Correctness** from `BUILD_PROMPT_V7_CONTINUATION.md`.
The existing security, mission-state, realtime, offline, route-risk, chaos,
and frontend behavior was preserved rather than rewritten.

## Completed in this pass

### 1. Bridge messages now survive backend restarts

- Added a real SQLAlchemy `BridgeMessage` model.
- `GET /api/incidents/{id}/bridge` now queries SQL instead of an in-process
  Python dictionary.
- `POST /api/incidents/{id}/bridge` now commits the message to SQL before
  broadcasting it over WebSocket.
- Existing server-derived sender identity and responder ownership checks were
  preserved.

### 2. Evidence metadata now survives backend restarts

- Added a real SQLAlchemy `Evidence` model.
- `POST /api/evidence` still writes the evidence bytes to the existing local
  `backend/evidence/` directory, but metadata is now committed to SQL.
- `GET /api/evidence` now queries persisted records and retains the existing
  optional `incident_id` filter.
- Persisted fields include the existing API fields plus storage filename,
  MIME type, byte size, optional latitude/longitude and optional capture time
  columns for later expansion.

Important limitation: this pass persists **metadata** in SQL; evidence bytes
still use local filesystem storage. The current data-URL upload API does not
receive a true client-side original filename, so `original_filename` remains
the generated stored filename for backward compatibility.

### 3. Access / road reports now survive backend restarts

- Added a real SQLAlchemy `AccessConstraint` model.
- Create, list and verification endpoints now read/write SQL.
- `FIELD_REPORTED -> STALE` remains derived at read time rather than mutating
  the underlying persisted report.
- Existing JWT-derived `verified_by` behavior is preserved.
- Route-risk and the incident analyzer now consume the persisted access-report
  rows instead of the removed process-memory list.

### 4. Removed the three process-memory stores

The backend no longer uses module-level `bridge_messages`, `evidence_index`,
or `access_constraints` as operational storage.

`POST /api/reset` now clears the three persisted metadata tables as well as
the existing demo incident/event/safety data. It intentionally does not delete
binary evidence files from disk.

### 5. Added Alembic migration support

Added:

- `backend/alembic.ini`
- `backend/alembic/env.py`
- `backend/alembic/script.py.mako`
- `backend/alembic/versions/48c535961d2d_initial_schema.py`
- `alembic>=1.14,<2` in `backend/requirements.txt`

The initial migration describes the complete current schema. Its create
operations use `if_not_exists` so it can also establish Alembic history over
the compact pre-migration AidLine SQLite schema while adding the new
persistence tables.

The runtime `Base.metadata.create_all()` remains as a hackathon/demo boot
fallback; Alembic is now the explicit migration path going forward.

### 6. Model organization and test bootstrap

- Moved SQLAlchemy model declarations into `backend/app/models.py` so the
  application and Alembic share one metadata definition.
- Added `backend/app/__init__.py`.
- Added `backend/pytest.ini` with `pythonpath = .`, so the prompt's exact
  `pytest -q` command works from `backend/` in this environment.

### 7. Startup documentation / launchers

The README, `start_aidline.bat`, and `start_aidline.ps1` now run:

`alembic upgrade head`

before starting FastAPI.

## Verification actually performed

### Before source changes

- First raw `pytest -q` attempt: **failed during collection** because the
  sandbox did not place `backend/` on Python's import path.
- Baseline rerun with `PYTHONPATH=.`: **17 passed**.
- First `npm run build`: **failed because frontend dependencies were not
  installed**.
- `npm install` could not complete because this sandbox cannot resolve the npm
  registry host (no external DNS/network). A later build attempt therefore
  also failed on missing React/Mapbox type packages.

### After implementation

- Exact backend command `pytest -q`: **18 passed**.
- Added one persistence regression test covering BridgeMessage, Evidence and
  AccessConstraint rows through a brand-new SQLAlchemy session.
- Fresh SQLite database: `alembic upgrade head` **succeeded**.
- Simulated legacy AidLine SQLite schema: `alembic upgrade head` **succeeded**
  and added the new persistence tables.
- `alembic check`: **No new upgrade operations detected** after migration.
- Two-process restart smoke test: process 1 wrote bridge/evidence/access rows;
  process 2 reopened the same database and retrieved all three successfully.

### Frontend build status

No frontend source file was changed in this pass. A successful production
frontend build could **not** be verified in this sandbox because dependencies
were absent and `npm install` was blocked by DNS/network access. Do not report
this pass as frontend-build-verified until `npm install` and `npm run build`
are run in a networked environment.

## Explicitly not completed in this pass

Sections **B–H** remain open, including structured citizen location/exact pin,
citizen request history/device ownership, responder NEED_ASSISTANCE and live
location, Mapillary/field-model expansion, real voice/LLM providers, Control
Map/Teams/filter/analyzer UI, configurable CORS, citizen cancellation and PWA.

The next prioritized work session should start with **B. Citizen Location +
Exact Pin**, after first rerunning `pytest -q` and `npm run build` as required
by the continuation brief.

## 2026-09-26 Control/realtime hotfix
- Fixed conditional React hook crash in Control blanking the page after initial state load.
- Isolated auth per browser tab with sessionStorage so responder logins cannot overwrite Control JWTs.
- Decoupled critical `/api/state` loading from optional field/bridge/health requests.
- Added polling fallback for Victim, Responder and selected Control detail feeds.
- Made responder mission buttons monotonic and Control assignment buttons responder-status aware.
- Allowed Control Operator to run demo Chaos Lab/reset actions.
- Added Alembic repair migration for pre-existing persistence tables.
- Standardized GIS config on Mapbox and rejects wrong Mapillary/MapTiler token formats in the browser map.
- Added explicit dotenv loading and corrected launchers/env documentation.
