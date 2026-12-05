const page = document.querySelector("#page");
const dialog = document.querySelector("#trace");
const navigation = [...document.querySelectorAll("[data-page]")];
const state = { page: "scan", store: "S05", filter: "all", area: "all", query: "" };
const generated = typeof generatedSales !== "undefined" ? generatedSales : null;
const threshold = generated?.threshold ?? 5;
const source = generated?.source ?? preview.scanSource;
const asOf = generated?.asOf ?? preview.asOf;
const windowLabel = generated ? `latest ${generated.windowWeeks} weeks` : "latest four weeks";
const calendar = typeof calendarData !== "undefined" ? calendarData : { events: [] };
const calendarEvents = calendar.events ?? [];
const eventYears = [...new Set(calendarEvents.flatMap(({ start_date, end_date }) => {
  const first = Number(start_date.slice(0, 4));
  const last = Number(end_date.slice(0, 4));
  return Array.from({ length: last - first + 1 }, (_, offset) => String(first + offset));
}))].sort().reverse();
let calendarYear = eventYears.includes(asOf.slice(0, 4)) ? asOf.slice(0, 4) : eventYears[0];
const eventDate = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const openingDate = (opened) => opened ? eventDate.format(new Date(opened)) : "Unavailable";
const money = new Intl.NumberFormat("en-MY", { style: "currency", currency: "MYR", maximumFractionDigits: generated ? 2 : 0 });
// Approximate preview coordinates, indexed by store ID from S01 through S20.
const fixtureLocations = [
  [3.156, 101.712], [3.075, 101.605], [3.110, 101.681], [3.045, 101.684],
  [3.193, 101.618], [3.151, 101.685], [3.018, 101.665], [3.130, 101.725],
  [3.057, 101.770], [3.178, 101.691], [3.115, 101.587], [3.173, 101.739],
  [3.091, 101.755], [3.121, 101.654], [3.214, 101.664], [3.181, 101.654],
  [3.021, 101.726], [3.137, 101.695], [3.084, 101.652], [3.200, 101.724],
];
const fixtureFormats = [
  ["L", "major mall"], ["L", "major mall"], ["L", "major mall"], ["M", "tier 2 mall"],
  ["M", "tier 2 mall"], ["M", "tier 2 mall"], ["S", "tier 3 mall"], ["M", "tier 2 mall"],
  ["S", "tier 3 mall"], ["S", "tier 3 mall"], ["L", "major mall"], ["L", "major mall"],
  ["L", "major mall"], ["L", "major mall"], ["M", "tier 2 mall"], ["M", "tier 2 mall"],
  ["M", "tier 2 mall"], ["S", "tier 3 mall"], ["S", "tier 3 mall"], ["M", "tier 2 mall"],
];
// Opening dates for the preview stores from the generator's store master.
const fixtureOpeningDates = [
  "2023-01-14", "2023-01-28", "2023-02-11", "2023-02-25", "2023-03-11",
  "2023-03-25", "2023-04-08", "2023-04-22", "2023-05-06", "2023-05-20",
  "2023-02-18", "2023-03-04", "2023-04-15", "2023-05-13", "2023-06-03",
  "2023-06-17", "2023-07-01", "2023-07-15", "2023-07-29", "2023-08-12",
];
const formatIcons = new Map([
  ["major mall", { shape: "square", label: "Major mall" }],
  ["tier 2 mall", { shape: "diamond", label: "Tier 2 mall" }],
  ["tier 3 mall", { shape: "triangle", label: "Tier 3 mall" }],
  ["retail park", { shape: "hexagon", label: "Retail park" }],
  ["standalone", { shape: "circle", label: "Standalone" }],
]);
const sales = generated?.stores ?? preview.stores.map(([id, area, change], index) => {
  const prior = preview.priorYearSales[index];
  const current = Math.round(prior * (1 + change / 100));
  const storeIndex = Number(id.slice(1)) - 1;
  const [lat, lon] = fixtureLocations[storeIndex] ?? [];
  const [size_band, store_format] = fixtureFormats[storeIndex] ?? [];
  return { id, name: `Store ${id.slice(1)}`, area, prior, current, lat, lon, size_band, store_format,
    opened: fixtureOpeningDates[storeIndex],
    change: (current - prior) / prior * 100,
    flagged: Math.abs(current - prior) * 100 > prior * threshold };
});
const areas = [...new Set(sales.map(({ area }) => area))];
if (!sales.some(({ id }) => id === state.store)) state.store = sales[0].id;
let mapResize;

