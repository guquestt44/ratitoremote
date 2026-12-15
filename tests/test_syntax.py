import ast
from pathlib import Path


def test_server_syntax():
    ast.parse(Path("server/main.py").read_text(encoding="utf-8"))


def test_host_agent_removed():
    assert not Path("agent/agent.py").exists()


def test_remote_control_removed_from_frontend():
    js = Path("web/viewer.js").read_text(encoding="utf-8")
    assert "createDataChannel" not in js
    assert "mouse_move" not in js
    assert "mouse_click" not in js
    assert "pyautogui" not in js
