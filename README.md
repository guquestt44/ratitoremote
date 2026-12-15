# Ratitools Remote

Portal de suporte remoto simples, com compartilhamento de tela somente para visualização. Não requer aplicativo ou agente instalado.

## Como funciona
- Ao abrir a página, o navegador se conecta ao servidor e o servidor gera um código de 9 dígitos e uma senha temporária de 8 caracteres.
- A pessoa que compartilhará a tela clica em **Compartilhar minha tela** e escolhe a tela/janela no seletor nativo do navegador.
- O visitante informa código e senha e solicita a conexão.
- O computador de destino precisa autorizar a solicitação.
- A conexão usa WebRTC para transmitir vídeo. Não há canal de dados, controle de mouse, teclado, clipboard ou execução de comandos remotos.

## Publicar no Render
1. Envie o conteúdo deste repositório ao GitHub.
2. No Render, crie um Web Service ligado ao repositório e selecione Docker.
3. Publique com HTTPS. O navegador exige contexto seguro para `getDisplayMedia`; em produção, use HTTPS.
4. Abra a URL publicada nos dois computadores.

## Executar localmente
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn server.main:app --reload
```
Acesse `http://127.0.0.1:8000` no computador anfitrião e no visitante. Para compartilhamento de tela entre dispositivos na rede, use HTTPS; `getDisplayMedia` não funciona em uma origem HTTP comum fora de localhost.

## Segurança e limitações
- Código e senha são gerados pelo servidor e associados a uma sessão mantida em memória.
- Sessões expiram após 60 minutos; reiniciar o servidor invalida todas as sessões.
- Há limite de tentativas de senha por sessão.
- O compartilhamento só começa após a escolha explícita da tela e a autorização do computador de destino.
- A página não transmite áudio.
- O servidor precisa de HTTPS/WSS em produção.
- O STUN público de demonstração está configurado. Algumas redes corporativas/restritas exigem servidor TURN para atravessar NAT/firewalls.
- Esta versão é um MVP; teste em redes e navegadores reais antes de uso operacional.
