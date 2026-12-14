import ast
from pathlib import Path

def test_server_syntax():
    ast.parse(Path('server/main.py').read_text(encoding='utf-8'))

def test_agent_syntax():
    ast.parse(Path('agent/agent.py').read_text(encoding='utf-8'))
