// Événements datés et séries de contexte (pétrole Brent, El Niño / La Niña) sur les graphiques de prix.
// Dépend de app.js (esc, safeUrl, num, loadJSON, fmtPeriod, fmtPct, cssVar).

const EV = (() => {
  let data = null, ctx = null, pending = null;
  const KEY = "evenements-affichage";
  const DEFAULTS = { matiere: true, mondial: true, enso: false, brent: false };
  const TYPE_VARS = { politique: "--series-7", climat: "--series-3", logistique: "--series-4", energie: "--series-2", commerce: "--series-5", sanitaire: "--text-2" };
  const ACCORD = {
    confirme: "la variation va dans le sens annoncé par la source et elle est nette",
    faible: "la variation va dans le sens annoncé, mais elle reste dans l'ordinaire pour cette série",
    contraire: "les prix ont évolué dans le sens inverse de celui annoncé par la source",
  };

  function prefs() {
    try { return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) || "{}") }; } catch { return { ...DEFAULTS }; }
  }
  function savePrefs(p) { try { localStorage.setItem(KEY, JSON.stringify(p)); } catch { /* stockage indisponible */ } }

  function load() {
    pending ||= Promise.all([
      loadJSON("data/events.json").catch(() => null),
      loadJSON("data/contexte.json").catch(() => null),
    ]).then(([e, c]) => { data = e; ctx = c; return { events: e, context: c }; });
    return pending;
  }

  function typeColor(t) { return cssVar(TYPE_VARS[t] || "--text-2"); }
  function rgba(hex, a) {
    const m = /^#?([0-9a-f]{6})$/i.exec((hex || "").trim());
    if (!m) return `rgba(128,128,128,${a})`;
    const n = parseInt(m[1], 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
  }

  // Position d'une date sur l'axe : premier point de l'axe qui n'est pas antérieur à la date.
  function locate(periods, date) {
    if (!periods.length || !date) return -1;
    const len = periods[0].length; // 4 (année), 7 (mois) ou 10 (jour)
    const d = len === 10 ? (date.length === 7 ? date + "-01" : date) : date.slice(0, len);
    const i = periods.findIndex(p => p >= d);
    if (i < 0) return -1;
    if (i === 0 && periods[0] > d) return -1; // événement antérieur au début de l'axe
    return i;
  }

  function relevant(ids) {
    if (!data) return [];
    const set = new Set(ids);
    const p = prefs();
    return data.events.filter(e => {
      const mine = (e.series || []).some(s => set.has(s));
      return (mine && p.matiere) || (e.portee === "mondiale" && p.mondial);
    });
  }

  // Événements visibles sur l'axe affiché, du plus ancien au plus récent, numérotés.
  function visible(periods, ids) {
    return relevant(ids)
      .map(e => ({ e, i: locate(periods, e.date) }))
      .filter(x => x.i >= 0)
      .sort((a, b) => a.e.date < b.e.date ? -1 : 1)
      .map((x, k) => ({ ...x, n: k + 1 }));
  }

  // Ajoute marques et séries de contexte à un graphique ECharts déjà dessiné.
  // opts : { periods, ids, cur }
  function decorate(chart, opts) {
    if (!chart || !data) return [];
    const { periods, ids, cur } = opts;
    const p = prefs();
    const vis = visible(periods, ids);
    const lines = vis.map(({ e, i, n }, k) => ({
      xAxis: periods[i], name: e.titre, eventId: e.id,
      lineStyle: { color: typeColor(e.type), type: "dashed", width: 1.2 },
      label: { formatter: String(n), color: typeColor(e.type), fontWeight: 600, fontSize: 11, position: "end", distance: k % 2 ? 14 : 3 },
    }));
    const areas = [];
    vis.filter(x => x.e.fin).forEach(({ e, i }) => {
      let j = locate(periods, e.fin);
      if (j < 0) j = periods.length - 1;
      if (j > i) areas.push([{ xAxis: periods[i], itemStyle: { color: rgba(typeColor(e.type), 0.10) } }, { xAxis: periods[j] }]);
    });
    if (p.enso && ctx && ctx.episodes && periods[0].length >= 7) {
      const months = periods.map(x => x.slice(0, 7));
      ctx.episodes.forEach(ep => {
        const a = months.findIndex(m => m >= ep.debut);
        let b = -1; months.forEach((m, k) => { if (m <= ep.fin) b = k; });
        if (a < 0 || b < a) return;
        const warm = ep.type === "el-nino";
        areas.push([{ xAxis: periods[a], name: ensoName(ep),
          itemStyle: { color: rgba(cssVar(warm ? "--series-2" : "--series-1"), 0.09) },
          label: { show: true, position: "insideTop", color: cssVar("--text-2"), fontSize: 10, formatter: warm ? "El Niño" : "La Niña" } },
        { xAxis: periods[b] }]);
      });
    }
    const option = { series: [{ markLine: { symbol: "none", silent: false, animation: false, data: lines,
      tooltip: { show: false }, emphasis: { lineStyle: { width: 2 } } },
      markArea: { silent: true, animation: false, data: areas } }] };

    const brent = ctx && ctx.brent;
    if (p.brent && brent && periods[0].length >= 7) {
      const pos = new Map(brent.months.map((m, k) => [m, k]));
      const arr = cur === "eur" && brent.eur_bbl ? brent.eur_bbl : brent.usd_bbl;
      const vals = periods.map(x => { const k = pos.get(x.slice(0, 7)); return k === undefined ? null : num(arr[k]); });
      const unit = cur === "eur" && brent.eur_bbl ? "€/baril" : "$/baril";
      option.grid = { right: 56 };
      option.yAxis = [{}, { type: "value", scale: true, position: "right", name: unit, nameTextStyle: { color: cssVar("--text-2") },
        axisLabel: { color: cssVar("--text-2") }, splitLine: { show: false } }];
      option.series.push({ id: "ctx-brent", name: `Pétrole Brent (${unit})`, type: "line", yAxisIndex: 1, data: vals,
        showSymbol: false, connectNulls: true, lineStyle: { width: 1.5, type: "dotted", color: cssVar("--text-2") },
        itemStyle: { color: cssVar("--text-2") }, tooltip: { valueFormatter: v => v === null || v === undefined ? "–" : `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(v)} ${unit}` } });
    }
    chart.setOption(option);
    chart.off("click");
    chart.on("click", params => {
      if (params.componentType !== "markLine" || !params.data || !params.data.eventId) return;
      const el = document.getElementById("ev-" + params.data.eventId);
      if (el) { el.scrollIntoView({ behavior: "smooth", block: "center" }); el.classList.add("flash"); setTimeout(() => el.classList.remove("flash"), 1500); }
    });
    return vis;
  }

  // « La Niña » est féminin : « La Niña forte », « El Niño fort ».
  function ensoName(ep) {
    const warm = ep.type === "el-nino";
    const adj = warm ? ep.intensite : ({ "modéré": "modérée", "fort": "forte", "très fort": "très forte" }[ep.intensite] || ep.intensite);
    return (warm ? "El Niño " : "La Niña ") + adj;
  }

  function fmtDate(d) {
    if (/^\d{4}-\d{2}$/.test(d)) return fmtPeriod(d);
    return new Date(d + "T00:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
  }

  function measureText(m) {
    if (m.statut !== "ok") return `<span class="muted">${esc(m.nom)} : ${esc(m.raison || "pas de mesure")}.</span>`;
    const rank = num(m.rang) !== null ? ` · plus forte que ${Math.round(m.rang * 100)} % des variations sur 6 mois de cette série` : "";
    const acc = m.accord ? ` <span class="acc ${esc(m.accord)}" title="${esc(ACCORD[m.accord] || "")}">${m.accord === "confirme" ? "effet net" : m.accord === "faible" ? "effet faible" : "sens contraire"}</span>` : "";
    return `${esc(m.nom)} : <strong class="${m.variation > 0 ? "up" : m.variation < 0 ? "down" : ""}">${fmtPct(m.variation)}</strong>
      <span class="muted">(${esc(m.devise || "")}, moyenne des 6 mois suivants / des 3 mois précédents${rank})</span>${acc}`;
  }

  function item(e, n, onlyIds) {
    const color = typeColor(e.type);
    const srcs = (e.sources || []).map(s => `<a href="${esc(safeUrl(s.url))}" rel="noopener" target="_blank">${esc(s.nom)}</a>${s.date ? ` <span class="muted">(${esc(fmtDate(s.date))})</span>` : ""}`).join(" · ");
    let mesures = e.mesures || [];
    if (onlyIds) mesures = mesures.filter(m => onlyIds.has(m.serie) || m.serie === "brent");
    const expect = e.effet_attendu ? `<p class="muted">Effet annoncé par la source : ${e.effet_attendu === "hausse" ? "hausse" : "baisse"} des prix.</p>` : "";
    return `<li class="ev" id="ev-${esc(e.id)}" style="--ev:${esc(color)}">
      <div class="ev-head">${n ? `<span class="ev-n">${n}</span>` : ""}<span class="ev-type">${esc(e.type_libelle)}</span>
        <span class="muted">${esc(fmtDate(e.date))}${e.fin ? " → " + esc(fmtDate(e.fin)) : ""}${e.portee === "mondiale" ? " · événement mondial" : ""}</span></div>
      <div class="ev-title">${esc(e.titre)}</div>
      <p>${esc(e.resume)}</p>${expect}
      ${mesures.length ? `<ul class="ev-mes">${mesures.map(m => `<li>${measureText(m)}</li>`).join("")}</ul>` : ""}
      <p class="muted">Source${(e.sources || []).length > 1 ? "s" : ""} : ${srcs}</p>
    </li>`;
  }

  function controls(el, onChange) {
    const p = prefs();
    const box = (k, label) => `<label><input type="checkbox" data-k="${k}" ${p[k] ? "checked" : ""}> ${label}</label>`;
    el.innerHTML = box("matiere", "Événements de cette matière") + box("mondial", "Événements mondiaux")
      + box("enso", "El Niño / La Niña") + box("brent", "Pétrole Brent");
    el.addEventListener("change", ev => {
      const k = ev.target.dataset.k; if (!k) return;
      const q = prefs(); q[k] = ev.target.checked; savePrefs(q); onChange();
    });
  }

  // Liste des événements affichés sur le graphique (même numérotation que les marques).
  function renderList(el, vis, ids) {
    if (!el) return;
    if (!data) { el.innerHTML = ""; return; }
    if (!vis.length) { el.innerHTML = `<p class="muted">Aucun événement du catalogue sur cette période. <a href="evenements.html">Voir tous les événements</a>.</p>`; return; }
    const only = new Set(ids);
    el.innerHTML = `<ol class="ev-list">${vis.map(({ e, n }) => item(e, n, only)).join("")}</ol>
      <p class="muted">Variation = moyenne des 6 mois qui suivent l'événement comparée à celle des 3 mois qui le précèdent, dans la devise de la source.
      Elle montre si les prix ont bougé, pas que l'événement en est la cause. <a href="evenements.html">Tous les événements et la méthode</a>.</p>`;
  }

  return { load, decorate, ensoName, renderList, controls, item, typeColor, rgba, locate, fmtDate, get data() { return data; }, get context() { return ctx; } };
})();
