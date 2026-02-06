let currentUser = null;

function qs(id){ return document.getElementById(id); }

function showToast(msg){
  const t = qs("toast");
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(showToast._tm);
  showToast._tm = setTimeout(()=>t.classList.add("hidden"), 3200);
}

function setAuthUI(){
  const st = qs("statusText");
  if(!currentUser){
    st.textContent = "Статус: не авторизован";
    qs("meName").textContent = "—";
    qs("meId").textContent = "—";
    qs("avatar").textContent = "🙂";
    qs("streakVal").textContent = "—";
    qs("myMonthCount").textContent = "—";
    return;
  }
  st.textContent = "Статус: авторизован";
  qs("meName").textContent = currentUser.first_name || currentUser.username || "User";
  qs("meId").textContent = currentUser.username ? "@"+currentUser.username : ("tg_id: "+(currentUser.telegram_id ?? "—"));
  qs("avatar").textContent = "😎";
}

async function api(path, opts = {}) {
  opts.headers = opts.headers || {};
  opts.headers["Content-Type"] = "application/json";
  opts.credentials = "include";
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch(_) {}
  if(!res.ok){
    const detail = (data && (data.detail || data.error)) ? (data.detail || data.error) : (res.status + " " + res.statusText);
    throw new Error(detail);
  }
  return data;
}

function getTgInitData(){
  try {
    if(window.Telegram && window.Telegram.WebApp){
      return window.Telegram.WebApp.initData || "";
    }
  } catch(_) {}
  return "";
}

// ---- Navigation ----
function switchScreen(name){
  document.querySelectorAll(".screen").forEach(s=>s.classList.add("hidden"));
  qs("screen-"+name).classList.remove("hidden");
  document.querySelectorAll(".navItem").forEach(b=>b.classList.remove("active"));
  document.querySelector(`.navItem[data-screen="${name}"]`).classList.add("active");
  const titles = {profile:"Профиль", workouts:"Тренировка", plan:"План", friends:"Друзья", top:"ТОП"};
  qs("subtitle").textContent = titles[name] || "Mini App";
  // auto-refresh top when opened
  if(name === "top") refreshTop().catch(e=>showToast(e.message));
}

// ---- Auth ----
async function loginTelegram(){
  const initData = getTgInitData();
  const res = await api("/api/auth/telegram", {method:"POST", body: JSON.stringify({initData})});
  currentUser = res.user;
  setAuthUI();
  showToast("Вход через Telegram: OK");
}

async function loginDev(){
  const res = await api("/api/auth/dev", {method:"POST", body: "{}"});
  currentUser = res.user;
  setAuthUI();
  showToast("DEV login: OK");
}

async function whoAmI(){
  const res = await api("/api/me", {method:"GET"});
  currentUser = res.user;
  setAuthUI();
  showToast("Профиль обновлён");
}

// ---- Profile helpers ----
async function refreshStreak(){
  const res = await api("/api/streak", {method:"GET"});
  qs("streakVal").textContent = String(res.streak ?? 0);
  qs("workoutsOut") && (qs("workoutsOut").textContent = "");
}

async function refreshMyMonth(){
  // Use leaderboard response and find me in it
  const tz_offset_min = new Date().getTimezoneOffset(); // JS style
  const res = await api(`/api/friends/stats?tz_offset_min=${encodeURIComponent(tz_offset_min)}`, {method:"GET"});
  const lb = res.leaderboard || [];
  const meRow = lb.find(x => x.user && currentUser && x.user.id === currentUser.id);
  qs("myMonthCount").textContent = String(meRow ? meRow.workouts : 0);
}

// ---- Workouts ----
async function startWorkout(){
  const res = await api("/api/workouts/start", {method:"POST", body:"{}"});
  qs("sessionId").value = res.session.id;
  qs("workoutsOut").textContent = JSON.stringify(res, null, 2);
  showToast("Тренировка начата");
}

async function finishWorkout(){
  const sid = qs("sessionId").value.trim();
  if(!sid) throw new Error("Нужен Session ID");
  const res = await api("/api/workouts/complete", {method:"POST", body: JSON.stringify({session_id: sid})});
  qs("workoutsOut").textContent = JSON.stringify(res, null, 2);
  showToast("Тренировка завершена");
}

