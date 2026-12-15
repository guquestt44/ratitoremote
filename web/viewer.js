const $ = (id) => document.getElementById(id);
const hostStatus = $("hostStatus");
const statusEl = $("status");
const video = $("remoteVideo");
const viewerPanel = $("viewer");
const connectButton = $("connect");
let hostWs = null, viewerWs = null, hostPc = null, viewerPc = null;
let hostGenerating = false;
let screenStream = null, sessionCode = null;
let pendingHostIce = [], pendingViewerIce = [];

const setHostStatus = (message) => hostStatus.textContent = message;
const setStatus = (message) => statusEl.textContent = message;
const wsUrl = () => `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`;
const rtcConfig = { iceServers: [{ urls: "stun:stun.l.google.com:19302" }] };

function startHostSession() {
  if (hostGenerating) return;
  hostGenerating = true;
  $("shareScreen").disabled = true;
  $("shareScreen").textContent = "Gerando acesso...";
  setHostStatus("Conectando ao servidor e criando os dados temporários desta sessão...");

  hostWs = new WebSocket(wsUrl());
  hostWs.onopen = () => {
    hostWs.send(JSON.stringify({ type: "host_register" }));
  };
  hostWs.onmessage = async (event) => {
    const message = JSON.parse(event.data);
    if (message.type === "session_created") {
      sessionCode = message.code;
      hostGenerating = false;
      $("myCode").textContent = sessionCode.replace(/(\d{3})(\d{3})(\d{3})/, "$1 $2 $3");
      $("myPassword").textContent = "Senha definida pelo proprietário";
      $("copyCredentials").disabled = false;
      $("shareScreen").disabled = false;
      $("shareScreen").textContent = screenStream
        ? "Parar compartilhamento"
        : "Compartilhar minha tela";
      setHostStatus("Código de acesso pronto. Compartilhe seu código de acesso e a senha que você configurou em Meu computador.");
    } else if (message.type === "approval_request") {
      const accepted = Boolean(screenStream) && window.confirm("Outro computador deseja visualizar sua tela. Você autoriza esta conexão?");
      if (!screenStream) setHostStatus("Compartilhe sua tela antes de autorizar uma conexão.");
      hostWs.send(JSON.stringify({ type: "approval", approved: accepted }));
      setHostStatus(accepted ? "Conexão autorizada. Preparando a transmissão da tela..." : "Solicitação recusada. Aguardando outra conexão.");
    } else if (message.type === "offer") {
      await answerViewerOffer(message.description);
    } else if (message.type === "ice" && message.candidate) {
      try {
        if (hostPc?.remoteDescription) await hostPc.addIceCandidate(message.candidate);
        else pendingHostIce.push(message.candidate);
      } catch (_) {}
    } else if (message.type === "session_closed") {
      stopHostPeer();
      setHostStatus("A conexão foi encerrada. Gere um novo acesso para iniciar outra sessão.");
    } else if (message.type === "error") {
      setHostStatus(message.message || "O servidor não conseguiu gerar o acesso.");
      hostGenerating = false;
      $("shareScreen").disabled = false;
      $("shareScreen").textContent = "Compartilhar minha tela";
    }
  };
  hostWs.onerror = () => {
    setHostStatus("Falha ao conectar ao servidor. Confira se o deploy foi atualizado e tente novamente.");
    hostGenerating = false;
    $("shareScreen").disabled = false;
    $("shareScreen").textContent = "Tentar novamente";
  };
  hostWs.onclose = () => {
    if (hostGenerating) {
      hostGenerating = false;
      setHostStatus("O servidor encerrou a conexão antes de gerar seus dados. Tente novamente.");
      $("shareScreen").disabled = false;
      $("shareScreen").textContent = "Tentar novamente";
    }
  };
}

