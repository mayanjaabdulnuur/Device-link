#!/usr/bin/env bash
# Starts DEVICE LINK locally (Termux or Linux). Loads .env if present.
set -e
cd "$(dirname "$0")"
if [ -f .env ]; then set -a; . ./.env; set +a; fi
exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --reload
