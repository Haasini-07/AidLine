from __future__ import annotations

import json
import os
from typing import Any

import httpx

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"


def _api_key() -> str:
    return (os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY") or "").strip()


def configured() -> bool:
    provider = (os.getenv("LLM_PROVIDER") or "groq").strip().lower()
    return provider == "groq" and bool(_api_key())


def _fallback(text: str, reason: str | None = None) -> dict[str, Any]:
    low = text.lower()
    emergency_type = "Other"
    mapping = [
        ("Flood", ("flood", "water", "rising water")),
        ("Fire", ("fire", "smoke", "burning")),
        ("Building Collapse", ("collapse", "collapsed", "building fell")),
        ("Accident", ("accident", "crash", "collision")),
        ("Medical Emergency", ("medical", "unconscious", "bleeding", "breathing", "heart")),
    ]
    for label, words in mapping:
        if any(w in low for w in words):
            emergency_type = label
            break
    people = next((int(tok) for tok in low.replace(',', ' ').split() if tok.isdigit() and 0 < int(tok) <= 500), None)
    hazard = None
    for phrase in ("water rising", "rising water", "road blocked", "trapped", "fire spreading", "heavy smoke"):
        if phrase in low:
            hazard = phrase.capitalize()
            break
    result: dict[str, Any] = {
        "mode": "DETERMINISTIC_FALLBACK",
        "original": text,
        "suggested": {"emergency_type": emergency_type, "people_count": people, "hazard": hazard},
        "verified": False,
    }
    if reason:
        result["provider_note"] = reason[:180]
    return result


def extract_incident_text(text: str) -> dict[str, Any]:
    """Best-effort advisory extraction. Any provider/network/JSON failure falls
    back locally so SOS creation and mission state are never blocked by AI."""
    text = (text or "").strip()
    if not text:
        return _fallback(text, "No text supplied")
    if not configured():
        return _fallback(text, "Groq is not configured")

    model = (os.getenv("LLM_MODEL") or "openai/gpt-oss-20b").strip()
    payload = {
        "model": model,
        "temperature": 0.1,
        "max_completion_tokens": 220,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You extract structured facts from an emergency caller's text. "
                    "Do not invent facts and do not make dispatch decisions. Return ONLY a JSON object with keys: "
                    "emergency_type, people_count, hazard. emergency_type must be one of Flood, Fire, "
                    "Building Collapse, Accident, Medical Emergency, Other. people_count must be an integer or null. "
                    "hazard must be a short phrase explicitly supported by the text or null."
                ),
            },
            {"role": "user", "content": text[:3000]},
        ],
    }
    try:
        with httpx.Client(timeout=7.0) as client:
            response = client.post(
                GROQ_CHAT_URL,
                headers={"Authorization": f"Bearer {_api_key()}", "Content-Type": "application/json"},
                json=payload,
            )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"].strip()
        if content.startswith("```"):
            content = content.strip('`')
            if content.lower().startswith('json'):
                content = content[4:].strip()
        parsed = json.loads(content)
        allowed = {"Flood", "Fire", "Building Collapse", "Accident", "Medical Emergency", "Other"}
        et = parsed.get("emergency_type")
        if et not in allowed:
            et = "Other"
        pc = parsed.get("people_count")
        if not isinstance(pc, int) or not (1 <= pc <= 500):
            pc = None
        hz = parsed.get("hazard")
        if hz is not None:
            hz = str(hz).strip()[:180] or None
        return {
            "mode": "GROQ_ADVISORY",
            "provider": "groq",
            "model": model,
            "original": text,
            "suggested": {"emergency_type": et, "people_count": pc, "hazard": hz},
            "verified": False,
        }
    except Exception as exc:
        return _fallback(text, f"Groq unavailable; local fallback used ({type(exc).__name__})")


