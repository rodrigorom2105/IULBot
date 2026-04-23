#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$BASE_DIR"

stop_from_pid_file() {
  local name="$1"
  local pid_file="$2"

  if [[ ! -f "$pid_file" ]]; then
    echo "$name: pid file no existe ($pid_file)"
    return 0
  fi

  local pid
  pid="$(cat "$pid_file")"

  if [[ -z "$pid" ]]; then
    echo "$name: pid vacío en $pid_file"
    rm -f "$pid_file"
    return 0
  fi

  if kill -0 "$pid" 2>/dev/null; then
    echo "Deteniendo $name (PID $pid)..."
    kill "$pid"

    for _ in {1..20}; do
      if ! kill -0 "$pid" 2>/dev/null; then
        break
      fi
      sleep 0.5
    done

    if kill -0 "$pid" 2>/dev/null; then
      echo "$name no cerró a tiempo, forzando..."
      kill -9 "$pid"
    fi

    echo "$name detenido."
  else
    echo "$name: el proceso $pid ya no está corriendo."
  fi

  rm -f "$pid_file"
}

stop_from_pid_file "backend" "$BASE_DIR/backend.pid"
stop_from_pid_file "bot" "$BASE_DIR/bot.pid"

echo "Listo."
