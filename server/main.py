"""Ratitools Remote: ephemeral, consent-based screen-viewing sessions."""
import asyncio
import hashlib
import secrets
import string
import time
import os
import sqlite3
import hmac
import json
from contextlib import contextmanager
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent.parent
app = FastAPI(title="Ratitools Remote", version="0.3.0")
app.mount("/static", StaticFiles(directory=BASE / "web"), name="static")

# In-memory sessions: restarting the service invalidates every code/password.
rooms = {}
SESSION_TTL = 60 * 60
MAX_ATTEMPTS = 8

DB_PATH = os.getenv("RATITOOLS_DB_PATH", str(BASE / "ratitools.db"))
COOKIE_NAME = "ratitools_session"
COOKIE_SECRET = os.getenv("RATITOOLS_COOKIE_SECRET", "")
ADMIN_EMAIL = os.getenv("RATITOOLS_ADMIN_EMAIL", "").strip().lower()
ADMIN_PASSWORD = os.getenv("RATITOOLS_ADMIN_PASSWORD", "")

def db():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn

def pw_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + "$" + digest.hex()

def pw_ok(password, stored):
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        actual = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()
        return hmac.compare_digest(actual, digest_hex)
    except Exception:
        return False

def unique_account_code(conn):
    while True:
        candidate = "RT" + "".join(secrets.choice(string.digits) for _ in range(8))
        if not conn.execute("SELECT 1 FROM users WHERE access_code=?", (candidate,)).fetchone():
            return candidate

def new_account_password():
    alphabet = string.ascii_letters + string.digits + "!@#$%*-_"
    return "".join(secrets.choice(alphabet) for _ in range(16))

def init_db():
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', role TEXT NOT NULL DEFAULT 'user', created_at REAL NOT NULL)")
        columns = {row['name'] for row in c.execute("PRAGMA table_info(users)").fetchall()}
        if 'access_code' not in columns:
            c.execute("ALTER TABLE users ADD COLUMN access_code TEXT")
        if 'computer_password_hash' not in columns:
            c.execute("ALTER TABLE users ADD COLUMN computer_password_hash TEXT")
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_access_code ON users(access_code) WHERE access_code IS NOT NULL")
        c.execute("CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at REAL NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id))")
        if ADMIN_EMAIL and ADMIN_PASSWORD:
            row = c.execute("SELECT id FROM users WHERE email=?", (ADMIN_EMAIL,)).fetchone()
            if not row:
                c.execute("INSERT INTO users(name,email,password_hash,status,role,created_at,access_code) VALUES(?,?,?,?,?,?,?)", ("Administrador", ADMIN_EMAIL, pw_hash(ADMIN_PASSWORD), "approved", "admin", time.time(), unique_account_code(c)))
            else:
                existing = c.execute("SELECT access_code FROM users WHERE email=?", (ADMIN_EMAIL,)).fetchone()
                if not existing['access_code']:
                    c.execute("UPDATE users SET access_code=? WHERE email=?", (unique_account_code(c), ADMIN_EMAIL))
                c.execute("UPDATE users SET status='approved', role='admin' WHERE email=?", (ADMIN_EMAIL,))
        # Atribui códigos permanentes a contas antigas, preservando os cadastros existentes.
        for old in c.execute("SELECT id FROM users WHERE access_code IS NULL OR access_code='' ").fetchall():
            c.execute("UPDATE users SET access_code=? WHERE id=?", (unique_account_code(c), old['id']))

init_db()

def current_user_from_token(token):
    if not token: return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    with db() as c:
        row = c.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?", (digest, time.time())).fetchone()
    return dict(row) if row else None

def require_user(request: Request, admin=False):
    user = current_user_from_token(request.cookies.get(COOKIE_NAME))
    if not user or user['status'] != 'approved': raise HTTPException(401, "Faça login com uma conta autorizada.")
    if admin and user['role'] != 'admin': raise HTTPException(403, "Apenas o administrador pode realizar esta ação.")
    return user

