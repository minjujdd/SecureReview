const $ = s => document.querySelector(s);
function tab(signup) {
  $("#loginForm").hidden = signup; $("#signupForm").hidden = !signup;
  $("#tLogin").setAttribute("aria-pressed", String(!signup)); $("#tSignup").setAttribute("aria-pressed", String(signup));
  $("#msg").textContent = "";
}
$("#tLogin").onclick = () => tab(false);
$("#tSignup").onclick = () => tab(true);
async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Error(typeof data.detail === "string" ? data.detail : "요청을 처리할 수 없습니다.");
  return data;
}
$("#loginForm").onsubmit = async e => {
  e.preventDefault(); $("#msg").textContent = "";
  try { await post("/api/auth/login", { username: $("#lu").value, password: $("#lp").value }); location.href = "/app"; }
  catch (err) { $("#msg").textContent = err.message; }
};
$("#signupForm").onsubmit = async e => {
  e.preventDefault(); $("#msg").textContent = "";
  try {
    await post("/api/auth/signup", { username: $("#su").value, password: $("#sp").value, display_name: $("#sn").value });
    await post("/api/auth/login", { username: $("#su").value, password: $("#sp").value });
    location.href = "/app";
  } catch (err) { $("#msg").textContent = err.message; }
};
