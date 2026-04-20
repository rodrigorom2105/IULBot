# Discord Voice Join Test Bot

Bot mínimo de Discord para probar únicamente conexión a canales de voz.

## Qué hace

- `/join` conecta el bot al voice channel donde estás
- `/leave` desconecta el bot del canal de voz

## Qué no hace

- no usa LLM
- no guarda contexto
- no transcribe audio
- no procesa mensajes normales

## Requisitos

- Python 3.11+
- Bot creado en Discord Developer Portal
- Permisos del bot para `View Channels`, `Connect`, `Speak`, `Use Slash Commands`

## Variables de entorno

Copia `.env.example` a `.env` y completa:

- `DISCORD_BOT_TOKEN`

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python bot.py
```

## Prueba rápida en otra máquina

```bash
chmod +x run_test.sh
./run_test.sh
```
Prueba SSH
