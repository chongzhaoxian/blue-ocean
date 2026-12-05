const page = document.querySelector("#page");
const dialog = document.querySelector("#trace");
const navigation = [...document.querySelectorAll("[data-page]")];
const state = { page: "scan", store: "S05", filter: "all", area: "all", query: "", card: null };
const threshold = 5;
const money = new Intl.NumberFormat("en-MY", { style: "currency", currency: "MYR", maximumFractionDigits: 0 });
const sales = preview.stores.map(([id, area, change], index) => {
  const prior = preview.priorYearSales[index];
  const current = Math.round(prior * (1 + change / 100));
  return { id, area, prior, current, change: (current - prior) / prior * 100,
    flagged: Math.abs(current - prior) * 100 > prior * threshold };
});
const areas = [...new Set(sales.map(({ area }) => area))];

function totals(stores) {
  const prior = stores.reduce((sum, store) => sum + store.prior, 0);
  const current = stores.reduce((sum, store) => sum + store.current, 0);
  return { prior, current, change: (current - prior) / prior * 100, flagged: stores.filter((store) => store.flagged).length };
}

const html = (value) => String(value).replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);
const percent = (value) => `${value < 0 ? "−" : value > 0 ? "+" : ""}${Math.abs(value).toFixed(1)}%`;
const range = (low, high) => `${percent(low)} to ${percent(high)}`;
const trace = (id, label) => `<button class="trace-link" data-trace="${id}">${html(label)}</button>`;
const status = (flag) => flag ? '<span class="pill amber">● Flagged</span>' : '<span class="pill neutral">No flag</span>';
const heading = (title, description, extra = "") => `<div class="heading"><div><h1>${title}</h1><p>${description}</p></div>${extra}</div>`;

function scan() {
  const overall = totals(sales);
  return `${heading("Store performance overview", "In-store sales for the latest four weeks vs. the same weeks last year.", `<span class="week">As of ${preview.asOf}</span>`)}
    <section aria-labelledby="overall-heading">
      <h2 class="section-heading" id="overall-heading">Overall performance</h2>
      <div class="summary">
        <article><span>Current sales</span><strong>${money.format(overall.current)}</strong><small>Last year · ${money.format(overall.prior)}</small></article>
        <article><span>Year-over-year change</span><strong class="${overall.change < 0 ? "negative" : "teal-text"}">${percent(overall.change)}</strong><small>Based on total sales</small></article>
        <article><span>Flagged stores</span><strong class="amber-text">${overall.flagged} of ${sales.length}</strong><small>Change greater than ${threshold}% in either direction</small></article>
      </div>
    </section>
    <section aria-labelledby="areas-heading">
      <h2 class="section-heading" id="areas-heading">Area performance</h2>
      <div class="area-summary">${areas.map((area) => {
        const group = sales.filter((store) => store.area === area);
        const total = totals(group);
        return `<article><div><h3>${area}</h3><small>${money.format(total.current)} vs. ${money.format(total.prior)} last year</small></div>
          <div class="area-change"><strong class="${total.change < 0 ? "negative" : "teal-text"}">${percent(total.change)}</strong><small>${total.flagged} of ${group.length} stores flagged</small></div></article>`;
      }).join("")}</div>
    </section>
    <section class="panel scan-panel">
      <div class="panel-heading"><div><h2>Store performance</h2><p>Source · ${preview.scanSource}</p></div><label class="search"><span aria-hidden="true">⌕</span><input id="search" placeholder="Search stores" aria-label="Search stores" value="${html(state.query)}"></label></div>
      <div class="filters" aria-label="Filter by flag status">
        ${[["all", "All stores"], ["flagged", "Flagged"], ["clear", "No flag"]].map(([id, label]) => `<button data-filter="${id}" aria-pressed="${state.filter === id}">${label}</button>`).join("")}
        <select id="area-filter" aria-label="Filter by area"><option value="all">All areas</option>${areas.map((area) => `<option${state.area === area ? " selected" : ""}>${area}</option>`).join("")}</select>
      </div>
      <div class="table-scroll"><table><thead><tr><th>Store</th><th>Area</th><th>Current sales</th><th>Last year</th><th>YoY change</th><th>Status</th></tr></thead><tbody id="store-rows"></tbody></table></div>
      <div class="table-footer" id="table-count" aria-live="polite"></div>
    </section>`;
}

