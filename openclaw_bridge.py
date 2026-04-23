import asyncio
import json
import os
import uuid
from dataclasses import dataclass
from typing import Any

import httpx
import websockets
from websockets.client import WebSocketClientProtocol


class OpenClawBridgeError(Exception):
    pass


@dataclass
class OpenClawConfig:
    gateway_url: str
    gateway_token: str
    request_timeout_ms: int = 120000
    connect_timeout_s: float = 10.0


class OpenClawGatewayClient:
    def __init__(self, config: OpenClawConfig):
        self.config = config
        self.ws: WebSocketClientProtocol | None = None
        self._ready = asyncio.Event()
        self._ready_error: Exception | None = None
        self._pending: dict[str, asyncio.Future[Any]] = {}
        self._chat_events: dict[str, asyncio.Queue[dict[str, Any]]] = {}
        self._receiver_task: asyncio.Task[Any] | None = None
        self._connect_request_id: str | None = None

    async def __aenter__(self) -> "OpenClawGatewayClient":
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def connect(self) -> None:
        self.ws = await websockets.connect(
            self.config.gateway_url,
            open_timeout=self.config.connect_timeout_s,
            max_size=10_000_000,
        )
        self._receiver_task = asyncio.create_task(self._receiver())
        await asyncio.wait_for(self._ready.wait(), timeout=self.config.connect_timeout_s)
        if self._ready_error:
            raise self._ready_error

    async def close(self) -> None:
        if self._receiver_task:
            self._receiver_task.cancel()
            try:
                await self._receiver_task
            except asyncio.CancelledError:
                pass
            self._receiver_task = None
        if self.ws:
            await self.ws.close()
            self.ws = None
        self._ready.clear()
        self._ready_error = None

    async def _receiver(self) -> None:
        assert self.ws is not None
        try:
            async for raw in self.ws:
                data = json.loads(raw)
                frame_type = data.get("type")

                if frame_type == "event":
                    await self._handle_event(data)
                    continue

                if frame_type == "res":
                    self._handle_response(data)
                    continue
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if self._connect_request_id and not self._ready.is_set():
                self._ready_error = exc
                self._ready.set()
            for future in self._pending.values():
                if not future.done():
                    future.set_exception(exc)
            raise

    async def _handle_event(self, data: dict[str, Any]) -> None:
        event_name = data.get("event")

        if event_name == "connect.challenge":
            nonce = ((data.get("payload") or {}).get("nonce") or "").strip()
            if not nonce:
                self._ready_error = OpenClawBridgeError("Gateway no envió nonce de conexión")
                self._ready.set()
                return
            await self._send_connect(nonce)
            return

        if event_name == "chat":
            payload = data.get("payload") or {}
            run_id = payload.get("runId")
            if run_id and run_id in self._chat_events:
                await self._chat_events[run_id].put(payload)

    def _handle_response(self, data: dict[str, Any]) -> None:
        request_id = data.get("id")
        future = self._pending.get(request_id)
        if not future:
            return

        payload = data.get("payload") or {}
        if payload.get("status") == "accepted":
            return

        self._pending.pop(request_id, None)
        if data.get("ok"):
            future.set_result(payload)
            return

        error = data.get("error") or {}
        exc = OpenClawBridgeError(error.get("message") or "Error desconocido del gateway")
        if request_id == self._connect_request_id and not self._ready.is_set():
            self._ready_error = exc
            self._ready.set()
        future.set_exception(exc)

    async def _send_connect(self, nonce: str) -> None:
        self._connect_request_id = str(uuid.uuid4())
        future: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._pending[self._connect_request_id] = future
        frame = {
            "type": "req",
            "id": self._connect_request_id,
            "method": "connect",
            "params": {
                "minProtocol": 3,
                "maxProtocol": 3,
                "client": {
                    "id": "gateway-client",
                    "displayName": "Discord Voice Backend",
                    "version": "0.1.0",
                    "platform": "linux",
                    "mode": "backend",
                },
                "auth": {
                    "token": self.config.gateway_token,
                },
                "role": "operator",
                "scopes": ["operator.read", "operator.write", "operator.admin"],
            },
        }
        assert self.ws is not None
        await self.ws.send(json.dumps(frame))

        try:
            await future
            self._ready.set()
        except Exception as exc:
            self._ready_error = exc
            self._ready.set()

    async def request(
        self,
        method: str,
        params: dict[str, Any],
        *,
        timeout_ms: int | None = None,
    ) -> dict[str, Any]:
        if not self.ws:
            raise OpenClawBridgeError("Gateway no conectado")

        request_id = str(uuid.uuid4())
        future: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._pending[request_id] = future

        frame = {
            "type": "req",
            "id": request_id,
            "method": method,
            "params": params,
        }
        await self.ws.send(json.dumps(frame))

        timeout_s = (timeout_ms or self.config.request_timeout_ms) / 1000
        return await asyncio.wait_for(future, timeout=timeout_s)

    async def chat_send_and_wait(
        self,
        *,
        session_key: str,
        message: str,
        thinking: str | None = None,
        timeout_ms: int | None = None,
    ) -> str:
        run_id = str(uuid.uuid4())
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._chat_events[run_id] = queue

        try:
            await self.request(
                "chat.send",
                {
                    "sessionKey": session_key,
                    "message": message,
                    "idempotencyKey": run_id,
                    "deliver": False,
                    **({"thinking": thinking} if thinking else {}),
                },
                timeout_ms=timeout_ms,
            )

            timeout_s = (timeout_ms or self.config.request_timeout_ms) / 1000
            while True:
                event = await asyncio.wait_for(queue.get(), timeout=timeout_s)
                if event.get("state") == "final":
                    message_obj = event.get("message") or {}
                    content = message_obj.get("content") or []
                    texts = []
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "text":
                            text = block.get("text")
                            if text:
                                texts.append(text)
                    final_text = "\n\n".join(t.strip() for t in texts if t and t.strip()).strip()
                    if final_text:
                        return final_text
                    legacy_text = message_obj.get("text")
                    if isinstance(legacy_text, str) and legacy_text.strip():
                        return legacy_text.strip()
                    raise OpenClawBridgeError("OpenClaw respondió sin texto final")

                if event.get("state") == "error":
                    raise OpenClawBridgeError(event.get("errorMessage") or "Error en ejecución de OpenClaw")
        finally:
            self._chat_events.pop(run_id, None)


