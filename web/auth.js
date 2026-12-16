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
  $auth("remoteApp").classList.remove("hidden");
  $auth("myCode").textContent = user.access_code || "Código não disponível";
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
 e.preventDefault();
 const form=e.currentTarget;
 const f=new FormData(form);
 const msg=$auth("registerMessage");
 msg.textContent="Enviando cadastro...";
 try{
   const result=await api("/api/register",{method:"POST",body:JSON.stringify(Object.fromEntries(f))});
   if(form && typeof form.reset==="function") form.reset();
   msg.textContent=`Usuário Cadastrado com Sucesso! Seu código de acesso é ${result.access_code}. Guarde-o. Seu cadastro está aguardando a aprovação do administrador.`;
 }
 catch(err){msg.textContent=err.message;}
});
async function loadComputerPasswordState(){
 try {
   const data=await api("/api/me");
   $auth("myCode").textContent=data.access_code || "Código não disponível";
   const form=$auth("computerPasswordForm"), edit=$auth("editComputerPassword"), del=$auth("deleteComputerPassword");
   if(data.has_computer_password){
     $auth("myPassword").textContent="Senha cadastrada";
     edit.textContent="Editar senha"; del.classList.remove("hidden");
     $auth("computerPasswordStatus").textContent="Sua senha está salva e será solicitada para acessar este computador.";
   } else {
     $auth("myPassword").textContent="Nenhuma senha cadastrada";
     edit.textContent="Criar senha"; del.classList.add("hidden");
     $auth("computerPasswordStatus").textContent="Crie e salve uma senha para permitir o acesso a este computador.";
   }
   $auth("shareScreen").disabled=false;
 } catch { $auth("computerPasswordStatus").textContent="Não foi possível carregar a configuração da senha."; }
}
$auth("editComputerPassword").addEventListener("click",()=>{
 $auth("computerPasswordForm").classList.remove("hidden");
 $auth("computerPassword").focus();
});
$auth("cancelPasswordEdit").addEventListener("click",()=>{
 const form=$auth("computerPasswordForm");
 if(form){form.classList.add("hidden");if(typeof form.reset==="function") form.reset();}
});
$auth("computerPasswordForm").addEventListener("submit",async e=>{
 e.preventDefault();
 const form = e.currentTarget;
 const password=$auth("computerPassword").value, confirm_password=$auth("computerPasswordConfirm").value;
 const msg=$auth("computerPasswordStatus"); msg.textContent="Salvando senha...";
 try {
   const result=await api("/api/computer/password",{method:"POST",body:JSON.stringify({password,confirm_password})});
   if(form && typeof form.reset==="function") form.reset();
   if(form) form.classList.add("hidden");
   await loadComputerPasswordState();
   msg.textContent=result.message || "Senha salva com sucesso!";
 } catch(err){msg.textContent=err.message;}
});
$auth("deleteComputerPassword").addEventListener("click",async()=>{
 if(!confirm("Excluir a senha de acesso a este computador? Depois disso, as próximas conexões poderão ser solicitadas sem senha.")) return;
 try { const result=await api("/api/computer/password",{method:"DELETE"}); $auth("computerPasswordStatus").textContent=result.message; await loadComputerPasswordState(); }
 catch(err){$auth("computerPasswordStatus").textContent=err.message;}
});
window.refreshComputerPasswordState=loadComputerPasswordState;
$auth("logoutButton").addEventListener("click",async()=>{await api("/api/logout",{method:"POST"}); location.reload();});
let resetPasswordUserId = null;
async function loadUsers(){
 const box=$auth("usersTable");
 try{const users=await api("/api/admin/users");
 if(!users.length){box.textContent="Nenhum cadastro recebido ainda.";return;}
 box.innerHTML=`<table class="admin-table"><thead><tr><th>Usuário</th><th>Código de acesso</th><th>Senha</th><th>Status</th><th>Ações</th></tr></thead><tbody>${users.map(u=>`<tr><td><b>${escapeHtml(u.name)}</b><br>${escapeHtml(u.email)}</td><td><b>${escapeHtml(u.access_code || "—")}</b></td><td><span class="password-protected">Protegida</span></td><td>${statusLabel(u.status)}</td><td><div class="admin-actions">${u.role==="admin"?"Administrador":`<button class="reset-password" data-id="${u.id}" data-name="${escapeHtml(u.name)}" data-action="reset-password">Redefinir senha</button>${u.status==="approved"?`<button class="block" data-id="${u.id}" data-action="block">Desautorizar</button>`:`<button class="approve" data-id="${u.id}" data-action="approve">Autorizar</button>`}${u.status!=="pending"?`<button data-id="${u.id}" data-action="revoke">Pendente</button>`:""}<button class="delete-user" data-id="${u.id}" data-action="delete" data-name="${escapeHtml(u.name)}">Excluir</button>`}</div></td></tr>`).join("")}</tbody></table>`;
 box.querySelectorAll("button[data-action]").forEach(b=>b.addEventListener("click",async()=>{
   const id=b.dataset.id, action=b.dataset.action;
   if(action==="reset-password") { openResetPassword(id,b.dataset.name); return; }
   if(action==="delete") {
     const name=b.dataset.name || "este usuário";
     if(!confirm(`Tem certeza que deseja excluir permanentemente a conta de ${name}? O acesso e as sessões dessa conta serão encerrados. Esta ação não pode ser desfeita.`)) return;
     try{await api(`/api/admin/users/${id}`,{method:"DELETE"});await loadUsers();}
     catch(e){alert(e.message);}
     return;
   }
   try{await api(`/api/admin/users/${id}/${action}`,{method:"POST"});await loadUsers();}
   catch(e){alert(e.message);}
 }));
 }catch(e){box.textContent=e.message;}
}
function openResetPassword(userId,userName){
 resetPasswordUserId=userId;
 $auth("resetPasswordUser").textContent=`Conta: ${userName || "usuário"}`;
 $auth("resetPasswordMessage").textContent="";
 $auth("resetPasswordForm").reset();
 $auth("resetPasswordModal").classList.remove("hidden");
 $auth("adminNewPassword").focus();
}
function closeResetPassword(){
 $auth("resetPasswordModal").classList.add("hidden");
 $auth("resetPasswordForm").reset();
 resetPasswordUserId=null;
}
$auth("cancelResetPassword").addEventListener("click",closeResetPassword);
$auth("resetPasswordForm").addEventListener("submit",async e=>{
 e.preventDefault();
 if(!resetPasswordUserId)return;
 const password=$auth("adminNewPassword").value;
 const confirm_password=$auth("adminConfirmPassword").value;
 const msg=$auth("resetPasswordMessage");
 if(password!==confirm_password){msg.textContent="A confirmação da senha não confere.";return;}
 msg.textContent="Salvando nova senha...";
 const submit=$auth("resetPasswordForm").querySelector('button[type="submit"]');
 submit.disabled=true;
 try{
   const result=await api(`/api/admin/users/${resetPasswordUserId}/password`,{method:"POST",body:JSON.stringify({password,confirm_password})});
   closeResetPassword();
   alert(result.message || "Nova senha definida com sucesso.");
   await loadUsers();
 }catch(err){msg.textContent=err.message;}
 finally{submit.disabled=false;}
});
function statusLabel(s){return ({pending:"Pendente",approved:"Autorizado",blocked:"Bloqueado"})[s]||s;}
function escapeHtml(v){return String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
refreshAuth();