function renderRows() {
  const rows = sales.filter(({ id, area, flagged }) =>
    `${id} ${area}`.toLowerCase().includes(state.query.toLowerCase().trim()) &&
    (state.area === "all" || state.area === area) &&
    (state.filter === "all" || flagged === (state.filter === "flagged")));
  document.querySelector("#store-rows").innerHTML = rows.map(({ id, area, current, prior, change, flagged }) =>
    `<tr><td><span class="store-label"><span class="store-icon" aria-hidden="true">▥</span>${id}</span></td>
    <td>${area}</td><td>${money.format(current)}</td><td>${money.format(prior)}</td>
    <td><strong class="${change < 0 ? "negative" : "teal-text"}">${percent(change)}</strong></td>
    <td>${flagged ? `<button class="pill amber flag-link" data-store="${id}" aria-label="View flagged store ${id}">Flagged ↗</button>` : status(false)}</td></tr>`
  ).join("") || '<tr><td colspan="6">No stores match this search.</td></tr>';
  document.querySelector("#table-count").textContent = `Showing ${rows.length} of ${sales.length} stores`;
}

function storeOverview(store) {
  const [, area, , gap, low, high, , result] = store;
  const { prior, current, change, flagged } = sales.find(({ id }) => id === state.store);
  const content = state.store === "S05" ? `
    <div class="split">
      <section class="panel detail"><div class="detail-header"><h2>Store vs. peer median</h2>${trace("trend", "View data")}</div>
        <div class="chart-legend"><span class="legend-store">Store YoY</span><span class="legend-peer">Peer median YoY</span></div>
        <canvas id="trend" width="620" height="294" role="img" aria-label="Fixture sales trend. S05 declines from W16 while the peer median remains steady."></canvas>
        <p>${trace("trend", "Estimated onset W16")} · ${trace("trend", "Rival opened W28")}</p></section>
      <section class="panel detail"><div class="detail-header"><h2>Catchment map</h2>${trace("channel", "View cells")}</div>
        <p>${trace("channel", "5 km catchment · 1 km cells")} · Schematic</p>
        <canvas id="map" width="380" height="294" role="img" aria-label="Schematic of credited online order cells, store catchment and rival location."></canvas>
        <p class="map-credit">© OpenStreetMap contributors · schematic fixture</p></section>
    </div>
    <section class="panel detail"><div class="detail-header"><h2>Data check</h2>${trace("quality", "View log")}</div><p>${trace("quality", preview.calls.quality.details.message)}</p></section>`
    : '<section class="panel detail"><h2>Store evidence</h2><p>Detailed evidence is unavailable for this store in the preview.</p></section>';
  return `${heading(`Store ${state.store}`, area, '<button class="button" data-go="scan">← Weekly scan</button>')}
    <section class="panel detail"><div class="detail-header"><h2>Year-over-year sales</h2>${status(flagged)}</div>
      <p>Latest four weeks vs. the same weeks last year</p>
      <dl><dt>Current sales</dt><dd>${trace("scan", money.format(current))}</dd><dt>Last year</dt><dd>${trace("scan", money.format(prior))}</dd>
      <dt>Change</dt><dd>${trace("scan", percent(change))}</dd></dl></section>
    <section class="panel detail store-summary"><div><h2>Holiday-aligned peer gap</h2><p>26-week investigation context · ${preview.scanSource}</p></div>
    ${trace("scan", `${percent(gap)} · ${range(low, high)}`)} ${result ? `<strong>${result}</strong>` : ""}</section>
    ${content}${result ? '<button class="button primary" data-go="causes">View investigation →</button>' : ""}`;
}