function totals(stores) {
  const prior = stores.reduce((sum, store) => sum + store.prior, 0);
  const current = stores.reduce((sum, store) => sum + store.current, 0);
  return { prior, current, change: (current - prior) / prior * 100, flagged: stores.filter((store) => store.flagged).length };
}

const overall = totals(sales);
const overallWeeks = generated ? generated.weeks : [
  { week: 41, current: Math.round(overall.current * 0.24), prior: Math.round(overall.prior * 0.23) },
  { week: 42, current: Math.round(overall.current * 0.26), prior: Math.round(overall.prior * 0.25) },
  { week: 43, current: Math.round(overall.current * 0.25), prior: Math.round(overall.prior * 0.27) },
];
if (!generated) {
  overallWeeks.push({
    week: 44,
    current: overall.current - overallWeeks.reduce((sum, row) => sum + row.current, 0),
    prior: overall.prior - overallWeeks.reduce((sum, row) => sum + row.prior, 0),
  });
}

const html = (value) => String(value).replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);
const percent = (value) => `${value < 0 ? "−" : value > 0 ? "+" : ""}${Math.abs(value).toFixed(1)}%`;
const range = (low, high) => `${percent(low)} to ${percent(high)}`;
const trace = (id, label) => `<button class="trace-link" data-trace="${id}">${html(label)}</button>`;
const status = (flag) => flag ? '<span class="pill amber">● Flagged</span>' : '<span class="pill neutral">No flag</span>';
const heading = (title, description, extra = "") => `<div class="heading"><div><h1>${title}</h1><p>${description}</p></div>${extra}</div>`;

function storeLocations() {
  const located = sales.filter(({ lat, lon }) => Number.isFinite(lat) && Number.isFinite(lon));
  const missing = sales.length - located.length;
  const west = Math.min(...located.map(({ lon }) => lon));
  const east = Math.max(...located.map(({ lon }) => lon));
  const south = Math.min(...located.map(({ lat }) => lat));
  const north = Math.max(...located.map(({ lat }) => lat));
  const position = (value, min, max) => max === min ? 50 : 12 + (value - min) / (max - min) * 76;
  const displayedFormats = new Map();
  const markers = located.map(({ id, name, size_band, store_format, opened, lat, lon, flagged, change }) => {
    const format = formatIcons.get(store_format?.trim().toLowerCase()) ??
      { shape: "unknown", label: store_format || "Format unavailable" };
    displayedFormats.set(format.shape, format.shape === "unknown" ? "Other or unavailable" : format.label);
    const size = size_band || "Unavailable";
    const yoy = percent(change);
    const openedLabel = openingDate(opened);
    const label = `${name || id}, size band ${size}, ${format.label}, opened ${openedLabel}, YoY change ${yoy}, ${flagged ? "flagged" : "no flag"}`;
    const x = position(lon, west, east);
    const y = 100 - position(lat, south, north);
    const alignment = x < 30 ? " tooltip-start" : x > 70 ? " tooltip-end" : "";
    const marker = flagged ? "button" : "span";
    return `<${marker} class="store-marker${flagged ? " flagged" : ""}${alignment}${y < 35 ? " tooltip-below" : ""}" ${flagged
      ? `type="button" data-store="${html(id)}"`
      : 'role="img" tabindex="0"'} aria-label="${html(label)}"
      data-lat="${lat}" data-lon="${lon}" style="--x:${x}%;--y:${y}%">
      <span class="map-icon icon-${format.shape}" aria-hidden="true"></span>
      <span class="store-map-label" aria-hidden="true"><strong>${html(name || id)}</strong>
        <span>Size band ${html(size)} · ${html(format.label)}</span>
        <span>Opened ${openedLabel}</span>
        <span>YoY change <b>${yoy}</b></span></span></${marker}>`;
  }).join("");
  const formatLegend = [...displayedFormats].map(([shape, label]) =>
    `<span><i class="map-icon icon-${shape}" aria-hidden="true"></i> ${html(label)}</span>`).join("");
  return `<section class="panel location-panel" aria-labelledby="location-title">
    <div class="panel-heading"><div><h2 id="location-title">Store locations</h2>
    <p>Greater Kuala Lumpur · ${generated ? "Store coordinates" : "Illustrative locations"}</p></div>
    <div class="location-legend"><span><i class="legend-flagged"></i> Flagged</span><span><i></i> No flag</span></div></div>
    <div class="location-plot" aria-label="Store location map">
      <div class="map-tiles" aria-hidden="true"></div>
      <span class="map-north" aria-hidden="true">↑ N</span>${markers}
      <a class="map-attribution" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a>
    </div>
    ${formatLegend ? `<div class="location-legend format-legend" aria-label="Store format legend">${formatLegend}</div>` : ""}
    <p class="location-caption">${missing ? `${missing} ${missing === 1 ? "store has" : "stores have"} no mapped coordinates.` : "Select a red marker to open store details."}</p>
  </section>`;
}

