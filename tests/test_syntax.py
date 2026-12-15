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
    assert 'Gerar meu acesso e compartilhar minha tela' in html
    assert '$("shareScreen").addEventListener("click"' in js
    assert 'addEventListener("click"' in js
    assert 'type: "host_register"' in js


def test_viewer_negotiates_incoming_video():
    js = Path("web/viewer.js").read_text(encoding="utf-8")
    assert 'addTransceiver("video", { direction: "recvonly" })' in js
    assert "setRemoteDescription" in js
    assert "ontrack" in js
