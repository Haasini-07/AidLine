# AidLine configured build

This package has been prepared with the supplied hackathon credentials.

- Mapbox browser map/geocoding: configured in `frontend/.env`
- Mapbox server-side Directions: configured in `backend/.env`
- Groq advisory extraction: configured server-side only in `backend/.env`
- Mapillary client token: configured in `frontend/.env`; current critical workflow does not depend on Mapillary
- A fresh random `APP_SECRET` is included in `backend/.env`
- `.gitignore` excludes both populated `.env` files

Groq is advisory only. If Groq is offline, slow, rate-limited, or the key is rejected, `/api/llm/extract` falls back locally and SOS/Control/Responder state transitions remain operational. Mapbox failures likewise fall back without blocking the emergency workflow.

Do not commit or publish the populated `.env` files. Rotate private provider keys after the hackathon or if this ZIP is shared.
