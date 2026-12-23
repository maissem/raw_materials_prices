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

// Confiance dans un prix (calculée par collect/quality.py).
const GRADE_CLS = { "élevée": "c1", "moyenne": "c2", "faible": "c3", "très faible": "c4" };
function confBadge(q, withScore = false) {
  if (!q || !GRADE_CLS[q.grade]) return "";
  const s = num(q.score);
  return `<span class="conf ${GRADE_CLS[q.grade]}" title="Confiance dans ce prix${s !== null ? ` : ${s}/100` : ""}">Confiance ${esc(q.grade)}${withScore && s !== null ? ` · ${s}/100` : ""}</span>`;
}
function fmtRange(lo, hi, cur, rate) {
  const k = cur === "usd" && num(rate) ? rate : 1;
  return `${fmtPrice(lo * k, cur).replace("/kg", "")} à ${fmtPrice(hi * k, cur)}`;
}
function sourceList(sources) {
  return (sources || []).map(s => s.url
    ? `<a href="${esc(safeUrl(s.url))}" rel="noopener">${esc(s.name)}</a> <span class="muted">(${esc(s.reliability)})</span>`
    : `${esc(s.name)} <span class="muted">(${esc(s.reliability)})</span>`).join(" ; ");
}
// Fiche d'un produit de référence : fourchettes datées, borne de plausibilité, rareté, producteurs, sources.
function productCard(p, cur, rate) {
  const rg = (p.ranges || []).map(r => `<li>Fourchette du marché ${esc(r.from)} → ${esc(r.to)} : <strong>${fmtRange(r.lo, r.hi, cur, rate)}</strong>${r.comment ? `. ${esc(r.comment)}` : ""}<br><span class="src">Sources : ${sourceList(r.sources)}</span></li>`).join("");
  const b = Array.isArray(p.bounds) ? `<li>Borne de plausibilité : ${fmtRange(p.bounds[0], p.bounds[1], cur, rate)}. ${esc(p.bounds_why || "")}</li>` : "";
  const ra = p.rarity ? `<li>Rareté ${esc(p.rarity.level || "")} : ${esc(p.rarity.text || "")}${p.rarity.sources ? ` <span class="src">(${sourceList(p.rarity.sources)})</span>` : ""}</li>` : "";
  const pr = p.producers_text ? `<li>Producteurs : ${esc(p.producers_text)}${p.producers_sources ? ` <span class="src">(${sourceList(p.producers_sources)})</span>` : ""}</li>` : "";
  return `<h3>${esc(p.name)}</h3>${p.description ? `<p>${esc(p.description)}</p>` : ""}<ul>${rg}${b}${ra}${pr}</ul>`;
}