function mountStoreMap() {
  const plot = page.querySelector(".location-plot");
  if (!plot || typeof ResizeObserver === "undefined" || !/^https?:$/.test(window.location.protocol)) return;
  const tiles = plot.querySelector(".map-tiles");
  const pins = [...plot.querySelectorAll(".store-marker")];
  const points = pins.map(({ dataset }) => project(Number(dataset.lat), Number(dataset.lon)));
  const bounds = points.length ? points : [project(3.00, 101.50), project(3.26, 101.85)];
  const minX = Math.min(...bounds.map(({ x }) => x));
  const maxX = Math.max(...bounds.map(({ x }) => x));
  const minY = Math.min(...bounds.map(({ y }) => y));
  const maxY = Math.max(...bounds.map(({ y }) => y));

  function project(latitude, longitude) {
    const limit = 85.05112878;
    const radians = Math.max(-limit, Math.min(limit, latitude)) * Math.PI / 180;
    return { x: (longitude + 180) / 360, y: (1 - Math.asinh(Math.tan(radians)) / Math.PI) / 2 };
  }

  function draw() {
    const width = plot.clientWidth;
    const height = plot.clientHeight;
    if (!width || !height) return;
    const tileSize = 256;
    const zoom = Math.max(0, Math.min(14, Math.floor(Math.log2(Math.min(
      width * 0.76 / (tileSize * (maxX - minX)),
      height * 0.76 / (tileSize * (maxY - minY)),
    )))));
    const tileCount = 2 ** zoom;
    const scale = tileCount * tileSize;
    const left = (minX + maxX) * scale / 2 - width / 2;
    const top = (minY + maxY) * scale / 2 - height / 2;
    const visible = [];
    for (let y = Math.max(0, Math.floor(top / tileSize)); y < Math.min(tileCount, Math.ceil((top + height) / tileSize)); y++) {
      for (let x = Math.floor(left / tileSize); x < Math.ceil((left + width) / tileSize); x++) {
        const column = (x % tileCount + tileCount) % tileCount;
        visible.push(`<img alt="" draggable="false" src="https://tile.openstreetmap.org/${zoom}/${column}/${y}.png"
          style="left:${x * tileSize - left}px;top:${y * tileSize - top}px">`);
      }
    }
    tiles.innerHTML = visible.join("");
    for (const image of tiles.querySelectorAll("img")) {
      image.addEventListener("error", () => { image.hidden = true; }, { once: true });
    }
    points.forEach(({ x, y }, index) => {
      const pin = pins[index];
      const px = (x * scale - left) / width * 100;
      const py = (y * scale - top) / height * 100;
      pin.style.setProperty("--x", `${px}%`);
      pin.style.setProperty("--y", `${py}%`);
      pin.classList.toggle("tooltip-start", px < 30);
      pin.classList.toggle("tooltip-end", px > 70);
      pin.classList.toggle("tooltip-below", py < 35);
    });
  }

  mapResize = new ResizeObserver(draw);
  mapResize.observe(plot);
}

