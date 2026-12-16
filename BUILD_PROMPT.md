# AidLine Final Rebuild Prompt

You are the lead product engineer and emergency-systems UX designer for AidLine. Do not make a generic hackathon dashboard. Rebuild the existing product while preserving its working FastAPI/SQLite/WebSocket workflow and safety semantics.

## Product thesis
AidLine is the bridge between a citizen asking for help, the control room coordinating the incident, and the responder executing the rescue. The product must remain useful when acknowledgements are lost, devices go offline, evidence is delayed, public field reports conflict, or ML/LLM services are unavailable.

## Required portals
- Citizen `/victim`: calm, immediate, mobile-first emergency experience. SOS is primary. Add camera evidence to SOS, camera evidence for blocked-road/hazard reports, voice assistant for hands-busy/distressed users, a direct incident bridge to the assigned rescue team, trustworthy progress, emergency-call fallback, and new-request flow after rescue.
- Responder `/responder`: mission-first mobile UI, offline queue, big lifecycle controls, route intelligence from public reports, evidence visibility, and a two-way incident bridge with the citizen.
- Control `/control`: dense but polished operations workspace preserving incidents, teams, decisions, system health, field access, evidence/truth semantics, Chaos Lab and event/reliability tooling.

## Evidence
Use the browser camera/file capture flow. Compress/preview before upload. Evidence must be attached to an incident or field report with source and timestamp. Public evidence is evidence, not automatically confirmed truth. Never infer facts from an image without a verification step.

## Voice assistant
Use browser Web Speech APIs where available so the core demo needs no paid voice API. It can listen to a victim, fill emergency details, read status aloud, guide them to call 112, and explain what to do next. It must never silently send an SOS; sending requires explicit visible confirmation/tap. Provide graceful fallback when speech recognition is unsupported.

## Citizen-rescue bridge
Once a responder is assigned, expose a simple incident-scoped two-way message bridge. Preserve sender, timestamp and message. Make clear this is coordination messaging, not a substitute for emergency calling. Broadcast new messages in realtime.

## Reliability semantics to preserve
CONFIRMED, UNKNOWN, STALE, DISPUTED, SUPERSEDED. UNKNOWN != FAILED. Keep immutable event evidence and event_time vs received_time. Preserve invariant blocking, duplicate handling, offline reconciliation, lost ACK behavior, deterministic fallbacks, and Chaos Lab.

## Design system
Remake the visual layer from scratch. Avoid repetitive AI-style cards, huge empty boxes, glassmorphism spam, neon/cyberpunk styling and decorative gradients everywhere. Use a warm off-white canvas, ink/charcoal typography, restrained teal, emergency coral/red only where action/danger demands it, subtle grid/noise texture, editorial typography hierarchy, asymmetric but usable layouts, strong whitespace, thin borders, purposeful shadows and tactile controls. Citizen should feel calm and human; Responder rugged/actionable; Control operational/dense. They must unmistakably belong to one product.

Add purposeful micro-interactions: page entrance, live pulse, progress transitions, button press feedback, drawer/modal transitions, status-change animation, reduced-motion support, and a desktop custom cursor that automatically disables for touch/coarse pointers. Accessibility and emergency readability outrank animation.

## Technical constraints
Preserve React + Vite + TypeScript, FastAPI, SQLite/SQLAlchemy and WebSockets. Keep LAN support (`0.0.0.0`). Keep URLs environment-configurable. Do not hardcode secrets. If maps are added later, use `VITE_MAPBOX_TOKEN`; no key is required for this rebuild. Do not expose secret API keys to the client.

## Validation
Run backend tests. Run frontend TypeScript/Vite production build if dependencies can be installed. Do not claim untested features are verified. Package the completed project as a ZIP and include exact Windows PowerShell startup commands.
