@echo off
start "AidLine Backend" cmd /k "cd /d %~dp0backend && if not exist .venv python -m venv .venv && call .venv\Scripts\activate.bat && python -m pip install -r requirements.txt && if not exist .env copy .env.example .env >nul && alembic upgrade head && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --env-file .env"
start "AidLine Frontend" cmd /k "cd /d %~dp0frontend && if not exist .env copy .env.example .env >nul && if not exist node_modules npm install && npm run dev -- --host 0.0.0.0"
