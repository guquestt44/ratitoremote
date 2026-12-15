# Ratitools Remote

Portal de suporte remoto com compartilhamento de tela somente para visualização. Não exige aplicativo nem agente instalado.

## Como funciona
1. Abra a página e clique em **Gerar meu acesso**.
2. O servidor gera um código de 9 dígitos e uma senha temporária de 8 caracteres, vinculados a uma sessão real.
3. Clique em **Compartilhar minha tela** e selecione a tela ou janela no seletor do navegador.
4. No outro computador, informe o código e a senha e clique em **Solicitar conexão**.
5. O computador que compartilha a tela precisa autorizar a solicitação.

A conexão transmite somente vídeo da tela. Não há canal de dados, controle de mouse, teclado, clipboard ou execução de comandos remotos.

## Publicar no Render
1. Envie todo o conteúdo deste repositório ao GitHub, substituindo os arquivos antigos.
2. No Render, confirme que o serviço está conectado ao repositório e que o deploy foi concluído com sucesso.
3. Abra a URL HTTPS publicada. O navegador exige contexto seguro para compartilhar tela.
4. Atualize a página sem cache (Ctrl+F5) nos dois computadores.

## Executar localmente
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn server.main:app --reload
```
Acesse `http://127.0.0.1:8000`.

## Segurança e limitações
- A sessão é criada no servidor somente após o clique em **Gerar meu acesso e compartilhar minha tela**.
- Código e senha são aleatórios e vinculados à sessão no servidor.
- As sessões expiram após 60 minutos; reiniciar o servidor invalida todas.
- O computador anfitrião deve iniciar o compartilhamento e aprovar cada solicitação.
- O compartilhamento não transmite áudio.
- O servidor precisa de HTTPS/WSS em produção.
- O STUN público de demonstração está configurado. Algumas redes corporativas/restritas exigem TURN.
- Esta versão é um MVP e deve ser validada em computadores e redes reais antes de uso operacional.
