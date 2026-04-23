import os
from dataclasses import dataclass
from typing import Any

import httpx


class OpenClawBridgeError(Exception):
    pass


@dataclass
class OpenClawConfig:
    gateway_http_url: str
    gateway_token: str
    request_timeout_s: float = 120.0
    model: str = "openclaw/default"


class OpenClawBridge:
    def __init__(self) -> None:
        gateway_port = os.getenv("OPENCLAW_GATEWAY_PORT", "18789")
        gateway_host = os.getenv("OPENCLAW_GATEWAY_HOST", "127.0.0.1")
        gateway_token = os.getenv("OPENCLAW_GATEWAY_TOKEN")

        if not gateway_token:
            raise RuntimeError("Falta OPENCLAW_GATEWAY_TOKEN en el entorno.")

        base_http_url = os.getenv("OPENCLAW_HTTP_URL", f"http://{gateway_host}:{gateway_port}").rstrip("/")

        self.config = OpenClawConfig(
            gateway_http_url=base_http_url,
            gateway_token=gateway_token,
            request_timeout_s=float(os.getenv("OPENCLAW_REQUEST_TIMEOUT_S", "120")),
            model=os.getenv("OPENCLAW_MODEL", "openclaw/discord-bot"),
        )

    @staticmethod
    def build_session_key(guild_id: str, channel_id: str) -> str:
        return f"discord-guild-{guild_id}-channel-{channel_id}"

    @staticmethod
    def build_user_message(payload: Any) -> str:
        return (
            "[Discord]\n"
            f"Guild ID: {payload.guild_id}\n"
            f"Channel ID: {payload.channel_id}\n"
            f"User ID: {payload.user_id}\n"
            f"Username: {payload.user_name}\n\n"
            "Pregunta:\n"
            f"{payload.question}"
        )

    def ask(self, payload: Any) -> dict[str, str]:
        session_key = self.build_session_key(payload.guild_id, payload.channel_id)
        user_message = self.build_user_message(payload)

        headers = {
            "Authorization": f"Bearer {self.config.gateway_token}",
            "Content-Type": "application/json",
            "x-openclaw-session-key": session_key,
            "x-openclaw-message-channel": "discord",
        }

        body = {
            "model": self.config.model,
            "messages": [
                {
                    "role": "user",
                    "content": user_message,
                }
            ],
            "stream": False,
            "user": payload.user_id,
        }

        try:
            with httpx.Client(timeout=self.config.request_timeout_s) as client:
                response = client.post(
                    f"{self.config.gateway_http_url}/v1/chat/completions",
                    headers=headers,
                    json=body,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text.strip()
            raise OpenClawBridgeError(
                f"OpenClaw HTTP {exc.response.status_code}: {detail or exc.response.reason_phrase}"
            ) from exc
        except Exception as exc:
            raise OpenClawBridgeError(f"No se pudo contactar a OpenClaw: {exc}") from exc

        try:
            answer = data["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            raise OpenClawBridgeError(f"Respuesta inesperada de OpenClaw: {data}") from exc

        if not answer:
            raise OpenClawBridgeError("OpenClaw respondió sin texto")

        return {
            "session_key": session_key,
            "answer": answer,
        }


def check_gateway_health() -> dict[str, Any]:
    token = os.getenv("OPENCLAW_GATEWAY_TOKEN")
    port = os.getenv("OPENCLAW_GATEWAY_PORT", "18789")
    host = os.getenv("OPENCLAW_GATEWAY_HOST", "127.0.0.1")
    base_http_url = os.getenv("OPENCLAW_HTTP_URL", f"http://{host}:{port}").rstrip("/")
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    try:
        response = httpx.get(f"{base_http_url}/status", headers=headers, timeout=5.0)
        return {
            "ok": response.is_success,
            "status_code": response.status_code,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }
