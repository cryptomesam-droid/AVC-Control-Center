const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let authenticated = false, timer;

function toast(m){const t=$("#toast");t.textContent=m;t.classList.add("show");setTimeout(()=>t.classList.remove("show"),2500)}
async function api(path, opt = {}) {
  const r = await fetch("/api" + path, {...opt, credentials: "same-origin", headers: {"Content-Type": "application/json"},
    body: opt.body ? JSON.stringify(opt.body) : undefined});
  if (r.status === 401) { signOut(); throw new Error("Signed out"); }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return (r.headers.get("content-type") || "").includes("json") ? r.json() : r.text();
}
const act = fn => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message); } };

function show() {
  $("#login").hidden = authenticated; $("#app").hidden = !authenticated;
  clearInterval(timer);
  if (authenticated) { refresh(); timer = setInterval(refresh, 15000); }
}
async function signOut() { try { await fetch("/api/auth/logout", {method: "POST", credentials: "same-origin"}); } catch (_) {} authenticated = false; show(); }

$("#loginForm").onsubmit = async e => {
  e.preventDefault(); const f = new FormData(e.target);
  const r = await fetch("/api/auth/login", {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({username: f.get("u"), password: f.get("p")})});
  if (!r.ok) { $("#loginErr").textContent = "Wrong username or password"; return; }
  authenticated = true; $("#loginErr").textContent = ""; show();
};
$("#logout").onclick = signOut;

async function refresh() {
  try {
    const [o, nodes, dups, sum, alerts] = await Promise.all([api("/monitoring/overview"), api("/nodes"),
      api("/ips/duplicates"), api("/earnings/summary?days=30"), api("/monitoring/alerts")]);
    $("#stats").innerHTML = [["Online", o.online], ["Slow", o.slow], ["Offline", o.offline],
      ["Earned today", "$" + o.earned_today.toFixed(2)], ["Open alerts", o.open_alerts]]
      .map(([k, v]) => `<div class="stat"><b>${v}</b><span>${k}</span></div>`).join("");
    $("#dups").innerHTML = dups.map(d => `<div class="banner">Shared exit IP ${esc(d.ip)}: ${d.nodes.map(esc).join(", ")}. Give each node its own IP.</div>`).join("");
    $("#nodes").innerHTML = nodes.length ? nodes.map(n => `<div class="item ${n.enabled ? n.status : ""}">
      <div class="top"><strong>${esc(n.name)}</strong><span>${n.enabled ? esc(n.status) : "paused"}</span><span class="meta">${n.latency_ms ?? "-"} ms</span></div>
      <div class="meta">${esc(n.proxy)} &rarr; ${esc(n.ip || "no IP yet")} | ${esc(n.apps || "no apps")}</div>
      <div class="acts"><button data-a="check" data-id="${n.id}">Check now</button><button data-a="compose" data-id="${n.id}">Compose file</button>
      <button data-a="toggle" data-id="${n.id}" data-on="${n.enabled}">${n.enabled ? "Pause" : "Resume"}</button><button data-a="del" data-id="${n.id}">Delete</button></div>
      <details class="agent-panel"><summary>Remote agent: ${n.agent_configured ? "configured" : "not configured"}</summary>
        <form class="agent-config row" data-node="${n.id}">
          <input name="agent_url" type="url" placeholder="https://agent.example.com" required>
          <input name="agent_secret" type="password" minlength="32" maxlength="256" placeholder="Shared secret (32+ characters)" autocomplete="new-password" required>
          <button>Save agent settings</button>
        </form>
        <form class="agent-run row" data-node="${n.id}">
          <input name="project" placeholder="Pre-provisioned project name" pattern="[A-Za-z0-9][A-Za-z0-9_-]{0,47}" required>
          <button name="action" value="status">Status</button><button name="action" value="start">Start</button>
          <button name="action" value="restart">Restart</button><button name="action" value="stop">Stop</button>
        </form>
        <button data-a="agent-history" data-id="${n.id}">Load operation history</button>
        <div class="agent-history" id="agent-history-${n.id}"></div>
      </details></div>`).join("")
      : `<p class="empty">No nodes yet. Add your first proxy below.</p>`;
    $("#earnNode").innerHTML = nodes.map(n => `<option value="${n.id}">${esc(n.name)}</option>`).join("");
    const max = Math.max(...sum.by_day.map(d => d.amount), 0.0001);
    $("#bars").innerHTML = sum.by_day.map(d => `<i title="${d.key}: $${d.amount}" style="height:${Math.max(d.amount / max * 100, 2)}%"></i>`).join("");
    $("#total").textContent = "$" + sum.total.toFixed(2);
    $("#split").innerHTML = [...sum.by_app.map(a => `${a.key}: $${a.amount.toFixed(2)}`), ...sum.by_node.map(a => `${a.key}: $${a.amount.toFixed(2)}`)]
      .map(t => `<span>${esc(t)}</span>`).join("");
    $("#alerts").innerHTML = alerts.length ? alerts.map(a => `<div class="item ${a.level}"><div class="top"><strong>${esc(a.message)}</strong>
      <button data-a="resolve" data-id="${a.id}">Dismiss</button></div><div class="meta">${new Date(a.created_at).toLocaleString()}</div></div>`).join("")
      : `<p class="empty">All clear.</p>`;
    $("#updated").textContent = "Updated " + new Date().toLocaleTimeString();
  } catch (e) { if (authenticated) toast(e.message); }
}