async function answerViewerOffer(description) {
  if (!screenStream) {
    setHostStatus("A tela não está sendo compartilhada. Inicie o compartilhamento antes de aceitar uma conexão.");
    hostWs.send(JSON.stringify({ type: "approval", approved: false }));
    return;
  }
  stopHostPeer();
  hostPc = new RTCPeerConnection(rtcConfig);
  screenStream.getTracks().forEach(track => hostPc.addTrack(track, screenStream));
  hostPc.onicecandidate = event => {
    if (event.candidate && hostWs?.readyState === WebSocket.OPEN) {
      hostWs.send(JSON.stringify({ type: "ice", candidate: event.candidate }));
    }
  };
  await hostPc.setRemoteDescription(description);
  for (const candidate of pendingHostIce) {
    try { await hostPc.addIceCandidate(candidate); } catch (_) {}
  }
  pendingHostIce = [];
  const answer = await hostPc.createAnswer();
  await hostPc.setLocalDescription(answer);
  hostWs.send(JSON.stringify({ type: "answer", description: hostPc.localDescription }));
  hostPc.onconnectionstatechange = () => {
    if (hostPc?.connectionState === "connected") setHostStatus("Sua tela está sendo visualizada. Você pode parar quando quiser.");
    if (["failed", "disconnected", "closed"].includes(hostPc?.connectionState)) setHostStatus("A visualização foi interrompida.");
  };
}

async function startScreenShare() {
  if (!navigator.mediaDevices?.getDisplayMedia) {
    setHostStatus("Este navegador não oferece compartilhamento de tela. Use uma versão atual do Chrome ou Edge em HTTPS.");
    return;
  }
  try {
    screenStream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false });
    $("shareScreen").textContent = "Parar compartilhamento";
    $("shareScreen").classList.add("stop-share");
    setHostStatus("Tela compartilhada. Aguardando conexão de outro computador.");
    screenStream.getVideoTracks()[0].addEventListener("ended", () => {
      stopScreenShare();
      setHostStatus("Compartilhamento de tela encerrado.");
    });
  } catch (error) {
    if (error.name !== "NotAllowedError") setHostStatus("Não foi possível iniciar o compartilhamento da tela.");
    else setHostStatus("Compartilhamento cancelado. Seus dados de acesso continuam disponíveis.");
  }
}

function stopHostPeer() {
  if (hostPc) { hostPc.close(); hostPc = null; }
  pendingHostIce = [];
}
function stopScreenShare() {
  stopHostPeer();
  screenStream?.getTracks().forEach(track => track.stop());
  screenStream = null;
  $("shareScreen").textContent = "Compartilhar minha tela";
  $("shareScreen").classList.remove("stop-share");
}
$("shareScreen").addEventListener("click", () => {
  if (screenStream) {
    stopScreenShare();
    setHostStatus("Compartilhamento interrompido. Seus dados de acesso continuam ativos.");
    $("shareScreen").textContent = "Compartilhar minha tela";
    return;
  }

  // O servidor valida se a senha pessoal de acesso ao computador já foi salva.
  // O seletor de tela continua sendo aberto diretamente no clique do usuário.
  startScreenShare();
  if (!sessionCode || !hostWs || hostWs.readyState !== WebSocket.OPEN) {
    if (hostWs && hostWs.readyState !== WebSocket.CLOSED) {
      hostWs.onclose = null;
      hostWs.close();
    }
    hostWs = null;
    sessionCode = null;
    $("myCode").textContent = "Gerando código...";
    $("myPassword").textContent = "Senha definida por você";
    $("copyCredentials").disabled = true;
    startHostSession();
  }
});

$("copyCredentials").addEventListener("click", async () => {
  if (!sessionCode) return;
  const password = $("computerPassword").value;
  if (!password) { setHostStatus("Para copiar os dados, informe novamente a senha no campo de configuração da seção Meu computador."); return; }
  const credentials = `Código de acesso: ${sessionCode}\nSenha de acesso ao computador: ${password}`;
  try {
    await navigator.clipboard.writeText(credentials);
    $("copyCredentials").textContent = "Copiado!";
    setTimeout(() => $("copyCredentials").textContent = "Copiar", 1800);
  } catch (_) {
    setHostStatus("Não foi possível copiar automaticamente. Selecione os dados para copiá-los.");
  }
});

$("code").addEventListener("input", event => {
  event.target.value = event.target.value.toUpperCase().replace(/[^RT0-9]/g, "").slice(0, 10);
});

$("joinForm").addEventListener("submit", event => {
  event.preventDefault();
  connectToHost();
});