function overviewFindings() {
  const store = sales.find(({ id }) => id === state.store);
  return `<section class="overview-findings" aria-labelledby="overview-findings-title">
      <div class="findings-heading"><h2 id="overview-findings-title">Store findings</h2>
        <label class="sr-only" for="findings-store">Store for findings</label>
        <select id="findings-store">${sales.map(({ id, name }) =>
          `<option value="${html(id)}"${id === store.id ? " selected" : ""}>${html(name || id)}</option>`).join("")}</select>
      </div>
      ${generated ? '<section class="panel detail"><p>Findings require a reviewed run log for this world.</p></section>' :
        `<p class="findings-source">Synthetic replay fixture</p><div class="findings-cards">${findings()}</div>`}
    </section>`;
}

function areaPerformance() {
  return `<section aria-labelledby="areas-heading">
    <h2 class="section-heading" id="areas-heading">Area performance</h2>
    <div class="area-summary">${areas.map((area) => {
      const group = sales.filter((store) => store.area === area);
      const total = totals(group);
      return `<article><div><h3>${html(area)}</h3><small>${money.format(total.current)} vs. ${money.format(total.prior)} last year</small></div>
        <div class="area-change"><strong class="${total.change < 0 ? "negative" : "teal-text"}">${percent(total.change)}</strong><small>${total.flagged} of ${group.length} stores flagged</small></div></article>`;
    }).join("")}</div>
  </section>`;
}

function overallTrend() {
  return `<section class="panel detail overall-trend" aria-labelledby="overall-trend-title">
    <h3 id="overall-trend-title">Weekly in-store sales</h3>
    ${generated ? "" : "<p>Illustrative weekly breakdown of the fixture totals.</p>"}
    <div class="chart-legend"><span class="legend-store">Current period</span><span class="legend-peer">Same weeks last year</span></div>
    <div class="overall-chart-scroll"><canvas id="overall-trend" width="960" height="250" role="img"
      aria-label="Weekly in-store sales in ringgit, comparing the current period with the same weeks last year."></canvas></div>
    <details><summary>Weekly sales values</summary>
      <table><thead><tr><th scope="col">ISO week</th><th scope="col">Current sales</th><th scope="col">Last year</th></tr></thead>
      <tbody>${overallWeeks.map(({ week, current, prior }) =>
        `<tr><th scope="row">W${String(week).padStart(2, "0")}</th><td>${money.format(current)}</td><td>${money.format(prior)}</td></tr>`).join("")}</tbody></table>
    </details>
  </section>`;
}