document.addEventListener("click", act(async e => {
  const b = e.target.closest("button[data-a]"); if (!b) return;
  const id = b.dataset.id, a = b.dataset.a;
  if (a === "agent-history") { await loadAgentHistory(id); return; }
  if (a === "check") { b.textContent = "Checking..."; await api(`/nodes/${id}/check`, {method: "POST"}); }
  else if (a === "toggle") await api(`/nodes/${id}`, {method: "PATCH", body: {enabled: b.dataset.on !== "true"}});
  else if (a === "del") { if (!confirm("Delete this node and its history?")) return; await api(`/nodes/${id}`, {method: "DELETE"}); }
  else if (a === "resolve") await api(`/monitoring/alerts/${id}/resolve`, {method: "POST"});
  else if (a === "compose") {
    const t = await api(`/nodes/${id}/compose`), l = document.createElement("a");
    l.href = URL.createObjectURL(new Blob([t], {type: "text/yaml"})); l.download = "docker-compose.yml"; l.click(); toast("Compose file downloaded");
  }
  refresh();
}));

document.addEventListener("submit", act(async e => {
  const cfg = e.target.closest("form.agent-config");
  if (cfg) {
    e.preventDefault(); const f = new FormData(cfg);
    await api(`/nodes/${cfg.dataset.node}/agent`, {method: "PUT", body: {agent_url: f.get("agent_url"), agent_secret: f.get("agent_secret")}});
    cfg.reset(); toast("Remote agent settings saved"); refresh(); return;
  }
  const run = e.target.closest("form.agent-run");
  if (run) {
    e.preventDefault(); const submitter = e.submitter;
    const f = new FormData(run); const action = submitter?.value || "status";
    const result = await api(`/nodes/${run.dataset.node}/agent/operations`, {method: "POST", body: {project: f.get("project"), action}});
    toast(`Remote ${action}: ${result.state}`); await loadAgentHistory(run.dataset.node); return;
  }
}));

async function loadAgentHistory(id) {
  const rows = await api(`/nodes/${id}/agent/operations?limit=20`);
  const target = $(`#agent-history-${id}`);
  target.innerHTML = rows.length ? rows.map(r => `<div class="meta">${esc(r.created_at)} · ${esc(r.project)} · ${esc(r.action)} · ${esc(r.state)}${r.error ? " · " + esc(r.error) : ""}</div>`).join("") : `<p class="empty">No remote operations recorded.</p>`;
}

$("#nodeForm").onsubmit = act(async e => {
  e.preventDefault(); const f = Object.fromEntries(new FormData(e.target));
  await api("/nodes", {method: "POST", body: f}); e.target.reset(); toast("Node added"); refresh();
});
$("#earnForm").onsubmit = act(async e => {
  e.preventDefault(); const f = Object.fromEntries(new FormData(e.target));
  await api("/earnings", {method: "POST", body: {node_id: +f.node_id, app: f.app, amount: +f.amount}});
  e.target.amount.value = ""; toast("Earning logged"); refresh();
});
(async () => {
  try { const r = await fetch("/api/monitoring/overview", {credentials: "same-origin"}); authenticated = r.ok; }
  catch (_) { authenticated = false; }
  show();
})();