function causes(store) {
  const cards = state.store === "S05" ? preview.findings
    .map((finding) => ({ finding, verdict: preview.verdicts.find((item) => item.finding_id === finding.finding_id) }))
    .sort((a, b) => Number(b.verdict.result === "accepted") - Number(a.verdict.result === "accepted") ||
      Math.abs(b.finding.effect) / (b.finding.high - b.finding.low) - Math.abs(a.finding.effect) / (a.finding.high - a.finding.low))
    .map(({ finding, verdict }) => `<article class="panel detail">
      <div class="detail-header"><h2>${html(finding.cause)}</h2><span class="pill ${verdict.result === "accepted" ? "teal" : "amber"}">${html(verdict.result)}</span></div>
      <h3>${verdict.result === "rejected" ? `<s>${html(finding.claim)}</s>` : html(finding.claim)}</h3>
      <p>${trace(finding.call_ids[0], `${percent(finding.effect)} · ${range(finding.low, finding.high)}`)}</p>
      <div class="evidence"><div><h4>Evidence for</h4>${finding.evidence_for.map((item) => `<p>${html(item)}</p>`).join("")}</div>
      <div><h4>Evidence against</h4>${finding.evidence_against.map((item) => `<p>${html(item)}</p>`).join("")}</div></div>
      <p>${trace(verdict.call_ids[0], verdict.rule)} · ${html(verdict.reason)}</p>
    </article>`).join("") : '<section class="panel detail"><p>No finding records are available for this store in the preview.</p></section>';
  return `${heading("Cause investigation", `Store ${state.store} · ${store[7] || "Investigation unavailable"}`)}
    ${cards}${state.store === "S05" ? '<button class="button primary" data-go="next">View next step →</button>' : ""}`;
}

function nextStep() {
  const test = preview.test;
  return `${heading("Next step", `Store ${state.store} · Manager approval`)}
    ${state.store !== "S05" ? '<section class="panel detail"><p>No test proposal is available for this store.</p></section>' : `
    <section class="panel detail"><h2>Click-and-collect promotion</h2><p>${html(test.action)}</p>
      ${state.card ? '<span class="pill teal">Approved in preview</span>' : '<button class="button primary" id="approve">Approve test plan</button>'}</section>
    ${state.card ? `<section class="panel detail"><div class="detail-header"><h2>Test card</h2>${trace("test_card", "View approval record")}</div>
      <dl><dt>Treated store</dt><dd>${trace("test_card", test.treated)}</dd><dt>Matched controls</dt><dd>${trace("controls", state.card.control_ids.join(", "))}</dd>
      <dt>Metric</dt><dd>${html(test.metric)}</dd><dt>Duration</dt><dd>${trace("test_card", `${test.weeks} weeks`)}</dd></dl></section>` : ""}`}`;
}

function scorecard() {
  const outcomes = ["Correct finds", "Honest inconclusive", "Confidently wrong", "Missed", "Scan false alarms"];
  const scenarios = ["Shift to online", "Stock problem", "Competition", "Weak competition", "No planted cause", "Unknown cause"];
  const rows = (labels) => labels.map((label) => `<tr><td>${label}</td><td>—</td></tr>`).join("");
  return `${heading("Scorecard", "Review recovery across synthetic worlds and compare the judge run with its answer.")}
    <section class="panel detail"><h2>Statistics path, no language model</h2><p>Confidently-wrong bound · awaiting saved scorecard</p></section>
    <div class="split">
      <section class="panel detail"><h2>Held-out agent outcomes</h2>
        <table><thead><tr><th scope="col">Outcome</th><th scope="col">Count</th></tr></thead><tbody>${rows(outcomes)}</tbody></table></section>
      <section class="panel detail"><h2>Recovery by scenario</h2>
        <table><thead><tr><th scope="col">Scenario</th><th scope="col">Recovery</th></tr></thead><tbody>${rows(scenarios)}</tbody></table></section>
    </div>
    <section class="panel detail"><h2>Judge reveal</h2><p>A saved judge run and its scorecard output are required for the reveal.</p><button class="button" disabled>Reveal answer</button></section>`;
}