async function repeatLast(){
  const res = await api("/api/sessions/repeat_last", {method:"POST", body:"{}"});
  qs("sessionId").value = res.session.id;
  qs("workoutsOut").textContent = JSON.stringify(res, null, 2);
  showToast("Создана новая сессия");
}

async function addSet(){
  const session_id = qs("sessionId").value.trim();
  const exercise_id = qs("setExerciseId").value.trim();
  const set_no = parseInt(qs("setNo").value || "1", 10);
  const weight = (qs("setWeight").value.trim() === "") ? null : parseFloat(qs("setWeight").value);
  const reps = (qs("setReps").value.trim() === "") ? null : parseInt(qs("setReps").value, 10);
  if(!session_id || !exercise_id) throw new Error("Нужны Session ID и Exercise ID");
  const res = await api("/api/sets", {method:"POST", body: JSON.stringify({session_id, exercise_id, set_no, weight, reps})});
  qs("workoutsOut").textContent = JSON.stringify(res, null, 2);
  showToast("Подход записан");
}

async function getPR(){
  const exercise_id = qs("prExerciseId").value.trim();
  if(!exercise_id) throw new Error("Нужен Exercise ID");
  const res = await api(`/api/exercises/${encodeURIComponent(exercise_id)}/pr`, {method:"GET"});
  qs("workoutsOut").textContent = JSON.stringify(res, null, 2);
}

// ---- Plan ----
async function addExercise(){
  const name = qs("exName").value.trim();
  const youtube_url = qs("exYoutube").value.trim() || null;
  if(!name) throw new Error("Введи название упражнения");
  const res = await api("/api/exercises", {method:"POST", body: JSON.stringify({name, youtube_url})});
  qs("planOut").textContent = JSON.stringify(res, null, 2);
  showToast("Упражнение добавлено");
}

async function listExercises(){
  const res = await api("/api/exercises", {method:"GET"});
  qs("planOut").textContent = JSON.stringify(res, null, 2);
}

async function createTemplate(){
  const title = prompt("Название шаблона тренировки:", "Workout A") || "Workout";
  const res = await api("/api/templates", {method:"POST", body: JSON.stringify({title})});
  qs("templateId").value = res.template.id;
  qs("planOut").textContent = JSON.stringify(res, null, 2);
  showToast("Шаблон создан");
}

async function listTemplates(){
  const res = await api("/api/templates", {method:"GET"});
  qs("planOut").textContent = JSON.stringify(res, null, 2);
}

async function addToTemplate(){
  const template_id = qs("templateId").value.trim();
  const exercise_id = qs("exerciseId").value.trim();
  const planned_sets = parseInt(qs("plannedSets").value || "0", 10) || null;
  const planned_reps = (qs("plannedReps").value || "").trim() || null;
  if(!template_id || !exercise_id) throw new Error("Нужны Template ID и Exercise ID");
  const res = await api(`/api/templates/${encodeURIComponent(template_id)}/exercises`, {
    method:"POST",
    body: JSON.stringify({exercise_id, planned_sets, planned_reps})
  });
  qs("planOut").textContent = JSON.stringify(res, null, 2);
  showToast("Добавлено в шаблон");
}

async function startFromTemplate(){
  const template_id = qs("templateId").value.trim();
  if(!template_id) throw new Error("Нужен Template ID");
  const res = await api("/api/sessions/start_from_template", {method:"POST", body: JSON.stringify({template_id})});
  qs("sessionId").value = res.session.id;
  qs("workoutsOut").textContent = JSON.stringify(res, null, 2);
  switchScreen("workouts");
  showToast("Сессия создана по шаблону");
}

// ---- Friends ----
async function createInvite(){
  const res = await api("/api/friends/invite", {method:"POST", body:"{}"});
  qs("inviteOut").value = res.code;
  qs("friendsOut").textContent = JSON.stringify(res, null, 2);
  showToast("Invite code создан");
}

async function acceptInvite(){
  const code = qs("inviteIn").value.trim();
  if(!code) throw new Error("Вставь invite code");
  const res = await api("/api/friends/accept", {method:"POST", body: JSON.stringify({code})});
  qs("friendsOut").textContent = JSON.stringify(res, null, 2);
  showToast("Дружба добавлена");
}

async function friendsList(){
  const res = await api("/api/friends/list", {method:"GET"});
  qs("friendsOut").textContent = JSON.stringify(res, null, 2);
}

