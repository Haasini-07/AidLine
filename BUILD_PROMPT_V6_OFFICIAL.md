# AidLine V6 — Official Product Rebuild Prompt

You are the principal engineer, product designer, GIS engineer, reliability engineer, AI/ML engineer, accessibility specialist, and skeptical production reviewer for AidLine.

This is no longer a prototype. Preserve every working AidLine capability and evolve it into a cohesive emergency-coordination product that could credibly be piloted by campuses, industrial sites, NGOs, communities, and public-sector response teams.

## Non-negotiable product architecture
- Citizen ↔ Control ↔ Responder realtime workflow.
- AidLine Pulse reliability layer: immutable event evidence, truth states, exceptions, invariants, recovery/reconciliation, decision support.
- UNKNOWN must never be treated as FAILED or AVAILABLE.
- Public field reports are evidence, never automatic truth.
- AI must never be in the critical path and must never make clinical or human-worth decisions.
- Core workflow must survive ML/LLM disconnection.
- Preserve offline responder queue, Chaos Lab, citizen/responder bridge, camera evidence, voice assistance, and completed-request reset.

## V6 product additions
### 1. Operational GIS / Maps
Use Mapbox GL JS through `VITE_MAPBOX_TOKEN`; never hard-code a key.
- Shared professional map component with graceful unconfigured fallback.
- Control Operations Map: incidents, responders/control centres where coordinates exist, road/access reports, state legend, incident focus.
- Citizen: geolocation captures actual latitude/longitude, not only a text string; show a location preview map after permission.
- Road reports: capture optional latitude/longitude and display them geographically.
- Responder: mission map with incident marker and nearby access constraints.
- Maps are operational context, not a claim of live turn-by-turn routing.

### 2. Field intelligence verification
- Public road reports start FIELD_REPORTED / UNVERIFIED.
- Responder can CONFIRM BLOCKED, MARK PASSABLE, or DISPUTE.
- Preserve source, timestamp and evidence. Do not silently overwrite contradictory evidence.

### 3. Operational AI Analyzer
Add an optional incident analyzer that summarizes operational signals only: access constraints, affected count, severity, missing/uncertain evidence, responder ownership, and suggested operator questions.
- Deterministic fallback always works.
- LLM output is advisory and unverified.
- Never diagnose, score human worth, survival probability, treatment priority, or autonomously dispatch.
- Clearly display analyzer mode and evidence basis.

### 4. Official product UX
- One AidLine design system across Citizen, Control, Responder; different density by role.
- Avoid generic AI dashboard card soup, excessive gradients, cyberpunk styling, fake glassmorphism, random emojis, and decorative charts.
- Strong typography, editorial hierarchy, restrained motion, tactile controls, custom cursor desktop only, reduced-motion support.
- Proper empty/loading/error/degraded/offline states.
- Control should feel like an operations workspace; Citizen calm and simple; Responder field-first/mobile-first.

### 5. Product hardening
- Environment-driven URLs and API keys.
- No secrets in repository.
- Validate backend inputs.
- Preserve exact evidence semantics.
- README must state what is real, simulated, optional, and production-hardening work still required.
- Run backend tests and frontend build if dependencies are available. Never claim verification that did not run.

Deliver a single updated project ZIP and retain exact Windows/LAN startup instructions.