@app.post("/api/register")
async def register(payload: dict):
    name=str(payload.get('name','')).strip(); email=str(payload.get('email','')).strip().lower()
    if len(name)<2 or len(email)>254 or '@' not in email:
        raise HTTPException(400, "Informe nome e e-mail válido.")
    password = str(payload.get("password", ""))
    if len(password) < 10 or len(password) > 128:
        raise HTTPException(400, "Crie uma senha com pelo menos 10 caracteres.")
    try:
        with db() as c:
            code = unique_account_code(c)
            c.execute("INSERT INTO users(name,email,password_hash,status,role,created_at,access_code) VALUES(?,?,?,?,?,?,?)", (name,email,pw_hash(password),'pending','user',time.time(),code))
    except sqlite3.IntegrityError: raise HTTPException(409, "Este e-mail já possui cadastro.")
    return {"status":"pending", "access_code":code, "message":"Cadastro recebido. Seu código exclusivo já foi criado. Aguarde a aprovação do administrador."}

@app.post("/api/login")
async def login(payload: dict):
    # Aceita o código permanente (RT + 8 dígitos) ou o e-mail cadastrado.
    # Também normaliza espaços/hífens e aceita os 8 dígitos sem o prefixo RT.
    raw_identifier = str(payload.get('identifier', payload.get('email', ''))).strip()
    identifier = ''.join(raw_identifier.split()).upper().replace('-', '')
    if identifier.isdigit() and len(identifier) == 8:
        identifier = 'RT' + identifier
    password = str(payload.get('password', ''))
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE upper(access_code)=?", (identifier,)).fetchone()
        # Permite também o e-mail cadastrado para evitar confusão entre código e usuário.
        if not user and '@' in identifier:
            user = c.execute("SELECT * FROM users WHERE lower(email)=?", (identifier.lower(),)).fetchone()
    if not user or not pw_ok(password, user['password_hash']):
        raise HTTPException(401, "Código de acesso/e-mail ou senha incorretos. Confira se está usando a senha criada no cadastro, não a senha do computador.")
    if user['status'] != 'approved':
        raise HTTPException(403, "Sua conta ainda não foi autorizada ou está bloqueada. Peça ao administrador para verificar o status.")
    token=secrets.token_urlsafe(40); digest=hashlib.sha256(token.encode()).hexdigest()
    with db() as c: c.execute("INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)",(digest,user['id'],time.time()+60*60*24*7))
    response=JSONResponse({"name":user['name'],"role":user['role'],"access_code":user['access_code']})
    response.set_cookie(COOKIE_NAME,token,httponly=True,secure=True,samesite='lax',max_age=60*60*24*7,path='/')
    return response

@app.post("/api/computer/password")
async def save_computer_password(payload: dict, request: Request):
    user = require_user(request)
    new = str(payload.get("password", ""))
    confirm = str(payload.get("confirm_password", ""))
    if len(new) < 8 or len(new) > 128:
        raise HTTPException(400, "A senha do computador deve ter entre 8 e 128 caracteres.")
    if new != confirm:
        raise HTTPException(400, "A confirmação da senha não confere.")
    with db() as c:
        c.execute("UPDATE users SET computer_password_hash=? WHERE id=?", (pw_hash(new), user["id"]))
    # A troca da senha encerra sessões remotas já abertas para exigir a nova senha.
    for room_code, room in list(rooms.items()):
        if room.get("host_user_id") == user["id"]:
            for peer in (room.get("host"), room.get("viewer")):
                if peer:
                    try: await peer.send_json({"type":"session_closed", "message":"A senha de acesso ao computador foi alterada. Gere um novo código."})
                    except Exception: pass
            rooms.pop(room_code, None)
    return {"ok": True, "message": "Senha de acesso ao computador salva com sucesso."}

