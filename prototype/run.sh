#!/bin/zsh
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  /usr/local/bin/python3.12 -m venv .venv
fi
source .venv/bin/activate
pip install -q -r requirements.txt
if [ -f .env ]; then
  set -a
  source .env
  set +a
fi
uvicorn backend.main:app --host 127.0.0.1 --port 8000 &
BACK=$!
trap "kill $BACK" EXIT
cd frontend
if [ ! -d node_modules ]; then
  npm install
fi
npm run dev -- --host 127.0.0.1 --port 5173
