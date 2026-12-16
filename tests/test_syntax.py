import ast
from pathlib import Path


def test_server_syntax():
    ast.parse(Path("server/main.py").read_text(encoding="utf-8"))


def test_no_legacy_agent():
    assert not Path("agent/agent.py").exists()


def test_remote_control_removed():
    js = Path("web/viewer.js").read_text(encoding="utf-8")
    assert "createDataChannel" not in js
    assert "mouse_move" not in js
    assert "mouse_click" not in js
    assert "pyautogui" not in js


def test_access_is_explicitly_generated():
    html = Path("web/index.html").read_text(encoding="utf-8")
    js = Path("web/viewer.js").read_text(encoding="utf-8")
    assert 'id="shareScreen"' in html
    assert 'CÓDIGO DE ACESSO' in html
    assert 'maxlength="10" placeholder="Ex.: RT76903233"' in html
    assert 'id="computerPasswordForm"' in html
    assert 'id="computerPassword"' in html
    assert 'name="password"' in html
    assert '$("shareScreen").addEventListener("click"' in js
    assert 'addEventListener("click"' in js
    assert 'type: "host_register"' in js


def test_viewer_negotiates_incoming_video():
    js = Path("web/viewer.js").read_text(encoding="utf-8")
    assert 'addTransceiver("video", { direction: "recvonly" })' in js
    assert "setRemoteDescription" in js
    assert "ontrack" in js


def test_registration_and_admin_routes_exist():
    server = Path("server/main.py").read_text(encoding="utf-8")
    html = Path("web/index.html").read_text(encoding="utf-8")
    assert '@app.post("/api/register")' in server
    assert '@app.post("/api/login")' in server
    assert '@app.post("/api/computer/password")' in server
    assert 'computer_password_hash' in server
    assert '@app.post("/api/account/password")' not in server
    assert '@app.get("/api/admin/users")' in server
    assert 'id="registerForm"' in html
    assert 'id="adminPanel"' in html
    assert "current_user_from_token(ws.cookies.get(COOKIE_NAME))" in server


def test_admin_can_delete_regular_user_only():
    server = Path("server/main.py").read_text(encoding="utf-8")
    js = Path("web/auth.js").read_text(encoding="utf-8")
    assert '@app.delete("/api/admin/users/{user_id}")' in server
    assert 'DELETE FROM sessions WHERE user_id=?' in server
    assert 'DELETE FROM users WHERE id=?' in server
    assert 'Não é permitido excluir uma conta administrativa.' in server
    assert 'data-action="delete"' in js
    assert 'method:"DELETE"' in js


def test_admin_can_reset_regular_user_password_safely():
    server = Path("server/main.py").read_text(encoding="utf-8")
    js = Path("web/auth.js").read_text(encoding="utf-8")
    html = Path("web/index.html").read_text(encoding="utf-8")
    assert '@app.post("/api/admin/users/{user_id}/password")' in server
    assert 'UPDATE users SET password_hash=? WHERE id=?' in server
    assert 'DELETE FROM sessions WHERE user_id=?' in server
    assert 'target["role"] == "admin"' in server
    assert 'data-action="reset-password"' in js
    assert 'Protegida' in js
    assert 'id="resetPasswordForm"' in html
    assert 'id="adminNewPassword"' in html


def test_admin_list_is_first_and_no_pending_action_button():
    server = Path("server/main.py").read_text(encoding="utf-8")
    js = Path("web/auth.js").read_text(encoding="utf-8")
    assert "ORDER BY CASE WHEN role = 'admin' THEN 0 ELSE 1 END, created_at DESC" in server
    assert 'data-action="revoke">Pendente</button>' not in js