@app.delete("/api/computer/password")
async def delete_computer_password(request: Request):
    user = require_user(request)
    with db() as c:
        c.execute("UPDATE users SET computer_password_hash=NULL WHERE id=?", (user["id"],))
    for room_code, room in list(rooms.items()):
        if room.get("host_user_id") == user["id"]:
            for peer in (room.get("host"), room.get("viewer")):
                if peer:
                    try: await peer.send_json({"type":"session_closed", "message":"A senha do computador foi excluída."})
                    except Exception: pass
            rooms.pop(room_code, None)
    return {"ok": True, "message": "Senha do computador excluída. Crie outra para compartilhar a tela."}

@app.post("/api/logout")
async def logout(request: Request):
    token=request.cookies.get(COOKIE_NAME)
    if token:
        with db() as c: c.execute("DELETE FROM sessions WHERE token_hash=?",(hashlib.sha256(token.encode()).hexdigest(),))
    response=JSONResponse({"ok":True}); response.delete_cookie(COOKIE_NAME,path='/'); return response

@app.get("/api/me")
async def me(request: Request):
    user=require_user(request)
    return {"name":user['name'],"email":user['email'],"access_code":user['access_code'],"role":user['role'],"status":user['status'],"has_computer_password":bool(user.get('computer_password_hash'))}

@app.get("/api/admin/users")
async def admin_users(request: Request):
    require_user(request,True)
    with db() as c: rows=c.execute("SELECT id,name,email,access_code,status,role,created_at FROM users ORDER BY CASE WHEN role = 'admin' THEN 0 ELSE 1 END, created_at DESC").fetchall()
    return [dict(r) for r in rows]

@app.post("/api/admin/users/{user_id}/password")
async def admin_reset_user_password(user_id: int, payload: dict, request: Request):
    """Permite ao administrador definir uma nova senha sem revelar a senha atual."""
    require_user(request, True)
    new_password = str(payload.get("password", ""))
    confirm_password = str(payload.get("confirm_password", ""))
    if len(new_password) < 10 or len(new_password) > 128:
        raise HTTPException(400, "A nova senha deve ter entre 10 e 128 caracteres.")
    if new_password != confirm_password:
        raise HTTPException(400, "A confirmação da nova senha não confere.")

    with db() as c:
        target = c.execute("SELECT id, role FROM users WHERE id=?", (user_id,)).fetchone()
        if not target:
            raise HTTPException(404, "Usuário não encontrado.")
        if target["role"] == "admin":
            raise HTTPException(403, "A redefinição por esta tela está disponível somente para contas comuns.")
        c.execute("UPDATE users SET password_hash=? WHERE id=?", (pw_hash(new_password), user_id))
        # A nova senha passa a ser obrigatória no próximo login.
        c.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))

    # Encerra compartilhamentos ativos vinculados à conta para aplicar a alteração imediatamente.
    for room_code, room in list(rooms.items()):
        if room.get("host_user_id") == user_id or room.get("viewer_user_id") == user_id:
            for peer in (room.get("host"), room.get("viewer")):
                if peer:
                    try:
                        await peer.send_json({"type": "session_closed", "message": "A senha da conta foi redefinida pelo administrador."})
                    except Exception:
                        pass
            rooms.pop(room_code, None)

    return {"ok": True, "message": "Nova senha definida. O usuário deverá entrar novamente usando a nova senha."}


@app.post("/api/admin/users/{user_id}/{action}")
async def admin_action(user_id: int, action: str, request: Request):
    require_user(request,True)
    if action not in ('approve','block','revoke'): raise HTTPException(400,"Ação inválida.")
    status={'approve':'approved','block':'blocked','revoke':'pending'}[action]
    with db() as c:
        target=c.execute("SELECT role FROM users WHERE id=?",(user_id,)).fetchone()
        if not target: raise HTTPException(404,"Usuário não encontrado.")
        if target['role']=='admin': raise HTTPException(403,"Não é permitido alterar outro administrador por esta tela.")
        c.execute("UPDATE users SET status=? WHERE id=?",(status,user_id))
        if status!='approved': c.execute("DELETE FROM sessions WHERE user_id=?",(user_id,))
    # Invalidar imediatamente sessões remotas pertencentes ao usuário.
    for room_code, room in list(rooms.items()):
        if room.get('host_user_id')==user_id or room.get('viewer_user_id')==user_id:
            for peer in (room.get('host'),room.get('viewer')):
                if peer:
                    try: await peer.send_json({"type":"session_closed","message":"Conta desautorizada pelo administrador."})
                    except Exception: pass
            rooms.pop(room_code,None)
    return {"ok":True,"status":status}


