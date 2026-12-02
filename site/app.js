// Fonctions partagées par les pages du site.

// Les textes venant des fichiers de données (noms, pays, notes, sources) sont toujours
// échappés avant d'être insérés dans la page : un contenu piégé chez une source
// s'affiche alors comme du texte et ne peut pas s'exécuter.
function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
// N'accepte que les liens http(s) ; tout le reste (javascript:, data:…) est remplacé par « # ».
function safeUrl(u) {
  try { const x = new URL(u, location.href); return /^https?:$/.test(x.protocol) ? x.href : "#"; } catch { return "#"; }
}
// Identifiant de matière : lettres minuscules, chiffres et tirets uniquement.
function safeId(id) { return /^[a-z0-9-]{1,60}$/.test(id || "") ? id : null; }
// Nombre ou null : une valeur inattendue dans les données ne peut pas devenir du texte.
function num(v) { return typeof v === "number" && isFinite(v) ? v : null; }

const LEVELS = {
  1: { label: "Cours boursier", cls: "l1" },
  2: { label: "Enchère officielle", cls: "l2" },
  3: { label: "Prix moyen à l'import", cls: "l3" },
  4: { label: "Prix rapporté", cls: "l4" },
  5: { label: "Prix moyen à l'export", cls: "l5" },
};

const MONTHS_FR = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];

function getCurrency() {
  try { return localStorage.getItem("devise") === "usd" ? "usd" : "eur"; } catch { return "eur"; }
}
function setCurrency(c) {
  try { localStorage.setItem("devise", c); } catch { /* stockage indisponible */ }
}

function fmtPrice(v, cur) {
  v = num(v);
  if (v === null) return "–";
  const digits = v >= 100 ? 0 : 2;
  return new Intl.NumberFormat("fr-FR", { style: "currency", currency: cur.toUpperCase(), maximumFractionDigits: digits, minimumFractionDigits: digits }).format(v) + "/kg";
}
function fmtPct(v) {
  v = num(v);
  if (v === null) return "–";
  const s = new Intl.NumberFormat("fr-FR", { style: "percent", maximumFractionDigits: 1, signDisplay: "exceptZero" }).format(v);
  return s;
}
function pctClass(v) { v = num(v); return v > 0 ? "up" : v < 0 ? "down" : ""; }
function fmtKg(v) {
  v = num(v);
  if (v === null) return "–";
  if (v >= 1e6) return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(v / 1e6) + " kt";
  if (v >= 1e3) return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(v / 1e3) + " t";
  return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }).format(v) + " kg";
}
function fmtPeriod(p) {
  if (/^\d{4}-\d{2}$/.test(p)) { const [y, m] = p.split("-"); return `${MONTHS_FR[+m - 1]} ${y}`; }
  if (/^\d{4}-\d{2}-\d{2}$/.test(p)) { return new Date(p + "T00:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" }); }
  return esc(p);
}
function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

function badge(level) {
  const l = LEVELS[level] || LEVELS[3];
  return `<span class="badge ${l.cls}">${l.label}</span>`;
}

function sparkline(values, w = 120, h = 32) {
  const pts = (values || []).map((v, i) => [i, num(v)]).filter(([, v]) => v !== null);
  if (pts.length < 2) return "";
  const ys = pts.map(p => p[1]);
  const min = Math.min(...ys), max = Math.max(...ys);
  const sx = i => 2 + (i / (values.length - 1)) * (w - 4);
  const sy = v => max === min ? h / 2 : h - 3 - ((v - min) / (max - min)) * (h - 6);
  const d = pts.map(([i, v], k) => `${k ? "L" : "M"}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`).join("");
  const [li, lv] = pts[pts.length - 1];
  return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">
    <path d="${d}" fill="none" stroke="var(--series-1)" stroke-width="1.5" stroke-linejoin="round"/>
    <circle cx="${sx(li).toFixed(1)}" cy="${sy(lv).toFixed(1)}" r="2.5" fill="var(--series-1)"/></svg>`;
}

function currencyToggle(el, onChange) {
  const cur = getCurrency();
  el.innerHTML = `<button type="button" data-c="eur" aria-pressed="${cur === "eur"}">€ / kg</button><button type="button" data-c="usd" aria-pressed="${cur === "usd"}">$ / kg</button>`;
  el.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    setCurrency(b.dataset.c);
    el.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b));
    onChange(b.dataset.c);
  });
}

async function loadJSON(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path} : ${r.status}`);
  return r.json();
}

// Téléchargement d'un tableau en CSV (séparateur « ; » et virgule décimale, pour Excel en français).
function downloadCSV(filename, header, rows) {
  const cell = v => {
    if (v === null || v === undefined) return "";
    if (typeof v === "number") return String(v).replace(".", ",");
    const s = String(v);
    return /[;"\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const text = "﻿" + [header, ...rows].map(r => r.map(cell).join(";")).join("\r\n");
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