function connectToHost() {
  const code = $("code").value.trim();
  const password = $("password").value;
  if (!/^\d{9}$/.test(code) || !password || password.length > 128) {
    setStatus("Informe o código de acesso (RT + 8 números) e a senha definida pelo proprietário.");
    return;
  }
  connectButton.disabled = true;
  setStatus("Solicitando autorização no computador de destino...");
  viewerWs = new WebSocket(wsUrl());
  viewerWs.onopen = () => viewerWs.send(JSON.stringify({ type: "join_request", code, password }));
  viewerWs.onmessage = async event => {
    const message = JSON.parse(event.data);
    if (message.type === "error") {
      setStatus(message.message);
      resetViewer();
    } else if (message.type === "waiting_approval") {
      setStatus("Solicitação enviada. Aguardando autorização no outro computador...");
    } else if (message.type === "approval_result" && !message.approved) {
      setStatus("A conexão foi recusada no computador de destino.");
      resetViewer();
    } else if (message.type === "approval_result" && message.approved) {
      setStatus("Autorizado. Estabelecendo conexão para visualizar a tela...");
      await createViewerOffer();
    } else if (message.type === "answer" && viewerPc) {
      await viewerPc.setRemoteDescription(message.description);
      for (const candidate of pendingViewerIce) {
        try { await viewerPc.addIceCandidate(candidate); } catch (_) {}
      }
      pendingViewerIce = [];
    } else if (message.type === "ice" && message.candidate && viewerPc) {
      try {
        if (viewerPc.remoteDescription) await viewerPc.addIceCandidate(message.candidate);
        else pendingViewerIce.push(message.candidate);
      } catch (_) {}
    } else if (message.type === "session_closed") {
      setStatus("O computador de destino encerrou a sessão.");
      resetViewer();
    }
  };
  viewerWs.onerror = () => { setStatus("Não foi possível conectar ao servidor."); resetViewer(); };
  viewerWs.onclose = () => {
    if (viewerPc) resetViewer();
  };
}

async function createViewerOffer() {
  viewerPc = new RTCPeerConnection(rtcConfig);
  // A oferta precisa anunciar explicitamente que este navegador receberá vídeo.
  // Sem transceiver recvonly, a oferta pode sair sem seção de mídia e o host
  // não consegue devolver a transmissão, mesmo após a autorização.
  viewerPc.addTransceiver("video", { direction: "recvonly" });
  viewerPc.ontrack = async event => {
    const stream = event.streams && event.streams[0]
      ? event.streams[0]
      : new MediaStream([event.track]);
    video.srcObject = stream;
    video.muted = true;
    viewerPanel.classList.remove("hidden");
    try { await video.play(); } catch (_) {
      setStatus("Vídeo recebido. Se a reprodução não iniciar, clique no vídeo para reproduzir.");
    }
    setStatus("Conectado. Você está visualizando a tela remotamente.");
  };
  viewerPc.onicecandidate = event => {
    if (event.candidate && viewerWs?.readyState === WebSocket.OPEN) {
      viewerWs.send(JSON.stringify({ type: "ice", candidate: event.candidate }));
    }
  };
  viewerPc.onconnectionstatechange = () => {
    const state = viewerPc?.connectionState;
    if (state === "connecting") setStatus("Negociando vídeo entre os computadores...");
    if (state === "connected") setStatus("Conexão estabelecida. Aguardando imagem da tela...");
    if (state === "failed") {
      setStatus("Não foi possível estabelecer a rota de vídeo. A rede pode exigir um servidor TURN; tente novamente em outra rede.");
      resetViewer();
    }
    if (state === "disconnected") {
      setStatus("A conexão de vídeo foi perdida. Verifique a rede dos dois computadores.");
    }
  };
  try {
    const offer = await viewerPc.createOffer();
    await viewerPc.setLocalDescription(offer);
    if (viewerWs?.readyState !== WebSocket.OPEN) throw new Error("Sinalização encerrada");
    viewerWs.send(JSON.stringify({ type: "offer", description: viewerPc.localDescription }));
    setStatus("Oferta de vídeo enviada. Aguardando resposta do computador de destino...");
  } catch (error) {
    setStatus("Falha ao iniciar a negociação de vídeo: " + error.message);
    resetViewer();
  }
}

function resetViewer() {
  if (viewerPc) { viewerPc.close(); viewerPc = null; }
  pendingViewerIce = [];
  if (viewerWs) { const socket = viewerWs; viewerWs = null; if (socket.readyState === WebSocket.OPEN) socket.close(); }
  video.srcObject = null;
  viewerPanel.classList.add("hidden");
  connectButton.disabled = false;
}
$("disconnect").addEventListener("click", () => {
  viewerWs?.send(JSON.stringify({ type: "close_session" }));
  resetViewer();
  setStatus("Você se desconectou.");
});
$("fullscreen").addEventListener("click", () => video.requestFullscreen?.());

// No mouse, keyboard, clipboard, or remote-control data channel is created.
