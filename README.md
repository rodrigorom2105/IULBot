# Discord Voice MVP

Bot de Discord con conexión automática a voz y backend local en FastAPI.

## Qué hace

- `/join`
- `/leave`
- `/ask`
- conexión manual con `/join`
- desconexión manual con `/leave`
- POST local del bot hacia el backend FastAPI

## Requisitos

- Python 3.11+
- Bot creado en Discord Developer Portal
- Permisos: `View Channels`, `Connect`, `Speak`, `Use Slash Commands`

## Configuración

Copia `.env.example` a `.env` y define:

```env
DISCORD_BOT_TOKEN=
BACKEND_HOST=127.0.0.1
BACKEND_PORT=8000
OPENCLAW_GATEWAY_HOST=127.0.0.1
OPENCLAW_GATEWAY_PORT=18789
OPENCLAW_HTTP_URL=http://127.0.0.1:18789
OPENCLAW_GATEWAY_TOKEN=
OPENCLAW_MODEL=openclaw/discord-bot
OPENCLAW_REQUEST_TIMEOUT_S=120
```

`OPENCLAW_GATEWAY_TOKEN` debe coincidir con el token configurado en tu gateway local.

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Ejecutar

Backend:

```bash
python backend.py
```

Bot:

```bash
python bot.py
```

O con script:

```bash
./run.sh
```

## Detener

```bash
./stop.sh
```

## Endpoint actual del backend

- `GET /health`
- `POST /ask`

Ahora `POST /ask` hace el bridge real hacia OpenClaw usando el endpoint HTTP compatible con OpenAI del Gateway:

- `POST /v1/chat/completions`

Formato lógico de sesión usado por el backend:

```text
discord-user-<user_id>
```

Nota: el backend ya no fuerza `x-openclaw-session-key`. En su lugar envía `user=<user_id>` y deja que OpenClaw derive internamente la sesión dentro del agente correcto.

## Flujo

1. Discord envía POST al backend.
2. El backend construye `session_key`.
3. El backend llama a `http://127.0.0.1:18789/v1/chat/completions`.
4. Usa por defecto el agente dedicado `openclaw/discord-bot`.
5. Envía `user=<user_id>` para mantener contexto por usuario sin romper el enrutamiento por agente.
6. OpenClaw responde.
7. El backend devuelve `answer` al bot.

## Agente dedicado

Se creó un agente separado para Discord:

- agent id: `discord-bot`
- workspace: `/root/.openclaw/workspace-discord-bot`

Ahí puedes personalizar su comportamiento con archivos como:
- `IDENTITY.md`
- `SOUL.md`
- `USER.md`
- `AGENTS.md`
