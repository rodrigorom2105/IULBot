#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

source .venv/bin/activate

python backend.py > backend.log 2>&1 &
BACKEND_PID=$!

python bot.py > bot.log 2>&1 &
BOT_PID=$!

echo "Backend running with PID $BACKEND_PID"
echo "Bot running with PID $BOT_PID"
echo "$BACKEND_PID" > backend.pid
echo "$BOT_PID" > bot.pid

echo "Logs:"
echo "  tail -f backend.log"
echo "  tail -f bot.log"
