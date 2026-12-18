(function () {
  "use strict";
  const D = window.REA, M = D.meta, NS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const el = (n, a, p, t) => { const e = document.createElementNS(NS, n); for (const k in a || {}) e.setAttribute(k, a[k]); if (p) p.appendChild(e); if (t !== undefined) e.textContent = t; return e; };
  const fmt = (n) => Math.round(n).toLocaleString("en");
  const sgn = (x, d = 3) => (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(d);
  const CELL = 12.5; // half-resolution pixels per 500 m cell
  const byYear = {}; D.years.forEach((r) => (byYear[r.year] = r));
  const conf = D.years.filter((r) => r.confirmed_ha !== null);
  const confTotal = conf.reduce((a, r) => a + r.confirmed_ha, 0);
  const worst = D.upazilas[0];
  const pc = D.years.filter((r) => r.people_confirmed !== null);
  const peopleExposed = pc.reduce((a, r) => a + r.people_confirmed, 0);
  const permAvg = D.years.filter((r) => r.permanence !== null).reduce((a, r, _, arr) => a + r.permanence / arr.length, 0);

  // ---------------------------------------------------------------- headline stats
  $("stats").innerHTML = [
    [fmt(confTotal) + " ha", `confirmed land lost to the river, ${conf[0].year}–${conf[conf.length - 1].year + 1} (about ${fmt(confTotal / conf.length)} ha a year)`],
    [worst.name, `lost the most land: ${fmt(worst.confirmed_ha)} ha confirmed`],
    [fmt(peopleExposed), `people (WorldPop 2020) lived on land lost for good in ${pc[0].year}–${pc[pc.length - 1].year + 1}`],
    [fmt(D.people_high_risk), `people live in the ${D.cells_high_risk} highest-risk cells for the 2027 monsoon`],
  ].map(([b, s]) => `<div class="stat"><b>${b}</b><span>${s}</span></div>`).join("");

  // ---------------------------------------------------------------- controls
  const controls = $("controls");
  const modes = D.meta.years.map((y) => ({ key: String(y), label: `${y}–${String(y + 1).slice(2)}` }));
  modes.push({ key: "fc", label: "Forecast: 2027 monsoon" });
  const hash = location.hash.slice(1);
  let mode = modes.some((m) => m.key === hash) ? hash : String(D.meta.years[D.meta.years.length - 1]);
  modes.forEach((m) => {
    const b = document.createElement("button");
    b.className = "btn" + (m.key === "fc" ? " fc" : ""); b.type = "button"; b.textContent = m.label; b.dataset.k = m.key;
    b.setAttribute("role", "tab"); b.onclick = () => { mode = m.key; history.replaceState(null, "", "#" + m.key); render(); };
    controls.appendChild(b);
  });

  // ---------------------------------------------------------------- map
  const map = $("map");
  map.setAttribute("viewBox", `0 0 ${M.width} ${M.height}`);
  function drawMap() {
    map.innerHTML = "";
    el("rect", { width: M.width, height: M.height, fill: "#f4f1e8" }, map);
    const img = el("image", { x: 0, y: 0, width: M.width, height: M.height, href: mode === "fc" ? "img/river_2026.png" : `img/change_${mode}.png`, preserveAspectRatio: "none" }, map);
    img.setAttribute("image-rendering", "auto");
    if (mode === "fc") {
      D.cells.forEach(([r, c, risk]) => {
        const top = risk >= M.high_risk_cut;
        el("rect", { x: c * CELL, y: r * CELL, width: CELL, height: CELL, fill: top ? "#c8281c" : "#e08a2c", "fill-opacity": top ? 0.75 : Math.min(0.55, 0.08 + risk * 0.7), stroke: top ? "#7f1710" : "none", "stroke-width": 0.8 }, map);
      });
    }
    D.outline.forEach((u) => {
      u.polys.forEach((p) => el("path", { d: "M" + p.map((q) => q.join(" ")).join("L") + "Z", fill: "none", stroke: "#8a846f", "stroke-width": 1.2, "stroke-dasharray": "5 4", opacity: 0.8 }, map));
      el("text", { x: u.label[0], y: u.label[1], "font-size": 24, "text-anchor": "middle", fill: "#3d3a30", stroke: "#f4f1e8", "stroke-width": 5, "paint-order": "stroke", "font-weight": 600 }, map, u.name);
    });
    // scale bar: 10 km = 250 half-res px (40 m per px)
    const sx = M.width - 290, sy = M.height - 40;
    el("rect", { x: sx - 8, y: sy - 24, width: 290, height: 46, fill: "#fff", "fill-opacity": 0.8, rx: 6 }, map);
    el("rect", { x: sx, y: sy, width: 250, height: 7, fill: "#1c2024" }, map);
    el("text", { x: sx, y: sy - 8, "font-size": 20, fill: "#1c2024" }, map, "10 km");
    el("text", { x: sx + 262, y: sy + 8, "font-size": 20, fill: "#1c2024" }, map, "N ↑");
    $("legend").innerHTML = mode === "fc"
      ? `<span><i style="background:var(--river)"></i>river, ${M.season_dates["2026"][0].slice(0, 7)}</span><span><i style="background:#c8281c"></i>highest-risk 10%</span><span><i style="background:#e08a2c"></i>other bank cells (opacity = risk)</span>`
      : `<span><i style="background:var(--erode)"></i>eroded</span><span><i style="background:var(--gain)"></i>new land</span><span><i style="background:var(--river)"></i>river</span>`;
  }

  // ---------------------------------------------------------------- side panel
  function drawPanel() {
    const p = $("panel");
    if (mode === "fc") {
      const hot = D.hot.slice(0, 5).map((h) => `<li><b>${h.upazila}</b>: ${h.cells} cells, ~${fmt(h.people)} people</li>`).join("");
      const top = D.top.slice(0, 5).map((t) => `<li>${t.upazila} (${t.lat}°N, ${t.lon}°E): risk ${Math.round(t.risk * 100)}%</li>`).join("");
      p.innerHTML = `<h3>Forecast for the 2027 monsoon</h3>
        <p>Based on dry-season ${M.season_dates["2026"][0].slice(0, 4)} imagery. Each cell shows the chance that at least 5% of its bank land is lost.</p>
        <div class="kv"><div><b>${D.cells_high_risk}</b><span>highest-risk cells (top 10%)</span></div><div><b>${fmt(D.people_high_risk)}</b><span>people living in them (WorldPop 2020)</span></div></div>
        <h4>Where the risk is concentrated</h4><ol>${hot}</ol>
        <h4>Five highest-risk cells</h4><ul>${top}</ul>
        <p>Judged on past years, the top 10% of cells captured about ${Math.round(D.forecast.summary.find((s) => s.model === "lightgbm").top10_area_captured * 100)}% of the land that really eroded (chance would give 10%).</p>`;
      return;
    }
    const r = byYear[+mode], d0 = M.season_dates[mode], d1 = M.season_dates[String(+mode + 1)];
    const confTxt = r.confirmed_ha === null ? "not yet confirmed" : fmt(r.confirmed_ha) + " ha";
    p.innerHTML = `<h3>Monsoon ${mode}</h3>
      <p>Between the dry seasons of ${mode} (${d0[0].slice(0, 7)} to ${d0[d0.length - 1].slice(0, 7)}) and ${+mode + 1} (${d1[0].slice(0, 7)} to ${d1[d1.length - 1].slice(0, 7)}).</p>
      <div class="kv">
        <div><b style="color:var(--erode)">${fmt(r.provisional_ha)} ha</b><span>eroded (provisional)</span></div>
        <div><b>${confTxt}</b><span>confirmed a year later</span></div>
        <div><b style="color:#3f7f4f">${fmt(r.accreted_ha)} ha</b><span>new land (incl. sandbars)</span></div>
        <div><b>${r.people === null ? "n/a" : fmt(r.people)}</b><span>${r.people === null ? "no population data for earlier land" : "people (2020 grid) on provisionally eroded land"}</span></div>
      </div>
      <p>${r.permanence === null ? "The following dry season is the last in the record, so this year cannot be confirmed yet." : Math.round(r.permanence * 100) + "% of the eroded land was still river two dry seasons later."}</p>`;
  }

  // ---------------------------------------------------------------- charts
  function barYears() {
    const svg = $("bar-years"); svg.innerHTML = "";
    const L = 56, R = 16, T = 16, B = 40, w = 900 - L - R, h = 330 - T - B;
    const mx = Math.ceil(Math.max(...D.years.map((r) => r.provisional_ha)) / 1000) * 1000;
    const bw = w / D.years.length;
    for (let v = 0; v <= mx; v += 1000) {
      const y = T + h - (v / mx) * h;
      el("line", { x1: L, x2: L + w, y1: y, y2: y, stroke: "#eee9dc" }, svg);
      el("text", { x: L - 8, y: y + 4, "text-anchor": "end", "font-size": 11, fill: "#5f6670" }, svg, v.toLocaleString("en"));
    }
    D.years.forEach((r, i) => {
      const x = L + i * bw + bw * 0.18, bwid = bw * 0.64;
      const hp = (r.provisional_ha / mx) * h;
      el("rect", { x, y: T + h - hp, width: bwid, height: hp, fill: "#e9a59d", rx: 2 }, svg);
      if (r.confirmed_ha !== null) {
        const hc = (r.confirmed_ha / mx) * h;
        el("rect", { x, y: T + h - hc, width: bwid, height: hc, fill: "#c8281c", rx: 2 }, svg);
        el("text", { x: x + bwid / 2, y: T + h - hc + 16, "text-anchor": "middle", "font-size": 12, fill: "#fff", "font-weight": 600 }, svg, fmt(r.confirmed_ha));
      }
      el("text", { x: x + bwid / 2, y: T + h - hp - 6, "text-anchor": "middle", "font-size": 11, fill: "#5f6670" }, svg, fmt(r.provisional_ha));
      el("text", { x: x + bwid / 2, y: T + h + 18, "text-anchor": "middle", "font-size": 12, fill: "#1c2024" }, svg, r.period);
    });
    el("text", { x: L, y: 12, "font-size": 11, fill: "#5f6670" }, svg, "hectares");
  }
  function hbars(id, rows, color, unit) {
    const svg = $(id); svg.innerHTML = "";
    const L = 120, R = 62, T = 8, rh = 34, w = 440 - L - R, mx = Math.max(...rows.map((r) => r.v)) * 1.05;
    rows.forEach((r, i) => {
      const y = T + i * rh;
      el("text", { x: L - 8, y: y + 19, "text-anchor": "end", "font-size": 13, fill: "#1c2024" }, svg, r.label);
      el("rect", { x: L, y: y + 5, width: (r.v / mx) * w, height: 20, rx: 3, fill: color }, svg);
      el("text", { x: L + (r.v / mx) * w + 6, y: y + 20, "font-size": 12, fill: "#1c2024" }, svg, fmt(r.v) + (unit || ""));
    });
  }
  hbars("bar-up", D.upazilas.slice(0, 8).map((u) => ({ label: u.name, v: u.confirmed_ha })), "#c8281c");
  hbars("bar-hot", D.hot.slice(0, 8).map((h) => ({ label: h.upazila, v: h.people })), "#e08a2c");
  barYears();

  // forecast evaluation
  const S = {}; D.forecast.summary.forEach((s) => (S[s.model] = s));
  $("base").textContent = M.base_rate.toFixed(2);
  const fcRows = [["random", "Random"], ["cumulative_erosion", "Erosion history"], ["closeness_to_water", "Closest to river"], ["last_year_erosion", "Same place as last year"], ["logistic", "Logistic regression"], ["lightgbm", "LightGBM"]];
  (function () {
    const svg = $("bar-fc"); svg.innerHTML = "";
    const L = 150, R = 50, T = 10, rh = 34, w = 440 - L - R;
    fcRows.forEach(([k, lab], i) => {
      const y = T + i * rh, v = S[k].ap;
      el("text", { x: L - 8, y: y + 19, "text-anchor": "end", "font-size": 13, fill: "#1c2024" }, svg, lab);
      el("rect", { x: L, y: y + 5, width: (v / 0.6) * w, height: 20, rx: 3, fill: k === "lightgbm" ? "#0f4c81" : "#a9b6c3" }, svg);
      el("text", { x: L + (v / 0.6) * w + 6, y: y + 20, "font-size": 12, fill: "#1c2024" }, svg, v.toFixed(2));
    });
  })();
  const bs = (a, b) => D.forecast.bootstrap.find((x) => x.a === a && x.b === b);
  const b1 = bs("lightgbm", "last_year_erosion"), b2 = bs("lightgbm", "closeness_to_water");
  const imp = Object.entries(D.forecast.importance).sort((a, b) => b[1] - a[1]);
  const names = { water2km: "how much river is within 2 km", dwater1km: "whether the channel is advancing", acc1km: "new land nearby", dmin: "distance to the bank" };
  $("fc-text").innerHTML = [
    ["", "It beats the obvious guesses, every year.", `Average precision ${S.lightgbm.ap.toFixed(2)} vs ${S.last_year_erosion.ap.toFixed(2)} for "same place as last year" (difference ${sgn(b1.diff, 2)}, 95% CI ${sgn(b1.lo, 2)} to ${sgn(b1.hi, 2)}) and vs ${S.closeness_to_water.ap.toFixed(2)} for "closest to the river" (${sgn(b2.diff, 2)}, CI ${sgn(b2.lo, 2)} to ${sgn(b2.hi, 2)}). Intervals come from resampling 5 km blocks, because neighbouring cells are not independent.`],
    ["", "Flagging 10% of the bank captures about a third of the loss.", `The top 10% of cells held ${Math.round(S.lightgbm.top10_area_captured * 100)}% of the land that eroded; chance gives 10%, and "same place as last year" gives ${Math.round(S.last_year_erosion.top10_area_captured * 100)}%.`],
    ["", "The channel's behaviour matters more than past losses.", `The strongest signals were ${imp.slice(0, 3).map(([k]) => names[k] || k).join(", ")}.`],
    ["neg", "It is still a coarse screen.", `About ${Math.round((1 - S.lightgbm.top10_cells_hit) * 100)}% of the cells that eroded were not in the top 10%. Treat it as a way to prioritise attention, not a warning for a specific home.`],
  ].map(([c, t, b]) => `<div class="finding ${c}"><b>${t}</b><span>${b}</span></div>`).join("");

  // limits
  const sens = D.sensitivity, yrs = Object.keys(sens["0.0"]);
  $("limits-list").innerHTML = [
    `<strong>Only about ${Math.round(permAvg * 100)}% of one-monsoon "erosion" is still river a year later.</strong> The rest may be low land flooded by a higher dry-season water level. That is why the headline uses <em>confirmed</em> loss, and the latest year (${D.years[D.years.length - 1].period}) cannot be confirmed yet.`,
    "Retreat smaller than about 40 m (two pixels) is not reliably detectable with 20 m Sentinel-2 pixels, so totals are <strong>conservative</strong>. Thin slivers are removed on purpose.",
    "The dry-season water level differs by year. That moves the baseline between years; the result is stable to the water threshold (ranking of years barely changes when it shifts by ±0.1).",
    "Population comes from a <strong>2020</strong> modelled grid, so it cannot see people on land that was already gone, and exposure is only shown for 2021 onward. It counts people near the bank, not people who were displaced.",
    "The forecast is validated on four to five later years, in one river reach. It has not been tested on other rivers.",
    "One reach (about 40 × 55 km). The method is general; the evidence here is not a statement about the whole Jamuna.",
  ].map((t) => "<li>" + t + "</li>").join("");

  // ---------------------------------------------------------------- render
  function render() {
    controls.querySelectorAll(".btn").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.k === mode)));
    drawMap(); drawPanel();
  }
  render();
})();