function scan() {
  return `${heading("Store performance overview", `In-store sales for the ${windowLabel} vs. the same weeks last year.`, `<span class="week">As of ${html(asOf)}</span>`)}
    <div class="map-context-layout">${storeLocations()}<div class="overview-sidebar">${calendarPanel()}${areaPerformance()}</div></div>
    <section aria-labelledby="overall-heading">
      <h2 class="section-heading" id="overall-heading">Overall performance</h2>
      <div class="summary">
        <article><span>Current sales</span><strong>${money.format(overall.current)}</strong><small>Last year · ${money.format(overall.prior)}</small></article>
        <article><span>Year-over-year change</span><strong class="${overall.change < 0 ? "negative" : "teal-text"}">${percent(overall.change)}</strong><small>Based on total sales</small></article>
        <article><span>Flagged stores</span><strong class="amber-text">${overall.flagged} of ${sales.length}</strong><small>Change greater than ${threshold}% in either direction</small></article>
      </div>
      ${overallTrend()}
    </section>
    ${overviewFindings()}
    <section class="panel scan-panel">
      <div class="panel-heading"><div><h2>Store performance</h2><p>Source · ${html(source)}</p></div><label class="search"><span aria-hidden="true">⌕</span><input id="search" placeholder="Search stores" aria-label="Search stores" value="${html(state.query)}"></label></div>
      <div class="filters" aria-label="Filter by flag status">
        ${[["all", "All stores"], ["flagged", "Flagged"], ["clear", "No flag"]].map(([id, label]) => `<button data-filter="${id}" aria-pressed="${state.filter === id}">${label}</button>`).join("")}
        <select id="area-filter" aria-label="Filter by area"><option value="all">All areas</option>${areas.map((area) => `<option value="${html(area)}"${state.area === area ? " selected" : ""}>${html(area)}</option>`).join("")}</select>
      </div>
      <div class="table-scroll"><table><thead><tr><th>Store</th><th>Area</th><th>Opening date</th><th>Current sales</th><th>Last year</th><th>YoY change</th><th>Status</th></tr></thead><tbody id="store-rows"></tbody></table></div>
      <div class="table-footer" id="table-count" aria-live="polite"></div>
    </section>`;
}

function renderRows() {
  const rows = sales.filter(({ id, area, flagged }) =>
    `${id} ${area}`.toLowerCase().includes(state.query.toLowerCase().trim()) &&
    (state.area === "all" || state.area === area) &&
    (state.filter === "all" || flagged === (state.filter === "flagged")));
  document.querySelector("#store-rows").innerHTML = rows.map(({ id, area, opened, current, prior, change, flagged }) =>
    `<tr><td><span class="store-label"><span class="store-icon" aria-hidden="true">▥</span>${html(id)}</span></td>
    <td>${html(area)}</td><td class="opening-date">${opened ? openingDate(opened) : "—"}</td><td>${money.format(current)}</td><td>${money.format(prior)}</td>
    <td><strong class="${change < 0 ? "negative" : "teal-text"}">${percent(change)}</strong></td>
    <td>${flagged ? `<button class="pill amber flag-link" data-store="${html(id)}" aria-label="View flagged store ${html(id)}">Flagged ↗</button>` : status(false)}</td></tr>`
  ).join("") || '<tr><td colspan="7">No stores match this search.</td></tr>';
  document.querySelector("#table-count").textContent = `Showing ${rows.length} of ${sales.length} stores`;
}