def analyze_emergency_image(image_bytes: bytes, mime_type: str = 'image/jpeg', context: str = '') -> dict[str, Any]:
    """Analyze citizen evidence with Groq Vision without turning AI output into
    operational truth. Returns a compact structured advisory object. Provider
    failures return a safe HUMAN_REVIEW_REQUIRED payload and never block SOS.
    """
    if not image_bytes:
        return {
            'analysis_state': 'FAILED', 'summary': 'No image data was available for AI review.',
            'issue_type': 'UNKNOWN', 'severity': 'UNKNOWN', 'access_assessment': 'UNCERTAIN',
            'observations': [], 'confidence': 0.0, 'model': None,
        }
    if not configured():
        return {
            'analysis_state': 'HUMAN_REVIEW_REQUIRED',
            'summary': 'Groq Vision is not configured. Review the uploaded image manually.',
            'issue_type': 'UNKNOWN', 'severity': 'UNKNOWN', 'access_assessment': 'UNCERTAIN',
            'observations': [], 'confidence': 0.0, 'model': None,
        }

    import base64
    model = (os.getenv('GROQ_VISION_MODEL') or 'qwen/qwen3.8-27b').strip()
    encoded = base64.b64encode(image_bytes).decode('ascii')
    prompt = (
        "Analyze this emergency-response evidence image. Describe ONLY what is visually supported. "
        "Do not identify people, infer identities, invent measurements, or make a dispatch decision. "
        "Return ONLY JSON with keys: summary, issue_type, severity, access_assessment, observations, confidence. "
        "summary: <= 2 short sentences suitable for a control-room card. "
        "issue_type: one of FLOODING, FIRE_SMOKE, COLLAPSE_DAMAGE, ROAD_OBSTRUCTION, ACCIDENT, MEDICAL, OTHER, UNCLEAR. "
        "severity: one of LOW, MODERATE, HIGH, CRITICAL, UNKNOWN. "
        "access_assessment: one of BLOCKED, LIMITED, PASSABLE, UNCERTAIN. "
        "observations: array of at most 4 short visible facts. confidence: number 0 to 1. "
        "The output is advisory evidence, not verified truth."
    )
    if context.strip():
        prompt += f" Citizen-provided context (unverified): {context.strip()[:500]}"
    payload = {
        'model': model,
        'temperature': 0.1,
        'max_completion_tokens': 400,
        'response_format': {'type': 'json_object'},
        'messages': [{
            'role': 'user',
            'content': [
                {'type': 'text', 'text': prompt},
                {'type': 'image_url', 'image_url': {'url': f'data:{mime_type};base64,{encoded}'}},
            ],
        }],
    }
    try:
        with httpx.Client(timeout=12.0) as client:
            response = client.post(
                GROQ_CHAT_URL,
                headers={'Authorization': f'Bearer {_api_key()}', 'Content-Type': 'application/json'},
                json=payload,
            )
        response.raise_for_status()
        content = response.json()['choices'][0]['message']['content'].strip()
        if content.startswith('```'):
            content = content.strip('`')
            if content.lower().startswith('json'):
                content = content[4:].strip()
        parsed = json.loads(content)
        issue_allowed = {'FLOODING','FIRE_SMOKE','COLLAPSE_DAMAGE','ROAD_OBSTRUCTION','ACCIDENT','MEDICAL','OTHER','UNCLEAR'}
        severity_allowed = {'LOW','MODERATE','HIGH','CRITICAL','UNKNOWN'}
        access_allowed = {'BLOCKED','LIMITED','PASSABLE','UNCERTAIN'}
        observations = parsed.get('observations') if isinstance(parsed.get('observations'), list) else []
        observations = [str(x).strip()[:180] for x in observations[:4] if str(x).strip()]
        try:
            confidence = max(0.0, min(1.0, float(parsed.get('confidence', 0.0))))
        except (TypeError, ValueError):
            confidence = 0.0
        return {
            'analysis_state': 'GROQ_ANALYZED',
            'summary': str(parsed.get('summary') or 'Image analyzed; human verification is still required.').strip()[:500],
            'issue_type': parsed.get('issue_type') if parsed.get('issue_type') in issue_allowed else 'UNCLEAR',
            'severity': parsed.get('severity') if parsed.get('severity') in severity_allowed else 'UNKNOWN',
            'access_assessment': parsed.get('access_assessment') if parsed.get('access_assessment') in access_allowed else 'UNCERTAIN',
            'observations': observations,
            'confidence': confidence,
            'model': model,
        }
    except Exception as exc:
        return {
            'analysis_state': 'HUMAN_REVIEW_REQUIRED',
            'summary': 'Groq Vision could not analyze this image right now. Review the photo manually.',
            'issue_type': 'UNKNOWN', 'severity': 'UNKNOWN', 'access_assessment': 'UNCERTAIN',
            'observations': [], 'confidence': 0.0, 'model': model,
            'provider_note': f'{type(exc).__name__}: provider/network unavailable'[:180],
        }
