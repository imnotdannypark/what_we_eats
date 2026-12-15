const $ = (id) => document.getElementById(id);
const KIND = { certified: "운영자 인증", ad: "광고" };
const ERR = {
  admin_disabled: ".env에 ADMIN_TOKEN이 없어 운영자 기능이 꺼져 있어요.",
  admin_denied: "비밀번호가 맞지 않아요.",
  place_not_found: "주소를 지도에서 찾지 못했어요. 도시 이름까지 적어 보세요.",
  osm_busy: "지도 서버가 붐벼요. 잠시 뒤 다시 시도하세요.",
  geocode_failed: "주소 검색에 실패했어요. 잠시 뒤 다시 시도하세요.",
};
let token = "";
try { token = sessionStorage.getItem("admin") || ""; } catch { /* 저장 안 됨 */ }
let content;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c != null && c !== ""));
  return node;
}

async function call(method, path, body) {
  const res = await fetch(`/api/v1/admin${path}`, {
    method, headers: { Authorization: `Bearer ${token}`, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(ERR[data.detail] || (typeof data.detail === "string" ? data.detail : "입력을 확인하세요."));
  return data;
}

async function load() {
  const { items } = await call("GET", "/partners");
  $("panel").hidden = false;
  $("login").hidden = true;
  $("rows").replaceChildren(...items.map(row));
  if (!items.length) $("rows").append(el("tr", {}, el("td", { colSpan: 6 }, "아직 없어요.")));
}

function row(p) {
  const tr = el("tr", { className: p.active ? "" : "off" });
  const dish = p.dish ? content.dishes[p.dish]?.name : "전체";
  const del = el("button", { type: "button" }, "지우기");
  del.onclick = async () => {
    if (del.dataset.armed !== "1") { del.dataset.armed = "1"; del.textContent = "정말 지우기"; return; }
    try { await call("DELETE", `/partners/${p.id}`); await load(); } catch (e) { $("status").textContent = e.message; }
  };
  const toggle = el("button", { type: "button" }, p.active ? "끄기" : "켜기");
  toggle.onclick = async () => {
    try { await call("PATCH", `/partners/${p.id}?active=${!p.active}`); await load(); } catch (e) { $("status").textContent = e.message; }
  };
  tr.append(
    el("td", {}, KIND[p.kind]), el("td", {}, p.name, p.note ? el("div", { className: "hint" }, p.note) : null),
    el("td", {}, `${content.cuisines[p.cuisine]} · ${dish}`),
    el("td", {}, p.address, el("div", {}, el("a", {
      href: `https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lng}`, target: "_blank", rel: "noopener noreferrer",
    }, "찍힌 위치 확인"))),
    el("td", {}, p.ends_on || "없음"), el("td", {}, p.active ? "노출 중" : "꺼짐", el("div", { className: "row" }, toggle, del)));
  return tr;
}

$("login").onsubmit = async (e) => {
  e.preventDefault();
  token = $("token").value;
  try { await load(); try { sessionStorage.setItem("admin", token); } catch { /* 저장 안 됨 */ } $("status").textContent = ""; }
  catch (err) { $("status").textContent = err.message; }
};

$("add").onsubmit = async (e) => {
  e.preventDefault();
  $("status").textContent = "주소를 찾고 있어요…";
  try {
    const saved = await call("POST", "/partners", {
      kind: $("f-kind").value, name: $("f-name").value.trim(), cuisine: $("f-cuisine").value,
      dish: $("f-dish").value, address: $("f-address").value.trim(), url: $("f-url").value.trim(),
      note: $("f-note").value.trim(), ends_on: $("f-ends").value,
    });
    $("add").reset();
    fillDishes();
    $("status").textContent = `${saved.name}을(를) 등록했어요.`;
    await load();
  } catch (err) { $("status").textContent = err.message; }
};

function fillDishes() {
  const cuisine = $("f-cuisine").value;
  $("f-dish").replaceChildren(el("option", { value: "" }, "종류 전체"),
    ...Object.entries(content.dishes).filter(([, d]) => d.cuisine === cuisine).map(([id, d]) => el("option", { value: id }, d.name)));
}
$("f-cuisine").onchange = fillDishes;

content = await (await fetch("/api/v1/content?lang=ko")).json();
$("f-cuisine").replaceChildren(...Object.entries(content.cuisines).map(([id, label]) => el("option", { value: id }, label)));
fillDishes();
if (!content.features?.mood_places) $("status").textContent = "지금은 .env의 MOOD_PLACES가 꺼져 있어, 여기 등록한 곳이 사용자 화면에 나오지 않아요.";
if (token) load().catch((err) => { $("status").textContent = err.message; });
