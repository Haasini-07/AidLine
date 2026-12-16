# Regional Language Update

AidLine now includes a global language selector in the header.

Supported UI languages:
- English
- Tamil (தமிழ்)
- Malayalam (മലയാളം)
- Hindi (हिन्दी)
- Telugu (తెలుగు)
- Kannada (ಕನ್ನಡ)

What changes with the selected language:
- Main Citizen emergency workflow
- Emergency type labels and core form labels
- Live rescue timeline labels
- Road-hazard reporting controls
- Responder mission/action labels
- Core Control navigation and operational labels
- Demo sign-in/sign-out labels
- Browser speech recognition language for Citizen voice input
- Browser text-to-speech language for "Read my status aloud"

The choice is saved in localStorage as `aidlineLanguage` and remains selected after refresh.

Operational IDs, API values, incident IDs, database status codes, citizen-entered text, and Groq-generated evidence text are intentionally kept in their source/original form so translation never mutates emergency data.
