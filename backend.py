import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

load_dotenv()

from openclaw_bridge import OpenClawBridge, OpenClawBridgeError, check_gateway_health


class AskRequest(BaseModel):
    guild_id: str
    channel_id: str
    user_id: str
    user_name: str
    question: str


app = FastAPI(title="Discord Bot Backend")
bridge = OpenClawBridge()


@app.get("/health")
def health() -> dict:
    gateway = check_gateway_health()
    return {
        "status": "ok" if gateway.get("ok") else "degraded",
        "openclaw_gateway": gateway,
    }


@app.post("/ask")
def ask(payload: AskRequest) -> dict:
    try:
        result = bridge.ask(payload)
        return {
            "status": "ok",
            "session_key": result["session_key"],
            "answer": result["answer"],
        }
    except OpenClawBridgeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error interno del bridge: {exc}") from exc


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("BACKEND_HOST", "127.0.0.1")
    port = int(os.getenv("BACKEND_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
