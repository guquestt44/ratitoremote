const api = async (url, options={}) => {
  const response = await fetch(url, {credentials:"same-origin", headers:{"Content-Type":"application/json",...(options.headers||{})}, ...options});
  const data = await response.json().catch(()=>({}));
  if(!response.ok) throw new Error(data.detail || "Não foi possível concluir a operação.");
  return data;
};
const $auth = id => document.getElementById(id);
function showLoggedIn(user){
  $auth("authForms").classList.add("hidden"); $auth("accountBar").classList.remove("hidden");
  $auth("welcomeUser").textContent=`Olá, ${user.name} · ${user.role === "admin" ? "Administrador" : "Usuário autorizado"}`;
  $auth("accountCode").textContent=user.access_code || "não disponível";
  $auth("remoteApp").classList.remove("hidden");
  loadComputerPasswordState();
  if(user.role === "admin"){ $auth("adminPanel").classList.remove("hidden"); loadUsers(); }
}
async function refreshAuth(){
  try { const user=await api("/api/me"); showLoggedIn(user); }
  catch { $auth("authForms").classList.remove("hidden"); $auth("accountBar").classList.add("hidden"); $auth("remoteApp").classList.add("hidden"); $auth("adminPanel").classList.add("hidden"); }
}
$auth("loginForm").addEventListener("submit",async e=>{
 e.preventDefault(); const f=new FormData(e.currentTarget); const msg=$auth("loginMessage"); msg.textContent="Entrando...";
 try{const user=await api("/api/login",{method:"POST",body:JSON.stringify(Object.fromEntries(f))}); msg.textContent=""; showLoggedIn(user);}
 catch(err){msg.textContent=err.message;}
});
$auth("registerForm").addEventListener("submit",async e=>{
 e.preventDefault(); const f=new FormData(e.currentTarget); const msg=$auth("registerMessage"); msg.textContent="Enviando cadastro...";
 try{const result=await api("/api/register",{method:"POST",body:JSON.stringify(Object.fromEntries(f))}); msg.textContent=`${result.message} Seu código de acesso é ${result.access_code}. Guarde-o para entrar depois da aprovação.`; e.currentTarget.reset();}
 catch(err){msg.textContent=err.message;}
});
async function loadComputerPasswordState(){
 try { const data=await api("/api/me"); $auth("computerPasswordStatus").textContent=data.has_computer_password ? "Senha de acesso ao computador já configurada. Para alterá-la, informe a nova senha nos dois campos." : "Ainda não há senha configurada. Crie uma senha para permitir o acesso ao computador."; const share=$auth("shareScreen"); if(share) share.disabled=!data.has_computer_password; }
 catch { $auth("computerPasswordStatus").textContent="Não foi possível carregar a configuração da senha."; }
}
$auth("computerPasswordForm").addEventListener("submit",async e=>{
 e.preventDefault(); const password=$auth("computerPassword").value; const confirm_password=$auth("computerPasswordConfirm").value; const msg=$auth("computerPasswordStatus"); msg.textContent="Salvando senha do computador...";
 try { const result=await api("/api/computer/password",{method:"POST",body:JSON.stringify({password,confirm_password})}); msg.textContent=result.message; e.currentTarget.reset(); if(window.refreshComputerPasswordState) await window.refreshComputerPasswordState(); }
 catch(err){msg.textContent=err.message;}
});
window.refreshComputerPasswordState=loadComputerPasswordState;
$auth("logoutButton").addEventListener("click",async()=>{await api("/api/logout",{method:"POST"}); location.reload();});
async function loadUsers(){
 const box=$auth("usersTable");
 try{const users=await api("/api/admin/users");
 if(!users.length){box.textContent="Nenhum cadastro recebido ainda.";return;}
 box.innerHTML=`<table class="admin-table"><thead><tr><th>Usuário</th><th>Código exclusivo</th><th>Status</th><th>Ações</th></tr></thead><tbody>${users.map(u=>`<tr><td><b>${escapeHtml(u.name)}</b><br>${escapeHtml(u.email)}</td><td><b>${escapeHtml(u.access_code || "—")}</b></td><td>${statusLabel(u.status)}</td><td><div class="admin-actions">${u.role==="admin"?"Administrador":u.status==="approved"?`<button class="block" data-id="${u.id}" data-action="block">Desautorizar</button>`:`<button class="approve" data-id="${u.id}" data-action="approve">Autorizar</button>`}${u.role!=="admin"&&u.status!=="pending"?`<button data-id="${u.id}" data-action="revoke">Pendente</button>`:""}</div></td></tr>`).join("")}</tbody></table>`;
 box.querySelectorAll("button[data-action]").forEach(b=>b.addEventListener("click",async()=>{try{await api(`/api/admin/users/${b.dataset.id}/${b.dataset.action}`,{method:"POST"});loadUsers();}catch(e){alert(e.message);}}));
 }catch(e){box.textContent=e.message;}
}
function statusLabel(s){return ({pending:"Pendente",approved:"Autorizado",blocked:"Bloqueado"})[s]||s;}
function escapeHtml(v){return String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
refreshAuth();
