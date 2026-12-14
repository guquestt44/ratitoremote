# Ratitools Remote (MVP inicial)

Portal independente de acesso remoto consentido. Não exige conta: cada sessão recebe código e senha temporários. O computador anfitrião precisa executar o agente e aprovar localmente cada solicitação.

## Estrutura
- `server/`: sinalização WebSocket (FastAPI), sem contas.
- `web/`: portal do visitante.
- `agent/`: agente Python para Windows (captura de tela e controle local autorizado).

## Publicar o servidor no Render
1. Crie um repositório GitHub vazio e envie todo o conteúdo desta pasta.
2. No Render, crie um Web Service ligado ao repositório e selecione Docker.
3. Configure domínio HTTPS. O portal usa WebSocket seguro automaticamente quando servido por HTTPS.
4. Configure `RATITOOLS_REMOTE_WS` no computador anfitrião com `wss://SEU-DOMINIO/ws`.

## Executar servidor local
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn server.main:app --reload
```
Abra http://127.0.0.1:8000.

## Executar o agente (Windows)
Use Python 3.11 de 64 bits. Instale dependências em um ambiente separado:
```powershell
py -3.11 -m venv .venv
.venv\\Scripts\\activate
pip install -r agent/requirements.txt
$env:RATITOOLS_REMOTE_WS="ws://127.0.0.1:8000/ws"
python agent/agent.py
```
O agente mostra o código e a senha. O usuário deve compartilhar esses dados com o visitante. Cada solicitação exige confirmação digitando `s` no computador anfitrião. Feche o agente ou pressione Ctrl+C para encerrar o compartilhamento.

## Limitações importantes desta versão
- É um protótipo/MVP, não um substituto pronto para produção do AnyDesk.
- A sinalização guarda sessões apenas na memória; reiniciar o serviço encerra todas as sessões.
- O servidor precisa de HTTPS/WSS em produção.
- O STUN público de demonstração está no navegador. Para redes restritas será necessário configurar TURN (por exemplo, coturn) e adicioná-lo à configuração ICE do navegador e do agente.
- A troca inicial de ICE/SDP e a compatibilidade de captura/codec precisam ser validadas em computadores e redes reais antes de uso externo.
- Transferência de arquivos, clipboard, múltiplos monitores, suporte a UAC/tela segura e instalador `.exe` não estão incluídos nesta primeira entrega.
- Não use em computadores de terceiros sem consentimento explícito. O agente mantém a janela de terminal visível e pede aprovação local.

## Segurança antes de produção
Adicionar limite de tentativas por IP, expiração automática das salas, TLS obrigatório, TURN autenticado, validação rigorosa dos comandos recebidos, logs mínimos de auditoria e instalador assinado. Não exponha o agente a sessões sem aprovação local.
