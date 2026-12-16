# AidLine architecture

AidLine separates **facts** (immutable event ledger), **predictions** (optional ML), **safety** (deterministic invariants), and **explanation** (optional LLM). The backend is the authority for state transitions; WebSockets only notify clients to refresh authoritative state. `UNKNOWN != FAILED` is represented explicitly and unsafe reassignment is rejected server-side.

Real: React/Vite UI, FastAPI, SQLite, WebSockets, ledger, deduplication, invariant checks, offline IndexedDB/local queue semantics, decision scoring, ML training assets and control-centre routing. Simulated: responders/control centres, network partitions, ACK loss, resource failure, SOS surge, SMS fallback, and external emergency infrastructure.