function storeOverview() {
  const { id, area, opened, prior, current, change, flagged, weeks } = sales.find(({ id }) => id === state.store);
  const overview = `${heading(`Store ${html(id.startsWith("S") ? id.slice(1) : id)}`, html(area), '<button class="button" data-go="scan">← Performance overview</button>')}
    <section class="panel detail"><div class="detail-header"><h2>Year-over-year sales</h2>${status(flagged)}</div>
      <p>Same ISO weeks · as of ${html(asOf)}</p>
      <dl><dt>Opening date</dt><dd>${openingDate(opened)}</dd>
      <dt>Current sales</dt><dd>${trace("scan", money.format(current))}</dd><dt>Last year</dt><dd>${trace("scan", money.format(prior))}</dd>
      <dt>Change</dt><dd>${trace("scan", percent(change))}</dd></dl></section>`;
  if (generated) {
    return `${overview}
      <section class="panel detail"><h2>Weekly sales comparison</h2><p>Source · ${html(source)}</p>
      <table><thead><tr><th scope="col">ISO week</th><th scope="col">Current sales</th><th scope="col">Last year</th></tr></thead>
      <tbody>${weeks.map(({ week, current, prior }) => `<tr><th scope="row">W${String(week).padStart(2, "0")}</th>
        <td>${trace("scan", money.format(current))}</td><td>${trace("scan", money.format(prior))}</td></tr>`).join("")}</tbody></table></section>
      <section class="panel detail"><h2>Findings</h2><p>Investigation findings require a run log for this world.</p></section>`;
  }
  const [, , , gap, low, high, , result] = preview.stores.find(([storeId]) => storeId === id);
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
    </div>`
    : "";
  return `${overview}
    <section class="panel detail store-summary"><div><h2>Holiday-aligned peer gap</h2><p>26-week investigation context · ${preview.scanSource}</p></div>
    ${trace("scan", `${percent(gap)} · ${range(low, high)}`)} ${result ? `<strong>${result}</strong>` : ""}</section>
    <div class="split investigation">
      <section aria-labelledby="findings-title"><h2 class="section-heading" id="findings-title">Findings</h2>${findings()}</section>
      ${investigationTimeline()}
    </div>
    ${content}`;
}

function findings() {
  if (state.store === "S06") {
    return '<section class="panel detail"><h3>Deepavali timing affects the comparison</h3><p>The four-week sales change triggered a flag. The holiday-aligned peer comparison found no gap.</p></section>';
  }
  return state.store === "S05" ? preview.findings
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
}

function investigationTimeline() {
  if (state.store !== "S05") return "";
  const { onset, opening } = preview.calls.trend.details;
  return `<section class="panel detail"><h2>Investigation timeline</h2>
    <dl class="events"><dt>${trace("trend", onset)}</dt><dd>Estimated start of the decline</dd>
    <dt>${trace("event", opening)}</dt><dd>Rival opening</dd>
    <dt>Data check</dt><dd>${trace("quality", preview.calls.quality.details.message)}</dd></dl></section>`;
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

function calendarPanel() {
  return `<section class="panel calendar-panel" aria-labelledby="calendar-list-title">
    <div class="panel-heading">
      <h2 id="calendar-list-title">Calendar events</h2>
      ${calendarEvents.length ? `<label class="calendar-year">Year <select id="calendar-year">${eventYears.map((year) =>
        `<option${year === calendarYear ? " selected" : ""}>${year}</option>`).join("")}</select></label>` : ""}
    </div>
    ${calendarEvents.length ? `<div class="calendar-scroll" tabindex="0" role="region" aria-label="Calendar event list">
      <table class="calendar-table"><thead><tr><th scope="col">Dates</th><th scope="col">Event</th></tr></thead><tbody id="event-rows"></tbody></table>
    </div>` : `<p class="calendar-empty">${html(calendar.error ||
      (calendar.source ? "The calendar source contains no events." : "Open the dashboard through Streamlit to load calendar events."))}</p>`}
  </section>`;
}

function renderEvents() {
  const rows = calendarEvents.filter(({ start_date, end_date }) =>
    start_date <= `${calendarYear}-12-31` && end_date >= `${calendarYear}-01-01`);
  document.querySelector("#event-rows").innerHTML = rows.map(({ start_date, end_date, name }) => {
    const dates = eventDate.formatRange(new Date(start_date), new Date(end_date));
    return `<tr><td>${dates}</td><td>${html(name)}</td></tr>`;
  }).join("") || '<tr><td colspan="2">No events for this year.</td></tr>';
}

function drawOverallTrend() {
  const chart = document.querySelector("#overall-trend");
  const ctx = chart.getContext("2d");
  const values = overallWeeks.flatMap(({ current, prior }) => [current, prior]);
  const maxValue = Math.max(...values);
  const minValue = Math.min(...values);
  const padding = Math.max((maxValue - minValue) * 0.15, maxValue * 0.03, 1);
  const rawStep = (maxValue - minValue + padding * 2) / 4;
  const power = 10 ** Math.floor(Math.log10(rawStep));
  const step = ([1, 2, 5, 10].find((factor) => rawStep <= factor * power) ?? 10) * power;
  const low = Math.max(0, Math.floor((minValue - padding) / step) * step);
  const high = Math.ceil((maxValue + padding) / step) * step;
  const frame = { left: 95, right: chart.width - 34, top: 20, bottom: chart.height - 38 };
  const x = (index) => frame.left + (index + 0.5) * (frame.right - frame.left) / overallWeeks.length;
  const y = (value) => frame.bottom - (value - low) / (high - low) * (frame.bottom - frame.top);
  const compact = new Intl.NumberFormat("en-MY", { notation: "compact", maximumFractionDigits: 2 });

  ctx.font = "14px system-ui";
  ctx.fillStyle = "#536579";
  ctx.textBaseline = "middle";
  ctx.textAlign = "right";
  ctx.strokeStyle = "#dbe4eb";
  for (let index = 0; index <= Math.round((high - low) / step); index++) {
    const tick = low + index * step;
    const row = y(tick);
    ctx.fillText(`RM ${compact.format(tick)}`, frame.left - 10, row);
    ctx.beginPath();
    ctx.moveTo(frame.left, row);
    ctx.lineTo(frame.right, row);
    ctx.stroke();
  }
  ctx.textAlign = "center";
  overallWeeks.forEach(({ week }, index) => {
    ctx.fillText(`W${String(week).padStart(2, "0")}`, x(index), frame.bottom + 19);
  });
  for (const [key, color] of [["prior", "#617c9b"], ["current", "#086e63"]]) {
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = 3;
    ctx.setLineDash(key === "prior" ? [6, 4] : []);
    ctx.beginPath();
    overallWeeks.forEach((row, index) => index ? ctx.lineTo(x(index), y(row[key])) : ctx.moveTo(x(index), y(row[key])));
    ctx.stroke();
    ctx.setLineDash([]);
    overallWeeks.forEach((row, index) => {
      ctx.beginPath();
      ctx.arc(x(index), y(row[key]), 4, 0, Math.PI * 2);
      ctx.fill();
    });
  }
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
  mapResize?.disconnect();
  const active = navigation.find((button) => button.dataset.page === state.page);
  for (const button of navigation) {
    if (button.dataset.page === "store") button.hidden = state.page !== "store";
    if (button === active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  if (generated) {
    document.querySelector("#run").textContent = `GENERATED SALES · ${asOf}`;
  } else {
    const recorded = new Intl.DateTimeFormat("en-GB", {
      timeZone: "Asia/Kuala_Lumpur", dateStyle: "medium", timeStyle: "short",
    }).format(new Date(preview.run.started_at));
    document.querySelector("#run").textContent = `REPLAY FIXTURE · ${preview.run.run_id} · ${recorded} MYT`;
  }
  const screens = { scan, store: storeOverview, score: scorecard };
  page.innerHTML = screens[state.page]();
  if (state.page === "scan") {
    renderRows();
    if (calendarEvents.length) renderEvents();
    drawOverallTrend();
    mountStoreMap();
  }
  if (!generated && state.page === "store" && state.store === "S05") {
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
      ? { source, asOf, threshold, sales: sales.find(({ id }) => id === state.store),
          peerComparison: generated ? undefined : preview.stores.find(([id]) => id === state.store) }
      : preview.calls[callId];
    const output = document.createElement("pre");
    output.textContent = JSON.stringify(entry, null, 2);
    document.querySelector("#trace-content").replaceChildren(output);
    dialog.showModal();
  }
});

page.addEventListener("input", (event) => {
  if (event.target.id === "search") {
    state.query = event.target.value;
    renderRows();
  }
});

page.addEventListener("change", (event) => {
  if (event.target.id === "findings-store") {
    state.store = event.target.value;
    render();
    page.querySelector("#findings-store").focus();
  } else if (event.target.id === "area-filter") {
    state.area = event.target.value;
    renderRows();
  } else if (event.target.id === "calendar-year") {
    calendarYear = event.target.value;
    renderEvents();
    page.querySelector(".calendar-scroll").scrollTop = 0;
  }
});

render();
