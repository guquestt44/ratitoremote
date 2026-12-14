"""Ratitools Remote signaling server. No accounts; every session is ephemeral."""
import asyncio, hashlib, os, secrets, string
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Ratitools Remote", version="0.1.0")
app.mount("/static", StaticFiles(directory="web"), name="static")
rooms = {}  # code -> {password_hash, host, viewer, approved}


def password_hash(code, password):
    return hashlib.sha256((code + ":" + password).encode()).hexdigest()


def new_code():
    alphabet = string.digits
    while True:
        code = "".join(secrets.choice(alphabet) for _ in range(9))
        if code not in rooms:
            return code


@app.get("/")
async def home():
    return FileResponse("web/index.html")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "Ratitools Remote"}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    role = code = None
    try:
        while True:
            msg = await ws.receive_json()
            kind = msg.get("type")
            if kind == "host_register":
                code = new_code()
                password = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(10))
                rooms[code] = {"password_hash": password_hash(code, password), "host": ws, "viewer": None, "approved": False}
                role = "host"
                await ws.send_json({"type": "session_created", "code": code, "password": password})
            elif kind == "join_request":
                code = str(msg.get("code", ""))
                room = rooms.get(code)
                if not room or room["viewer"] is not None:
                    await ws.send_json({"type": "error", "message": "Código inválido ou sessão ocupada."})
                    continue
                if not secrets.compare_digest(room["password_hash"], password_hash(code, str(msg.get("password", "")))):
                    await ws.send_json({"type": "error", "message": "Senha incorreta."})
                    continue
                role = "viewer"
                room["viewer"] = ws
                await room["host"].send_json({"type": "approval_request", "code": code})
                await ws.send_json({"type": "waiting_approval"})
            elif kind == "approval":
                room = rooms.get(code)
                if role != "host" or not room:
                    continue
                approved = bool(msg.get("approved"))
                room["approved"] = approved
                if room["viewer"]:
                    await room["viewer"].send_json({"type": "approval_result", "approved": approved})
                if not approved:
                    room["viewer"] = None
            elif kind in ("offer", "answer", "ice"):
                room = rooms.get(code)
                if not room or not room["approved"]:
                    continue
                target = room["host"] if role == "viewer" else room["viewer"]
                if target:
                    await target.send_json(msg)
            elif kind == "close_session":
                room = rooms.get(code)
                if room:
                    other = room["viewer"] if role == "host" else room["host"]
                    if other:
                        try: await other.send_json({"type": "session_closed"})
                        except Exception: pass
                    rooms.pop(code, None)
                break
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        if code and code in rooms:
            room = rooms[code]
            other = room["viewer"] if role == "host" else room["host"]
            if other:
                try: await other.send_json({"type": "session_closed"})
                except Exception: pass
            rooms.pop(code, None)
