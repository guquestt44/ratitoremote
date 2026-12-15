"""Ratitools Remote: ephemeral, consent-based screen-viewing sessions."""
import asyncio
import hashlib
import secrets
import string
import time
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent.parent
app = FastAPI(title="Ratitools Remote", version="0.2.0")
app.mount("/static", StaticFiles(directory=BASE / "web"), name="static")

# In-memory sessions: restarting the service invalidates every code/password.
rooms = {}
SESSION_TTL = 60 * 60
MAX_ATTEMPTS = 8


def password_hash(code: str, password: str) -> str:
    return hashlib.sha256((code + ":" + password).encode()).hexdigest()


def new_code() -> str:
    while True:
        code = "".join(secrets.choice(string.digits) for _ in range(9))
        if code not in rooms:
            return code


def new_password() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))


def get_room(code):
    room = rooms.get(code)
    if room and time.time() - room["created_at"] > SESSION_TTL:
        rooms.pop(code, None)
        return None
    return room


@app.get("/")
async def home():
    return FileResponse(BASE / "web" / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "Ratitools Remote"}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    role = None
    code = None
    try:
        while True:
            msg = await ws.receive_json()
            kind = msg.get("type")

            if kind == "host_register":
                # A conexão anfitriã só pode manter uma sessão ativa por vez.
                for old_code, old_room in list(rooms.items()):
                    if old_room.get("host") is ws:
                        rooms.pop(old_code, None)
                code = new_code()
                password = new_password()
                rooms[code] = {
                    "password_hash": password_hash(code, password),
                    "host": ws, "viewer": None, "approved": False,
                    "created_at": time.time(), "attempts": 0,
                }
                role = "host"
                await ws.send_json({"type": "session_created", "code": code, "password": password})

            elif kind == "join_request":
                requested_code = str(msg.get("code", "")).strip()
                room = get_room(requested_code)
                if not room or room["viewer"] is not None or room["approved"]:
                    await ws.send_json({"type": "error", "message": "Código inválido, expirado ou sessão ocupada."})
                    continue
                room["attempts"] += 1
                if room["attempts"] > MAX_ATTEMPTS:
                    await ws.send_json({"type": "error", "message": "Limite de tentativas excedido. Gere um novo código."})
                    continue
                supplied = password_hash(requested_code, str(msg.get("password", "")))
                if not secrets.compare_digest(room["password_hash"], supplied):
                    await ws.send_json({"type": "error", "message": "Senha temporária incorreta."})
                    continue
                code, role = requested_code, "viewer"
                room["viewer"] = ws
                await room["host"].send_json({"type": "approval_request"})
                await ws.send_json({"type": "waiting_approval"})

            elif kind == "approval":
                room = get_room(code)
                if role != "host" or not room:
                    continue
                approved = bool(msg.get("approved")) and room["viewer"] is not None
                room["approved"] = approved
                if room["viewer"]:
                    await room["viewer"].send_json({"type": "approval_result", "approved": approved})
                if not approved:
                    room["viewer"] = None

            elif kind in ("offer", "answer", "ice"):
                room = get_room(code)
                if not room or not room["approved"]:
                    continue
                target = room["host"] if role == "viewer" else room["viewer"]
                if target:
                    await target.send_json(msg)

            elif kind == "close_session":
                room = get_room(code)
                if room:
                    other = room["viewer"] if role == "host" else room["host"]
                    if other:
                        try:
                            await other.send_json({"type": "session_closed"})
                        except Exception:
                            pass
                    rooms.pop(code, None)
                break

    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        # Remove a sessão associada a este websocket mesmo em caso de queda inesperada.
        for room_code, room in list(rooms.items()):
            if room.get("host") is ws or room.get("viewer") is ws:
                other = room["viewer"] if room.get("host") is ws else room["host"]
                if other and other is not ws:
                    try:
                        await other.send_json({"type": "session_closed"})
                    except Exception:
                        pass
                rooms.pop(room_code, None)