// ---- TOP ----
function renderLeaderboard(rows){
  const root = qs("leaderboard");
  root.innerHTML = "";
  if(!rows || rows.length === 0){
    root.innerHTML = `<div class="small">Пока пусто. Добавь друзей или заверши тренировки.</div>`;
    return;
  }
  rows.forEach(r=>{
    const u = r.user || {};
    const name = u.first_name || u.username || "User";
    const sub = u.username ? "@"+u.username : (u.telegram_id ? "tg_id: "+u.telegram_id : "");
    const badge = r.rank <= 3 ? ["🥇","🥈","🥉"][r.rank-1] : String(r.rank);
    const el = document.createElement("div");
    el.className = "lbRow";
    el.innerHTML = `
      <div class="lbLeft">
        <div class="badge">${badge}</div>
        <div>
          <div class="lbName">${escapeHtml(name)}</div>
          <div class="lbSub">${escapeHtml(sub)}</div>
        </div>
      </div>
      <div class="lbScore">${r.workouts ?? 0}</div>
    `;
    root.appendChild(el);
  });
}

function escapeHtml(s){
  return (s||"").toString()
    .replaceAll("&","&amp;")
    .replaceAll("<","&lt;")
    .replaceAll(">","&gt;")
    .replaceAll('"',"&quot;")
    .replaceAll("'","&#039;");
}

async function refreshTop(){
  const tz_offset_min = new Date().getTimezoneOffset();
  const res = await api(`/api/friends/top?tz_offset_min=${encodeURIComponent(tz_offset_min)}&limit=10`, {method:"GET"});
  renderLeaderboard(res.leaderboard || []);
  qs("topOut").textContent = JSON.stringify(res, null, 2);
  if(currentUser) refreshMyMonth().catch(()=>{});
}

// ---- Boot ----
function wire(){
  // nav
  document.querySelectorAll(".navItem").forEach(btn=>{
    btn.addEventListener("click", ()=>switchScreen(btn.dataset.screen));
  });

  // auth
  qs("btnTgLogin").onclick = ()=>loginTelegram().catch(e=>showToast(e.message));
  qs("btnDevLogin").onclick = ()=>loginDev().catch(e=>showToast(e.message));
  qs("btnMe").onclick = ()=>whoAmI().catch(e=>showToast(e.message));

  // profile
  qs("btnStreak").onclick = ()=>refreshStreak().catch(e=>showToast(e.message));
  qs("btnMyMonth").onclick = ()=>refreshMyMonth().catch(e=>showToast(e.message));

  // workouts
  qs("btnStart").onclick = ()=>startWorkout().catch(e=>showToast(e.message));
  qs("btnFinish").onclick = ()=>finishWorkout().catch(e=>showToast(e.message));
  qs("btnRepeatLast").onclick = ()=>repeatLast().catch(e=>showToast(e.message));
  qs("btnAddSet").onclick = ()=>addSet().catch(e=>showToast(e.message));
  qs("btnPR").onclick = ()=>getPR().catch(e=>showToast(e.message));

  // plan
  qs("btnAddEx").onclick = ()=>addExercise().catch(e=>showToast(e.message));
  qs("btnListEx").onclick = ()=>listExercises().catch(e=>showToast(e.message));
  qs("btnCreateTemplate").onclick = ()=>createTemplate().catch(e=>showToast(e.message));
  qs("btnListTemplates").onclick = ()=>listTemplates().catch(e=>showToast(e.message));
  qs("btnAddToTemplate").onclick = ()=>addToTemplate().catch(e=>showToast(e.message));
  qs("btnStartFromTemplate").onclick = ()=>startFromTemplate().catch(e=>showToast(e.message));

  // friends
  qs("btnInvite").onclick = ()=>createInvite().catch(e=>showToast(e.message));
  qs("btnAccept").onclick = ()=>acceptInvite().catch(e=>showToast(e.message));
  qs("btnFriendsList").onclick = ()=>friendsList().catch(e=>showToast(e.message));

  // top
  qs("btnTopRefresh").onclick = ()=>refreshTop().catch(e=>showToast(e.message));

  // Telegram theme
  try {
    if(window.Telegram && window.Telegram.WebApp){
      window.Telegram.WebApp.ready();
      window.Telegram.WebApp.expand();
    }
  } catch(_) {}

  // Try to fetch current user (cookie) silently
  whoAmI().catch(()=>{ setAuthUI(); });
}

document.addEventListener("DOMContentLoaded", wire);