@app.delete("/api/admin/users/{user_id}")
async def delete_admin_user(user_id: int, request: Request):
    """Remove definitivamente uma conta comum e encerra suas sessões."""
    admin = require_user(request, True)
    with db() as c:
        target = c.execute("SELECT id,name,role FROM users WHERE id=?", (user_id,)).fetchone()
        if not target:
            raise HTTPException(404, "Usuário não encontrado.")
        if target["role"] == "admin" or target["id"] == admin["id"]:
            raise HTTPException(403, "Não é permitido excluir uma conta administrativa.")
        # Remove primeiro as sessões autenticadas e depois a conta.
        c.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        c.execute("DELETE FROM users WHERE id=?", (user_id,))

    # Encerra imediatamente qualquer compartilhamento associado à conta excluída.
    for room_code, room in list(rooms.items()):
        if room.get("host_user_id") == user_id or room.get("viewer_user_id") == user_id:
            for peer in (room.get("host"), room.get("viewer")):
                if peer:
                    try:
                        await peer.send_json({"type": "session_closed", "message": "A conta foi excluída pelo administrador."})
                    except Exception:
                        pass
            rooms.pop(room_code, None)

    return {"ok": True, "message": "Conta excluída com sucesso."}


def new_code() -> str:
    while True:
        code = "".join(secrets.choice(string.digits) for _ in range(9))
        if code not in rooms:
            return code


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
    user = current_user_from_token(ws.cookies.get(COOKIE_NAME))
    if not user or user['status'] != 'approved':
        await ws.close(code=4401, reason="Conta não autorizada")
        return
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
                code = str(user.get("access_code") or "").upper()
                if not code:
                    await ws.send_json({"type":"error", "message":"Sua conta ainda não possui código de acesso."})
                    continue
                rooms.pop(code, None)
                rooms[code] = {
                    "password_hash": user.get("computer_password_hash"),
                    "host": ws, "viewer": None, "approved": False,
                    "created_at": time.time(), "attempts": 0,
                    "host_user_id": user['id'], "viewer_user_id": None,
                }
                role = "host"
                await ws.send_json({"type": "session_created", "code": code})

            elif kind == "join_request":
                requested_code = str(msg.get("code", "")).strip().upper()
                if len(requested_code) != 10 or not requested_code.startswith("RT") or not requested_code[2:].isdigit():
                    await ws.send_json({"type":"error", "message":"Informe o código de acesso no formato RT seguido de 8 números."})
                    continue
                room = get_room(requested_code)
                if not room or room["viewer"] is not None or room["approved"]:
                    await ws.send_json({"type": "error", "message": "Código inválido, expirado ou sessão ocupada."})
                    continue
                room["attempts"] += 1
                if room["attempts"] > MAX_ATTEMPTS:
                    await ws.send_json({"type": "error", "message": "Limite de tentativas excedido. Gere um novo código."})
                    continue
                saved_password_hash = room.get("password_hash")
                supplied_password = str(msg.get("password", ""))
                if saved_password_hash and not pw_ok(supplied_password, saved_password_hash):
                    await ws.send_json({"type": "error", "message": "Senha de acesso ao computador incorreta."})
                    continue
                if not saved_password_hash and supplied_password:
                    await ws.send_json({"type": "error", "message": "Este computador não possui senha configurada. Deixe o campo de senha vazio."})
                    continue
                code, role = requested_code, "viewer"
                room["viewer"] = ws
                room["viewer_user_id"] = user['id']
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