function drawTrend() {
  const { weeks, peers, store, onset, opening } = preview.calls.trend.details;
  const ctx = document.querySelector("#trend").getContext("2d");
  const x = (index) => 55 + index * 35;
  const y = (value) => 24 - value * 11.5;
  ctx.font = "14px system-ui";
  for (const value of [0, -5, -10, -15, -20]) {
    ctx.fillStyle = "#56667a";
    ctx.fillText(`${value}%`, 2, y(value) + 4);
    ctx.strokeStyle = "#e1e8ee";
    ctx.beginPath();
    ctx.moveTo(54, y(value));
    ctx.lineTo(584, y(value));
    ctx.stroke();
  }
  for (const marker of [onset, opening]) {
    const position = x(weeks.indexOf(marker));
    ctx.setLineDash([5, 5]);
    ctx.strokeStyle = "#a38045";
    ctx.beginPath();
    ctx.moveTo(position, 24);
    ctx.lineTo(position, 254);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  for (const [values, color] of [[peers, "#617c9b"], [store, "#087c70"]]) {
    ctx.strokeStyle = color;
    ctx.lineWidth = 3;
    ctx.beginPath();
    values.forEach((value, index) => index ? ctx.lineTo(x(index), y(value)) : ctx.moveTo(x(index), y(value)));
    ctx.stroke();
  }
  ctx.fillStyle = "#56667a";
  weeks.forEach((week, index) => {
    if (index % 3 === 0) ctx.fillText(week, x(index) - 14, 281);
  });
}

function drawMap() {
  const { radiusKm, cellKm, cells, competitor } = preview.calls.channel.details;
  const ctx = document.querySelector("#map").getContext("2d");
  const scale = 25;
  const centre = [190, 147];
  ctx.fillStyle = "#edf4f1";
  ctx.fillRect(0, 0, 380, 294);
  for (const [x, y, orders] of cells) {
    ctx.fillStyle = `rgba(8, 124, 112, ${orders / 125})`;
    ctx.fillRect(centre[0] + (x - 0.5) * scale, centre[1] + (y - 0.5) * scale, scale * cellKm - 1, scale * cellKm - 1);
  }
  ctx.beginPath();
  ctx.arc(...centre, radiusKm * scale, 0, Math.PI * 2);
  ctx.strokeStyle = "#087c70";
  ctx.setLineDash([6, 5]);
  ctx.stroke();
  ctx.setLineDash([]);
  for (const [x, y, label, color] of [[0, 0, "S05", "#173044"], [competitor.x, competitor.y, competitor.label, "#985315"]]) {
    const [px, py] = [centre[0] + x * scale, centre[1] + y * scale];
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(px, py, 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.font = "bold 12px system-ui";
    ctx.fillText(label, px + 10, py + 4);
  }
}

function render() {
  const active = navigation.find((button) => button.dataset.page === state.page);
  document.querySelector("#breadcrumb").textContent = active.textContent.trim().slice(1).trim();
  for (const button of navigation) {
    if (button === active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  const recorded = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kuala_Lumpur", dateStyle: "medium", timeStyle: "short",
  }).format(new Date(preview.run.started_at));
  document.querySelector("#run").textContent = `REPLAY FIXTURE · ${preview.run.run_id} · ${recorded} MYT`;
  const store = preview.stores.find(([id]) => id === state.store);
  const screens = { scan, store: storeOverview, causes, next: nextStep, score: scorecard };
  page.innerHTML = screens[state.page](store);
  if (state.page === "scan") renderRows();
  if (state.page === "store" && state.store === "S05") {
    drawTrend();
    drawMap();
  }
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  const { page: destination, store, filter, trace: callId, go } = button.dataset;
  if (destination || go || store) {
    if (store) state.store = store;
    state.page = destination || go || "store";
    render();
    window.scrollTo(0, 0);
    page.querySelector("h1").setAttribute("tabindex", "-1");
    page.querySelector("h1").focus({ preventScroll: true });
  } else if (filter) {
    state.filter = filter;
    for (const option of page.querySelectorAll("[data-filter]")) {
      option.setAttribute("aria-pressed", String(option === button));
    }
    renderRows();
  } else if (callId) {
    const entry = callId === "scan"
      ? { source: preview.scanSource, threshold, sales: sales.find(({ id }) => id === state.store),
          peerComparison: preview.stores.find(([id]) => id === state.store) }
      : callId === "test_card" ? state.card : preview.calls[callId];
    const output = document.createElement("pre");
    output.textContent = JSON.stringify(entry, null, 2);
    document.querySelector("#trace-content").replaceChildren(output);
    dialog.showModal();
  } else if (button.id === "approve") {
    state.card = { type: "test_card", run_id: preview.run.run_id, ...preview.test,
      control_ids: preview.calls.controls.details.control_ids, approved_at: new Date().toISOString() };
    render();
    page.querySelector('[data-trace="test_card"]').focus();
  }
});

page.addEventListener("input", (event) => {
  if (event.target.id === "search") {
    state.query = event.target.value;
    renderRows();
  }
});

page.addEventListener("change", (event) => {
  if (event.target.id === "area-filter") {
    state.area = event.target.value;
    renderRows();
  }
});

render();
