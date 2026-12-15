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


## Cadastro, aprovação e painel administrativo (versão 0.3)

O portal agora possui cadastro público, login e aprovação administrativa. Novos cadastros ficam como `pending` e não conseguem abrir o WebSocket de suporte até serem aprovados. O administrador pode aprovar, bloquear ou devolver a conta ao estado pendente. Bloquear/remove sessões de login e encerra sessões remotas ativas do usuário.

### Código e senha permanentes por usuário
Cada conta recebe no cadastro um código permanente exclusivo no formato `RT` + 8 dígitos e uma senha inicial aleatória de 16 caracteres. O portal mostra essas duas credenciais uma única vez ao concluir o cadastro; o usuário deve guardá-las. O login normal é feito com código + senha. O administrador principal também pode entrar com o e-mail configurado em `RATITOOLS_ADMIN_EMAIL` + `RATITOOLS_ADMIN_PASSWORD`. A senha fica armazenada somente como hash; o painel administrativo mostra o código, nunca a senha. Para contas criadas em versões anteriores, a inicialização do banco atribui automaticamente um código permanente sem apagar os cadastros; a senha que já existia continua válida.

### Configuração obrigatória no Render
Configure estas variáveis de ambiente no serviço antes de liberar o portal:

- `RATITOOLS_ADMIN_EMAIL`: e-mail da conta administradora inicial.
- `RATITOOLS_ADMIN_PASSWORD`: senha forte inicial (mínimo recomendado de 16 caracteres).
- `RATITOOLS_COOKIE_SECRET`: segredo aleatório longo para uso futuro em assinatura/gestão de sessão.
- `RATITOOLS_DB_PATH`: caminho persistente do banco SQLite, por exemplo `/var/data/ratitools.db`.

**Persistência:** associe um disco persistente do Render montado em `/var/data`. Sem disco persistente (ou migração para PostgreSQL gerenciado), o banco SQLite poderá ser perdido em novo deploy/reinicialização. Não publique o serviço com cadastro aberto antes de definir as variáveis do administrador e a persistência do banco.

### Limite desta entrega
Esta etapa implementa portal, autenticação central, autorização e bloqueio de sessões no serviço web. O agente/aplicativo Windows de controle remoto ainda não foi criado nesta entrega; a tela web atual continua sendo o cliente de compartilhamento/visualização já existente. O controle de mouse, teclado e clipboard requer o agente Windows e será uma etapa separada, integrado a estas mesmas contas e permissões.
