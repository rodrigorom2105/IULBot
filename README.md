# Discord Voice MVP

Bot de Discord con conexión automática a voz y backend local en FastAPI.

## Qué hace

- `/join`
- `/leave`
- `/ask`
- auto-join cuando un usuario entra a un canal de voz
- auto-leave cuando el bot se queda solo en el canal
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
OPENCLAW_GATEWAY_URL=ws://127.0.0.1:18789
OPENCLAW_GATEWAY_TOKEN=
OPENCLAW_REQUEST_TIMEOUT_MS=120000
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

Ahora `POST /ask` ya hace el bridge real hacia OpenClaw por WebSocket usando `chat.send` y una `session_key` estable por canal de Discord.

Formato de sesión usado:

```text
discord-guild-<guild_id>-channel-<channel_id>
```

## Flujo

1. Discord envía POST al backend.
2. El backend construye `session_key`.
3. El backend conecta al Gateway de OpenClaw.
4. Envía `chat.send` con esa sesión.
5. Espera el evento final `chat`.
6. Devuelve `answer` al bot.