// Fourchette estimée ou prix observé, en €/kg dans les données : fmtPrice arrondirait à 0 les plantes à quelques centimes.
function fmtApprox(lo, hi, cur, rate) {
  const k = cur === "usd" ? rate : 1;
  const f = v => new Intl.NumberFormat("fr-FR", { maximumSignificantDigits: 2 }).format(v * k);
  return `${lo === hi ? f(lo) : `${f(lo)} à ${f(hi)}`} ${cur === "usd" ? "$" : "€"}/kg`;
}
const STATUS_TEXT = {
  "cohérent": "dans la fourchette estimée",
  "sous le coût matière": "inférieur au coût de la seule matière première",
  "en dessous": "sous la fourchette estimée",
  "au-dessus": "au-dessus de la fourchette estimée",
};
function estimateSide(name, side, cur, rate) {
  const e = side.estimate;
  const seen = side.observed.map(p => {
    const label = safeId(p.series) ? `<a href="matiere.html?id=${p.series}">${esc(p.label)}</a>` : sourceList([{ ...p.source, name: `${p.label} · ${p.source.name}` }]);
    const when = p.from ? `moyenne ${fmtPeriod(p.from)} à ${fmtPeriod(p.to)}` : fmtPeriod(p.to);
    return `<li><strong>${fmtApprox(p.lo, p.hi, cur, rate)}</strong>${STATUS_TEXT[p.status] ? `, ${STATUS_TEXT[p.status]}` : ""}<br><span class="src">${label}, ${when}</span></li>`;
  }).join("");
  return `<div class="tile"><div class="label">${esc(name)}</div>
    <div class="value">${e ? `≈ ${fmtApprox(e.lo, e.hi, cur, rate)}` : "–"}</div>
    <div class="sub">${e ? `Estimation d'après : ${esc(side.based_on)}` : "Pas d'estimation : aucun prix public de l'autre côté du calcul"}</div>
    ${seen ? `<div class="sub">Prix observés :</div><ul class="sub">${seen}</ul>` : ""}</div>`;
}
// Fiche d'une transformation (plante → extrait), calculée par collect/estimates.py.
function estimateCard(t, cur, rate) {
  const n = v => v.toLocaleString("fr-FR"), pct = v => Math.round(v * 100);
  const kg = t.kg[0] === t.kg[1] ? n(t.kg[0]) : `${n(t.kg[0])} à ${n(t.kg[1])}`;
  return `<h3>${esc(t.raw)} → ${esc(t.product)}</h3>
    <p>Rendement : ${kg} kg pour 1 kg. Part de la matière première dans le prix : ${pct(t.share[0])} à ${pct(t.share[1])} %.</p>
    <div class="forms">${estimateSide(t.raw, t.raw_side, cur, rate)}${estimateSide(t.product, t.product_side, cur, rate)}</div>
    ${t.comment ? `<p>${esc(t.comment)}</p>` : ""}
    <details><summary>Hypothèses et sources</summary><p>${esc(t.share_why)}</p><p class="src">Sources : ${sourceList(t.sources)}</p></details>`;
}

// ── Familles et matières (classement fait par collect/families.py) ──

// Texte sans accents ni majuscules, pour la recherche.
function norm(s) { return String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }

const PORT_NAMES = { nl: "Pays-Bas", es: "Espagne", uk: "Royaume-Uni" };
// Type de source d'une série, en clair et en peu de mots : [groupe, libellé court].
function sourceKind(m) {
  const id = m.id || "", src = m.source || "";
  if (m.category === "Prix par pays d'origine") {
    if (id.startsWith("miroir-")) return ["origine", "Par origine, tous pays acheteurs"];
    if (id.startsWith("ue-")) return ["origine", "Par origine, import UE"];
    return ["origine", "Par origine, import États-Unis"];
  }
  if (/^(nl|es|uk)-/.test(id)) return ["import", `Import ${PORT_NAMES[id.slice(0, 2)]}`];
  if (num(m.level) === 2) return ["marche", "Enchères (Inde)"];
  if (num(m.level) === 4) return ["marche", "Marché de gros (Inde)"];
  if (num(m.level) === 5) return ["export", "Export du pays producteur"];
  if (/Eurostat/i.test(src)) return ["import", "Import UE"];
  if (/Census/i.test(src)) return ["import", "Import États-Unis"];
  return ["import", "Import"];
}
const KIND_TITLES = {
  import: "Prix à l'import (UE, pays-ports, États-Unis)",
  export: "Prix à l'export des pays producteurs",
  origine: "Prix selon le pays d'origine",
  marche: "Marchés et enchères",
};

// Série vedette d'une matière : la première, dans l'ordre choisi, qui a un prix publié.
function headline(mat, byId) {
  const rows = (mat.series || []).map(s => byId[s]).filter(Boolean);
  return rows.find(r => !r.hidden && num(r.eur_kg) !== null) || rows.find(r => num(r.eur_kg) !== null) || rows[0] || null;
}

// Index des matières : id de série → { famille, matière } (la première matière qui la contient).
function seriesHome(families) {
  const home = {};
  for (const f of families || []) for (const m of f.matieres || []) for (const s of m.series || []) home[s] ||= { family: f, matiere: m };
  return home;
}

function breadcrumb(parts) {
  return `<div class="crumbs" role="navigation" aria-label="Fil d'Ariane">${parts.map(([label, href]) =>
    href ? `<a href="${esc(href)}">${esc(label)}</a>` : `<span>${esc(label)}</span>`).join(" <span aria-hidden=\"true\">›</span> ")}</div>`;
}