class OpenClawBridge:
    def __init__(self) -> None:
        gateway_port = os.getenv("OPENCLAW_GATEWAY_PORT", "18789")
        gateway_host = os.getenv("OPENCLAW_GATEWAY_HOST", "127.0.0.1")
        gateway_token = os.getenv("OPENCLAW_GATEWAY_TOKEN")

        if not gateway_token:
            raise RuntimeError("Falta OPENCLAW_GATEWAY_TOKEN en el entorno.")

        self.config = OpenClawConfig(
            gateway_url=os.getenv("OPENCLAW_GATEWAY_URL", f"ws://{gateway_host}:{gateway_port}"),
            gateway_token=gateway_token,
            request_timeout_ms=int(os.getenv("OPENCLAW_REQUEST_TIMEOUT_MS", "120000")),
        )

    @staticmethod
    def build_session_key(guild_id: str, channel_id: str) -> str:
        return f"discord-guild-{guild_id}-channel-{channel_id}"

    @staticmethod
    def build_message(payload: Any) -> str:
        return (
            "[Discord]\n"
            f"Guild ID: {payload.guild_id}\n"
            f"Channel ID: {payload.channel_id}\n"
            f"User ID: {payload.user_id}\n"
            f"Username: {payload.user_name}\n\n"
            "Pregunta:\n"
            f"{payload.question}"
        )

    async def ask_async(self, payload: Any) -> dict[str, str]:
        session_key = self.build_session_key(payload.guild_id, payload.channel_id)
        message = self.build_message(payload)

        async with OpenClawGatewayClient(self.config) as client:
            answer = await client.chat_send_and_wait(
                session_key=session_key,
                message=message,
                timeout_ms=self.config.request_timeout_ms,
            )

        return {
            "session_key": session_key,
            "answer": answer,
        }

    def ask(self, payload: Any) -> dict[str, str]:
        return asyncio.run(self.ask_async(payload))


def check_gateway_health() -> dict[str, Any]:
    token = os.getenv("OPENCLAW_GATEWAY_TOKEN")
    port = os.getenv("OPENCLAW_GATEWAY_PORT", "18789")
    host = os.getenv("OPENCLAW_GATEWAY_HOST", "127.0.0.1")
    url = os.getenv("OPENCLAW_STATUS_URL", f"http://{host}:{port}/status")
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    try:
        response = httpx.get(url, headers=headers, timeout=5.0)
        return {
            "ok": response.is_success,
            "status_code": response.status_code,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }
