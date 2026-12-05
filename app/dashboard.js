const page = document.querySelector("#page");
const dialog = document.querySelector("#trace");
const navigation = [...document.querySelectorAll("[data-page]")];
const state = { page: "scan", store: "S05", scope: new Set(), filter: "all", area: new Set(), format: new Set(),
  query: "", openFilter: "", reviewLanguage: "" };
const generated = typeof generatedSales !== "undefined" ? generatedSales : null;
const source = generated?.source ?? preview.scanSource;
const asOf = generated?.asOf ?? preview.asOf;
const calendar = typeof calendarData !== "undefined" ? calendarData : { events: [] };
const investigations = typeof investigationData !== "undefined" ? investigationData : { stores: {}, errors: [] };
const emailDrafts = new Map();
const calendarEvents = calendar.events ?? [];
const eventYears = [...new Set(calendarEvents.flatMap(({ start_date, end_date }) => {
  const first = Number(start_date.slice(0, 4));
  const last = Number(end_date.slice(0, 4));
  return Array.from({ length: last - first + 1 }, (_, offset) => String(first + offset));
}))].sort().reverse();
let calendarYear = eventYears.includes(asOf.slice(0, 4)) ? asOf.slice(0, 4) : eventYears[0];
const eventDate = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const openingDate = (opened) => opened ? eventDate.format(new Date(opened)) : "Unavailable";
const millions = new Intl.NumberFormat("en-MY", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function salesAmount(value) {
  if (!Number.isFinite(value)) return "—";
  const scaled = Math.abs(value) / 1_000_000;
  if (scaled > 0 && scaled < 0.005) return value < 0 ? "> −RM 0.01M" : "< RM 0.01M";
  return `${value < 0 ? "−" : ""}RM ${millions.format(scaled)}M`;
}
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
const baseSales = generated?.stores ?? preview.stores.map(([id, area, change], index) => {
  const prior = preview.priorYearSales[index];
  const current = Math.round(prior * (1 + change / 100));
  const storeIndex = Number(id.slice(1)) - 1;
  const [lat, lon] = fixtureLocations[storeIndex] ?? [];
  const [size_band, store_format] = fixtureFormats[storeIndex] ?? [];
  return { id, name: `Store ${id.slice(1)}`, area, prior, current, lat, lon, size_band, store_format,
    opened: fixtureOpeningDates[storeIndex],
    change: (current - prior) / prior * 100 };
});
const peerScan = investigations.peer_scan;
const peerRows = peerScan?.details?.stores;
const peerFlags = new Map(Array.isArray(peerRows) ? peerRows.map((row) => [row?.store_id, row]) : []);
const hasPeerScan = Boolean(peerScan && peerScan.fixture === !generated &&
  peerFlags.size === baseSales.length && peerRows.length === baseSales.length &&
  baseSales.every(({ id }) => typeof peerFlags.get(id)?.flagged === "boolean"));
const areas = [...new Set(baseSales.map(({ area }) => area))];
const storeFormat = ({ store_format }) => store_format?.trim().toLowerCase() || "unavailable";
const formatLabel = (format) => formatIcons.get(format)?.label ?? (format === "unavailable" ? "Unspecified" : format);
const storeFormats = [...new Set(baseSales.map(storeFormat))].sort();
if (!baseSales.some(({ id }) => id === state.store)) state.store = baseSales[0].id;
let mapResize;
let trendResize;
const addDays = (day, days) => new Date(Date.parse(day) + days * 86400000).toISOString().slice(0, 10);
const [reportYear, reportWeek] = asOf.split("-W").map(Number);
const january4 = `${reportYear}-01-04`;
const reportMonday = addDays(january4, (reportWeek - 1) * 7 - (new Date(january4).getUTCDay() + 6) % 7);
const defaultEnding = addDays(reportMonday, 6);
const weeklyDates = Array.from({ length: generated?.windowWeeks ?? 4 },
  (_, index) => addDays(reportMonday, (index - ((generated?.windowWeeks ?? 4) - 1)) * 7));
const datePeriods = generated?.periods?.length ? generated.periods : [{ ending: defaultEnding, recent: weeklyDates }];
const availableWeeks = [...new Set(datePeriods.flatMap(({ recent }) => recent))].sort();
const priorByWeek = new Map(datePeriods.flatMap(({ recent, prior }) =>
  recent.map((day, index) => [day, prior?.[index] ?? null])));
const reportingMonths = [...new Set(availableWeeks.map((day) => addDays(day, 6).slice(0, 7)))];
const monthEnd = (month) => {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number, 0)).toISOString().slice(0, 10);
};
let selectedMonth = reportingMonths.filter((month) => monthEnd(month) <= defaultEnding).at(-1) ??
  reportingMonths.at(-1);
const monthName = new Intl.DateTimeFormat("en-GB", { month: "long", timeZone: "UTC" });
function selectedPeriod() {
  const recent = availableWeeks.filter((day) => addDays(day, 6).startsWith(selectedMonth));
  const end = monthEnd(selectedMonth);
  return { start: `${selectedMonth}-01`, ending: end < defaultEnding ? end : defaultEnding, recent,
    prior: recent.map((day) => priorByWeek.get(day)) };
}
let period = selectedPeriod();
let sales = baseSales;
const defaultPeriod = () => period.recent.length === weeklyDates.length && period.recent[0] === weeklyDates[0];

function fixtureWeekSales(store) {
  let current = store.current;
  let prior = store.prior;
  return [[0.24, 0.23], [0.26, 0.25], [0.25, 0.27], [0, 0]].map(([nowShare, lastShare]) => {
    const row = { current: nowShare ? Math.round(store.current * nowShare) : current,
      prior: lastShare ? Math.round(store.prior * lastShare) : prior };
    current -= row.current;
    prior -= row.prior;
    return row;
  });
}

function salesForPeriod() {
  if (!generated || !defaultPeriod()) {
    return baseSales.map((store) => {
      const fixture = generated ? null : fixtureWeekSales(store);
      const recent = period.recent.map((day) => generated ? store.history[day] ?? null :
        fixture[weeklyDates.indexOf(day)].current * 100);
      const prior = period.recent.map((day, index) => generated ? store.history[period.prior[index]] ?? null :
        fixture[weeklyDates.indexOf(day)].prior * 100);
      const currentTotal = recent.reduce((sum, amount) => sum + (amount ?? 0), 0);
      const priorTotal = prior.reduce((sum, amount) => sum + (amount ?? 0), 0);
      const comparable = priorTotal > 0 && recent.every((amount) => amount !== null) &&
        prior.every((amount) => amount !== null) && (!generated || !store.opened || store.opened <= period.prior[0]);
      return {
        ...store, current: currentTotal / 100, prior: comparable ? priorTotal / 100 : null,
        change: comparable ? (currentTotal - priorTotal) / priorTotal * 100 : null,
        weeks: recent.map((amount, index) => ({
          current: (amount ?? 0) / 100, prior: comparable ? prior[index] / 100 : null,
        })),
      };
    });
  }
  return baseSales;
}

function matchesStoreFilters(store) {
  return (!state.area.size || state.area.has(store.area)) && (!state.format.size || state.format.has(storeFormat(store)));
}

function scopedSales() {
  return sales.filter((store) => matchesStoreFilters(store) && (!state.scope.size || state.scope.has(store.id)));
}

function totals(stores) {
  const comparable = stores.filter((store) => store.prior !== null);
  const prior = comparable.reduce((sum, store) => sum + store.prior, 0);
  const matchedCurrent = comparable.reduce((sum, store) => sum + store.current, 0);
  const current = stores.reduce((sum, store) => sum + store.current, 0);
  return { prior, current, change: prior ? (matchedCurrent - prior) / prior * 100 : null,
    flagged: stores.filter((store) => store.flagged).length };
}

function trendRows() {
  const scope = scopedSales();
  if (generated && scope.length === sales.length && defaultPeriod()) return generated.weeks;
  return period.recent.map((_, index) => {
      const current = scope.reduce((sum, store) => sum + store.weeks[index].current, 0);
      const previous = scope.map((store) => {
        if (!generated || scope.length < sales.length) return store.weeks[index].prior;
        const cents = store.history[period.prior[index]];
        return cents === undefined ? null : cents / 100;
      }).filter((value) => value !== null);
      return { current, prior: previous.length ? previous.reduce((sum, value) => sum + value, 0) : null };
  });
}

const html = (value) => String(value).replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);
const percent = (value) => value == null ? "—" : `${value < 0 ? "−" : value > 0 ? "+" : ""}${Math.abs(value).toFixed(1)}%`;
const range = (low, high) => `${percent(low)} to ${percent(high)}`;
const trace = (id, label) => `<button class="trace-link" data-trace="${id}">${html(label)}</button>`;
const status = (flag) => flag ? '<span class="pill amber">● Flagged</span>'
  : `<span class="pill neutral">${flag === null ? "Scan unavailable" : "No unusual gap"}</span>`;
const heading = (title, description, extra = "") => `<div class="heading"><div><h1>${title}</h1><p>${description}</p></div>${extra}</div>`;
const weekEnding = (index) => openingDate(addDays(period.recent[index], 6));
const weekOfMonth = (index) => `Week ${Math.ceil(Number(addDays(period.recent[index], 6).slice(-2)) / 7)}`;
const historicalEvidence = () => generated && !defaultPeriod();

const mapPoint = (store) => store.map_reference ?? store;
const hasMapPoint = ({ lat, lon }) => Number.isFinite(lat) && Number.isFinite(lon);
const regionPoints = baseSales.map(mapPoint).filter(hasMapPoint);

function storeLocations() {
  const mappedStores = sales.filter(matchesStoreFilters);
  const located = mappedStores.filter((store) => hasMapPoint(mapPoint(store)));
  const missing = mappedStores.length - located.length;
  const west = Math.min(...regionPoints.map(({ lon }) => lon));
  const east = Math.max(...regionPoints.map(({ lon }) => lon));
  const south = Math.min(...regionPoints.map(({ lat }) => lat));
  const north = Math.max(...regionPoints.map(({ lat }) => lat));
  const hasReferences = located.some(({ map_reference }) => map_reference);
  const position = (value, min, max) => max === min ? 50 : 12 + (value - min) / (max - min) * 76;
  const displayedFormats = new Map();
  const markers = located.map((store) => {
    const { id, name, size_band, store_format, opened, area_name, map_reference, flagged, change } = store;
    const { lat, lon } = mapPoint(store);
    const format = formatIcons.get(store_format?.trim().toLowerCase()) ??
      { shape: "unknown", label: store_format || "Format unavailable" };
    displayedFormats.set(format.shape, format.shape === "unknown" ? "Other or unavailable" : format.label);
    const size = size_band || "Unavailable";
    const yoy = percent(change);
    const openedLabel = openingDate(opened);
    const flagLabel = flagged === null ? "Peer scan unavailable" : flagged ? "Flagged by peer scan" : "No unusual gap";
    const label = `${name || id}${area_name ? `, ${area_name}` : ""}${map_reference ? ", public mall reference" : ""}, size band ${size}, ${format.label}, opened ${openedLabel}, YoY change ${yoy}, ${flagLabel}`;
    const x = position(lon, west, east);
    const y = 100 - position(lat, south, north);
    const alignment = x < 30 ? " tooltip-start" : x > 70 ? " tooltip-end" : "";
    return `<button class="store-marker${flagged ? " flagged" : flagged === null ? " unavailable" : ""}${alignment}${y < 35 ? " tooltip-below" : ""}"
      type="button" data-scope="${html(id)}" aria-pressed="${state.scope.has(id)}" aria-label="${html(label)}"
      data-lat="${lat}" data-lon="${lon}" style="--x:${x}%;--y:${y}%">
      <span class="map-icon icon-${format.shape}" aria-hidden="true"></span>
      <span class="store-map-label" aria-hidden="true"><strong>${html(name || id)}</strong>
        ${area_name ? `<span>${html(area_name)}</span>` : ""}
        ${map_reference ? "<span>Public mall reference</span>" : ""}
        <span>Size band ${html(size)} · ${html(format.label)}</span>
        <span>Opened ${openedLabel}</span>
        <span>YoY change <b>${yoy}</b></span></span></button>`;
  }).join("");
  const formatLegend = [...displayedFormats].map(([shape, label]) =>
    `<span><i class="map-icon icon-${shape}" aria-hidden="true"></i> ${html(label)}</span>`).join("");
  return `<section class="panel location-panel" aria-labelledby="location-title">
    <div class="panel-heading"><div><h2 id="location-title">Store locations</h2>
    <p>Klang Valley · ${hasReferences ? "Public mall references for synthetic stores" : generated ? "Synthetic store coordinates" : "Illustrative locations"}</p></div>
    <div class="location-legend">${hasPeerScan ? '<span><i class="legend-flagged"></i> Flagged by peer scan</span><span><i></i> No unusual gap</span>' :
      '<span><i class="legend-unavailable"></i> Peer scan unavailable</span>'}</div></div>
    <div class="location-plot" aria-label="Store location map">
      <div class="map-tiles" aria-hidden="true"></div>
      <span class="map-north" aria-hidden="true">↑ N</span>${markers}
      <a class="map-attribution" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a>
    </div>
    ${formatLegend ? `<div class="location-legend format-legend" aria-label="Store format legend">${formatLegend}</div>` : ""}
    <p class="location-caption">${missing ? `${missing} ${missing === 1 ? "store has" : "stores have"} no mapped coordinates. ` : ""}Select a marker to filter the overview.</p>
  </section>`;
}

function mountStoreMap() {
  const plot = page.querySelector(".location-plot");
  const webPage = /^https?:$/.test(window.location.protocol) ||
    (document.URL === "about:srcdoc" && /^https?:\/\//.test(document.referrer));
  if (!plot || typeof ResizeObserver === "undefined" || !webPage) return;
  const tiles = plot.querySelector(".map-tiles");
  const pins = [...plot.querySelectorAll(".store-marker")];
  const points = pins.map(({ dataset }) => project(Number(dataset.lat), Number(dataset.lon)));
  const bounds = regionPoints.map(({ lat, lon }) => project(lat, lon));
  if (!bounds.length) return;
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
  const scope = scopedSales();
  const store = scope.length === 1 ? scope[0] : null;
  return `<div class="findings-action-layout"><section aria-labelledby="overview-findings-title">
      <h2 class="section-heading" id="overview-findings-title">Store findings</h2>
      ${!store ? '<section class="panel detail"><p>Select one store to see its findings.</p></section>' :
        reviewedFindings(store, true)}
    </section>${nextActionEmail(store)}</div>`;
}

function nextActionEmail(store) {
  const run = store && investigations.stores[store.id];
  if (!run) {
    return '<section aria-labelledby="next-action-title"><h2 class="section-heading" id="next-action-title">Next action</h2><div class="panel detail"><p>Select a store with a reviewed finding to draft an email.</p></div></section>';
  }
  const name = store.name || store.id;
  const key = `${store.id}/${run.run_id}`;
  const draft = emailDrafts.get(key) ?? {
    recipient: "",
    subject: `${run.fixture ? "[Fixture example] " : ""}Next action for ${name}`,
    body: [
      "Hi,",
      "",
      ...(run.fixture ? ["This is a fixture example, separate from the current sales data.", ""] : []),
      `The reviewed finding for ${name} is: ${run.title}.`,
      run.summary,
      "",
      `Please ${run.next_step.charAt(0).toLowerCase() + run.next_step.slice(1)}`,
      "Please reply with an update when you have reviewed the next step.",
    ].join("\n"),
  };
  return `<section aria-labelledby="next-action-title"><h2 class="section-heading" id="next-action-title">Next action</h2>
    <div class="panel detail">
      <form id="next-action-email" data-draft-key="${html(key)}">
        <label>Recipient <input type="email" name="recipient" value="${html(draft.recipient)}" placeholder="name@example.com" autocomplete="email" required></label>
        <label>Subject <input name="subject" value="${html(draft.subject)}" required></label>
        <label>Message <textarea name="body" rows="7" required>${html(draft.body)}</textarea></label>
        <button class="button primary" type="submit">Open email draft</button>
      </form>
    </div></section>`;
}

function reviewedFindings(store, linkToEvidence = false) {
  const run = investigations.stores[store.id];
  const evidence = linkToEvidence
    ? `<button class="button" data-store="${html(store.id)}">View store evidence</button>` : "";
  if (!run) {
    if (!generated && typeof investigationData === "undefined") {
      return `<details class="panel detail"><summary>Preview example</summary>${findings()}</details>${evidence}`;
    }
    return `<section class="panel detail"><h3>No reviewed finding yet</h3>
      <p>Open the store evidence to see its sales, stockouts, competition and reviews.</p>
      ${investigations.errors.length ? "<p>Some run logs could not be validated.</p>" : ""}${evidence}</section>`;
  }
  const evidenceLinks = (ids, label) => ids.map((id) => {
    const tool = run.calls[id].tool.replaceAll("_", " ");
    return `<button class="trace-link" data-evidence-store="${html(store.id)}"
      data-evidence-call="${html(id)}">${html(label)} · ${html(tool)}</button>`;
  }).join("");
  const verdicts = run.verdicts.map(({ cause, result, reason, rule, finding_call_ids, call_ids }) =>
    `<li><strong>${html(cause)} · ${html(result)}</strong><p>${html(reason)}</p><small>${html(rule)}</small>
      <p>${evidenceLinks(finding_call_ids, "Finding evidence")} ${evidenceLinks(call_ids, "Reviewer evidence")}</p></li>`).join("");
  return `<section class="panel detail reviewed-finding">
    <div class="detail-header"><h3>${html(run.title)}</h3>
      <span class="pill neutral">${run.fixture ? "Fixture replay" : "Recorded investigation"}</span></div>
    <p>${html(run.summary)}</p>
    ${linkToEvidence ? "" : `<div class="finding-next"><strong>What to do next</strong><p>${html(run.next_step)}</p></div>`}
    <p class="finding-meta">${run.fixture ? "Separate from the selected sales data." :
      `Reviewed run started ${openingDate(run.date)} · Independent of the selected sales period.`}</p>
    ${verdicts ? `<details><summary>Reviewer decisions</summary><ul class="reviews-list">${verdicts}</ul></details>` : ""}
    ${evidence}
  </section>`;
}

function areaPerformance() {
  return `<section aria-labelledby="areas-heading">
    <h2 class="section-heading" id="areas-heading">Area performance</h2>
    <div class="area-summary">${areas.filter((area) => !state.area.size || state.area.has(area)).map((area) => {
      const group = sales.filter((store) => store.area === area && matchesStoreFilters(store));
      const total = totals(group);
      return `<article><div><h3>${html(area)}</h3><small>${salesAmount(total.current)} current sales</small></div>
        <div class="area-change"><strong class="${total.change < 0 ? "negative" : "teal-text"}">${percent(total.change)}</strong>${hasPeerScan ? `<small>${total.flagged} of ${group.length} flagged by peer scan</small>` : ""}</div></article>`;
    }).join("")}</div>
  </section>`;
}

function overallTrend() {
  const rows = trendRows();
  return `<section class="panel detail overall-trend" aria-labelledby="overall-trend-title">
    <h3 id="overall-trend-title">Weekly in-store sales</h3>
    ${generated ? "" : "<p>Illustrative weekly breakdown of the fixture totals.</p>"}
    <div class="chart-legend"><span class="legend-store">Current period</span><span class="legend-peer">Same weeks last year</span></div>
    <div class="overall-chart-scroll"><canvas id="overall-trend" width="960" height="250" role="img"
      aria-label="Weekly in-store sales in ringgit, comparing the current period with the same weeks last year."></canvas></div>
    <details><summary>Weekly sales values</summary>
      <table><thead><tr><th scope="col">Week of month</th><th scope="col">Current sales</th><th scope="col">Last year</th></tr></thead>
      <tbody>${rows.map(({ current, prior }, index) =>
        `<tr><th scope="row">${weekOfMonth(index)}</th><td>${salesAmount(current)}</td><td>${prior === null ? "—" : salesAmount(prior)}</td></tr>`).join("")}</tbody></table>
    </details>
  </section>`;
}

function multiSelect(name, label, options, selected) {
  return `<details class="store-multiselect"${state.openFilter === name ? " open" : ""}>
    <summary id="performance-${name}">${label} · ${selected.size ? `${selected.size} selected` : "All"}</summary>
    <div class="store-options"><button class="button" data-clear-filter="${name}">Clear selection</button>
    ${options.map(([value, text]) => `<label><input type="checkbox" data-filter-group="${name}" value="${html(value)}"${selected.has(value) ? " checked" : ""}> ${html(text)}</label>`).join("")}</div>
  </details>`;
}

function overviewFilters() {
  const year = selectedMonth.slice(0, 4);
  const month = selectedMonth.slice(5);
  const years = [...new Set(reportingMonths.map((period) => period.slice(0, 4)))].reverse();
  const months = reportingMonths.filter((period) => period.startsWith(year)).map((period) => period.slice(5));
  return `<div class="overview-filters">
    <label>Month <select id="performance-month">${months.map((value) =>
      `<option value="${value}"${value === month ? " selected" : ""}>${monthName.format(new Date(`${year}-${value}-01`))}</option>`).join("")}</select></label>
    <label>Year <select id="performance-year">${years.map((value) =>
      `<option${value === year ? " selected" : ""}>${value}</option>`).join("")}</select></label>
    ${multiSelect("store", "Stores", baseSales.map(({ id, name }) => [id, name || id]), state.scope)}
    ${multiSelect("format", "Store format", storeFormats.map((format) => [format, formatLabel(format)]), state.format)}
    ${multiSelect("area", "Area", areas.map((area) => [area, area]), state.area)}
  </div>`;
}

function scan() {
  const scope = scopedSales();
  const overall = totals(scope);
  const single = scope.length === 1 ? scope[0] : null;
  const window = period.recent.length === 1 ? "selected week" : "selected weeks";
  return `${heading("Store performance overview", `In-store sales for the ${window} vs. the same weeks last year.`)}
    ${overviewFilters()}
    <div class="map-context-layout">${storeLocations()}<div class="overview-sidebar">${calendarPanel()}${areaPerformance()}</div></div>
    <section aria-labelledby="overall-heading">
      <h2 class="section-heading" id="overall-heading">${single ? `${html(single.name || single.id)} performance` : "Overall performance"}</h2>
      <div class="summary">
        <article><span>Current sales</span><strong>${salesAmount(overall.current)}</strong><small>${scope.length === 1 ? "Selected store" : `${scope.length} stores`}</small></article>
        <article><span>Year-over-year change</span><strong class="${overall.change < 0 ? "negative" : "teal-text"}">${percent(overall.change)}</strong><small>Same stores open in both periods</small></article>
        <article><span>${single ? "Investigation status" : "Stores needing attention"}</span>
          <strong class="amber-text">${hasPeerScan ? single ? single.flagged ? "Flagged" : "No unusual gap" : `${overall.flagged} of ${scope.length}` : "Unavailable"}</strong>
          <small>${hasPeerScan ? trace("peer-scan", `${peerScan.fixture ? "Fixture peer scan" : "Recorded peer scan"} · through ${peerScan.window?.end ?? "latest available week"}`) : "No matching recorded peer scan for this dataset"}</small></article>
      </div>
      <div class="sales-overview-layout">${overallTrend()}${storePerformanceTable()}</div>
    </section>
    ${overviewFindings()}`;
}

function storePerformanceTable() {
  return `<section class="panel scan-panel">
      <div class="panel-heading"><h2>Store performance</h2><label class="search"><span aria-hidden="true">⌕</span><input id="search" placeholder="Search stores" aria-label="Search stores" value="${html(state.query)}"></label></div>
      <div class="filters" aria-label="Filter by flag status">
        ${(hasPeerScan ? [["all", "All stores"], ["flagged", "Flagged"], ["clear", "No unusual gap"]] : [["all", "All stores"]]).map(([id, label]) => `<button data-filter="${id}" aria-pressed="${state.filter === id}">${label}</button>`).join("")}
      </div>
      <div class="table-scroll"><table><thead><tr><th>Store name</th><th>Store format</th><th>Area</th><th>Opening date</th><th>YoY change</th>${hasPeerScan ? "<th>Peer gap</th>" : ""}<th>Peer scan status</th></tr></thead><tbody id="store-rows"></tbody></table></div>
      <div class="table-footer" id="table-count" aria-live="polite"></div>
    </section>`;
}

function renderRows() {
  const scope = scopedSales();
  const rows = scope.filter(({ id, name, area, flagged }) =>
    `${id} ${name} ${area}`.toLowerCase().includes(state.query.toLowerCase().trim()) &&
    (state.filter === "all" || flagged === (state.filter === "flagged")));
  document.querySelector("#store-rows").innerHTML = rows.map(({ id, name, area, area_name, opened, change, flagged, store_format }) =>
    `<tr><td><button class="store-label store-details-link" data-store="${html(id)}"><span class="store-icon" aria-hidden="true">▥</span>${html(name || id)}</button></td>
    <td>${html(formatLabel(storeFormat({ store_format })))}</td><td>${html(area)}${area_name ? `<small>${html(area_name)}</small>` : ""}</td>
    <td class="opening-date">${opened ? openingDate(opened) : "—"}</td>
    <td><strong class="${change < 0 ? "negative" : "teal-text"}">${percent(change)}</strong></td>
    ${hasPeerScan ? `<td>${peerGap(id)}</td>` : ""}
    <td>${flagged ? `<button class="pill amber flag-link" data-store="${html(id)}" aria-label="View flagged store ${html(id)}">Flagged ↗</button>` : status(flagged)}</td></tr>`
  ).join("") || `<tr><td colspan="${hasPeerScan ? 7 : 6}">No stores match these filters.</td></tr>`;
  document.querySelector("#table-count").textContent = `Showing ${rows.length} of ${scope.length} stores`;
}

function customerReviews(stores) {
  if (!stores.some((store) => store.reviews)) return "";
  const reviews = stores.flatMap((store) => (store.reviews ?? []).map((review) => ({ ...review, store: store.name || store.id })))
    .filter(({ date, language }) => date >= period.start && date <= period.ending &&
      (!state.reviewLanguage || state.reviewLanguage === language));
  const lists = [["Top 5", -1], ["Lowest 5", 1]].map(([title, direction]) => {
    const ranked = [...reviews].sort((left, right) => direction * (left.rating - right.rating) ||
      right.date.localeCompare(left.date)).slice(0, 5);
    return `<div><h3>${title}</h3><ul class="reviews-list">${ranked.map(({ date, rating, language, text, store }) =>
      `<li><small>${stores.length > 1 ? `${html(store)} · ` : ""}${openingDate(date)} · ${rating}/5 · ${language === "ms" ? "Malay" : "English"}</small>
        <p lang="${html(language)}">${html(text)}</p></li>`).join("")}</ul></div>`;
  }).join("");
  return `<section class="panel detail"><div class="detail-header"><h2>Customer reviews</h2>
    <label class="review-language">Language <select id="review-language">
      <option value="">All languages</option><option value="en"${state.reviewLanguage === "en" ? " selected" : ""}>English</option>
      <option value="ms"${state.reviewLanguage === "ms" ? " selected" : ""}>Malay</option>
    </select></label></div>
    ${reviews.length ? `<div class="review-rankings">${lists}</div>` : "<p>No reviews match the selected stores, date, and language.</p>"}</section>`;
}

function storeEvidence(store) {
  const { online, competitors, stockouts, radius_km: radius } = store;
  const cells = online?.cells ?? [];
  const rivals = competitors ?? [];
  const peakOrders = Math.max(1, ...cells.map(({ orders }) => orders));
  const position = (east, north) => `--x:${50 + east / radius * 42}%;--y:${50 - north / radius * 42}%`;
  const catchment = radius ? `<section class="panel detail"><h2>Store catchment</h2>
    <p>${radius} km radius · ${online ? "Online cells assigned to the nearest eligible store" : "Nearby competitor openings"}</p>
    <div class="evidence-map" role="img" aria-label="Store catchment. Blue cells show online orders, amber points show competitors.">
      <span class="evidence-store" aria-hidden="true"></span>
      ${cells.map(({ id, east, north, orders }) => `<span class="evidence-cell" style="${position(east, north)};--strength:${0.15 + 0.65 * orders / peakOrders}" title="${html(id)} · ${orders} orders"></span>`).join("")}
      ${rivals.map(({ east, north, name }) => `<span class="evidence-rival" style="${position(east, north)}" title="${html(name)}"></span>`).join("")}
    </div>
    <p class="map-credit">© OpenStreetMap contributors · schematic catchment</p></section>` : "";
  const onlinePanel = online ? `<section class="panel detail"><h2>Catchment online sales</h2>
    <dl><dt>Current sales</dt><dd>${salesAmount(online.current_value)}</dd><dt>Orders</dt><dd>${online.current_orders.toLocaleString()}</dd>
    <dt>Last year sales</dt><dd>${store.prior === null ? "—" : salesAmount(online.prior_value)}</dd>
    <dt>Last year orders</dt><dd>${store.prior === null ? "—" : online.prior_orders.toLocaleString()}</dd></dl></section>` : "";
  const rivalPanel = competitors ? `<section class="panel detail"><h2>Nearby competitor openings</h2>
    ${rivals.length ? `<ul class="reviews-list">${rivals.map(({ name, opened, open_week, distance_km, category }) =>
      `<li><strong>${html(name)}</strong><p>${opened ? openingDate(opened) : html(open_week)} · ${distance_km.toFixed(1)} km${category ? ` · ${html(category)}` : ""}</p></li>`).join("")}</ul>` :
      "<p>No competitor openings in this catchment.</p>"}</section>` : "";
  const stockPanel = stockouts ? `<section class="panel detail"><h2>Out-of-stock days</h2>
    <table><thead><tr><th scope="col">Category</th><th scope="col">Current</th><th scope="col">Last year</th></tr></thead>
    <tbody>${stockouts.map(({ category, current, prior }) =>
      `<tr><th scope="row">${html(category)}</th><td>${current}</td><td>${store.prior === null ? "—" : prior}</td></tr>`).join("")}</tbody></table></section>` : "";
  return `${catchment ? `<div class="split">${catchment}<div>${onlinePanel}${rivalPanel}</div></div>` : ""}
    ${stockPanel}`;
}

function peerGap(id) {
  const gap = peerFlags.get(id)?.aligned_gap;
  return Number.isFinite(gap) ? percent(gap * 100) : "—";
}

function storeOverview() {
  const store = sales.find(({ id }) => id === state.store);
  const { id, area, opened, prior, current, change, flagged, weeks } = store;
  const overview = `${heading(html(store.name || id), html([area, store.area_name].filter(Boolean).join(" · ")), '<button class="button" data-go="scan">← Performance overview</button>')}
    <section class="panel detail"><div class="detail-header"><h2>Year-over-year sales</h2></div>
      <p>Reporting period ending ${openingDate(period.ending)}</p>
      <dl><dt>Opening date</dt><dd>${openingDate(opened)}</dd>
      <dt>Current sales</dt><dd>${trace("scan", salesAmount(current))}</dd><dt>Last year</dt><dd>${prior === null ? "Unavailable" : trace("scan", salesAmount(prior))}</dd>
      <dt>Change</dt><dd>${trace("scan", percent(change))}</dd></dl></section>
    ${hasPeerScan ? `<section class="panel detail"><div class="detail-header"><h2>Holiday-aligned peer scan</h2>${status(flagged)}</div>
      <p>Sales gap versus peers ${peerGap(id)} · ${trace("peer-scan", "Scan evidence")}</p></section>` : ""}`;
  if (generated) {
    return `${overview}
      <section aria-labelledby="store-findings-title"><h2 class="section-heading" id="store-findings-title">Store findings</h2>${reviewedFindings(store)}</section>
      <section class="panel detail"><h2>Weekly sales comparison</h2>
      <table><thead><tr><th scope="col">Week ending</th><th scope="col">Current sales</th><th scope="col">Last year</th></tr></thead>
      <tbody>${weeks.map(({ current, prior }, index) => `<tr><th scope="row">${weekEnding(index)}</th>
        <td>${trace("scan", salesAmount(current))}</td><td>${prior === null ? "—" : trace("scan", salesAmount(prior))}</td></tr>`).join("")}</tbody></table></section>
      ${historicalEvidence() && (store.online || store.stockouts || store.competitors) ?
        `<section class="panel detail"><p>Catchment and stockout evidence covers the reporting period ending ${openingDate(defaultEnding)}.</p></section>` : ""}
      ${storeEvidence(store)}
      ${customerReviews([store])}`;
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
    ${typeof investigationData === "undefined" ? `<section class="panel detail store-summary"><div><h2>Holiday-aligned peer gap</h2><p>26-week investigation context · ${preview.scanSource}</p></div>
    ${trace("scan", `${percent(gap)} · ${range(low, high)}`)} ${result ? `<strong>${result}</strong>` : ""}</section>` : ""}
    <div class="split investigation">
      <section aria-labelledby="findings-title"><h2 class="section-heading" id="findings-title">Store findings</h2>${reviewedFindings(store)}</section>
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
  chart.width = chart.clientWidth || chart.width;
  const ctx = chart.getContext("2d");
  const rows = trendRows();
  const values = rows.flatMap(({ current, prior }) => [current, prior]).filter((value) => value !== null);
  const maxValue = Math.max(...values);
  const minValue = Math.min(...values);
  const padding = Math.max((maxValue - minValue) * 0.15, maxValue * 0.03, 1);
  const rawStep = (maxValue - minValue + padding * 2) / 4;
  const power = 10 ** Math.floor(Math.log10(rawStep));
  const step = ([1, 2, 5, 10].find((factor) => rawStep <= factor * power) ?? 10) * power;
  const low = Math.max(0, Math.floor((minValue - padding) / step) * step);
  const high = Math.ceil((maxValue + padding) / step) * step;
  const frame = { left: chart.width < 500 ? 72 : 95, right: chart.width - 16, top: 20, bottom: chart.height - 38 };
  const x = (index) => frame.left + (index + 0.5) * (frame.right - frame.left) / rows.length;
  const y = (value) => frame.bottom - (value - low) / (high - low) * (frame.bottom - frame.top);

  ctx.font = `${chart.width < 500 ? 12 : 14}px system-ui`;
  ctx.fillStyle = "#536579";
  ctx.textBaseline = "middle";
  ctx.textAlign = "right";
  ctx.strokeStyle = "#dbe4eb";
  for (let index = 0; index <= Math.round((high - low) / step); index++) {
    const tick = low + index * step;
    const row = y(tick);
    ctx.fillText(salesAmount(tick), frame.left - 10, row);
    ctx.beginPath();
    ctx.moveTo(frame.left, row);
    ctx.lineTo(frame.right, row);
    ctx.stroke();
  }
  ctx.textAlign = "center";
  rows.forEach((_, index) => {
    ctx.fillText(weekOfMonth(index), x(index), frame.bottom + 19);
  });
  for (const [key, color] of [["prior", "#617c9b"], ["current", "#153BB2"]]) {
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = 3;
    ctx.setLineDash(key === "prior" ? [6, 4] : []);
    ctx.beginPath();
    rows.forEach((row, index) => {
      if (row[key] === null) return;
      if (index && rows[index - 1][key] !== null) ctx.lineTo(x(index), y(row[key]));
      else ctx.moveTo(x(index), y(row[key]));
    });
    ctx.stroke();
    ctx.setLineDash([]);
    rows.forEach((row, index) => {
      if (row[key] === null) return;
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
  trendResize?.disconnect();
  sales = salesForPeriod().map((store) => ({
    ...store, flagged: hasPeerScan ? peerFlags.get(store.id).flagged : null,
  }));
  const scope = scopedSales();
  if (state.page === "scan" && scope.length === 1) state.store = scope[0].id;
  const active = navigation.find((button) => button.dataset.page === state.page);
  for (const button of navigation) {
    if (button.dataset.page === "store") button.hidden = state.page !== "store";
    if (button === active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  const screens = { scan, store: storeOverview, score: scorecard };
  page.innerHTML = screens[state.page]();
  if (state.page === "scan") {
    renderRows();
    if (calendarEvents.length) renderEvents();
    drawOverallTrend();
    if (typeof ResizeObserver !== "undefined") {
      trendResize = new ResizeObserver(drawOverallTrend);
      trendResize.observe(page.querySelector(".overall-chart-scroll"));
    }
    mountStoreMap();
  }
  if (!generated && state.page === "store" && state.store === "S05") {
    drawTrend();
    drawMap();
  }
}

function updateSelection(group, value, keepMenu) {
  const selected = group === "store" ? state.scope : state[group];
  if (!value) selected.clear();
  else if (selected.has(value)) selected.delete(value);
  else selected.add(value);
  state.openFilter = keepMenu ? group : "";
  state.query = "";
  state.filter = "all";
  render();
  const focusTarget = keepMenu && value
    ? `[data-filter-group="${group}"][value="${CSS.escape(value)}"]` : `#performance-${group}`;
  page.querySelector(focusTarget)?.focus({ preventScroll: true });
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  const { page: destination, store, scope, filter, trace: callId, go, clearFilter,
    evidenceStore, evidenceCall } = button.dataset;
  if (evidenceCall) {
    const calls = investigations.stores[evidenceStore]?.calls;
    if (calls && Object.hasOwn(calls, evidenceCall)) showTrace(calls[evidenceCall]);
  } else if (scope) {
    updateSelection("store", scope, false);
  } else if (clearFilter !== undefined) {
    updateSelection(clearFilter, "", true);
  } else if (destination || go || store) {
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
    const entry = callId === "peer-scan" ? peerScan : callId === "scan"
      ? { source, periodEnding: period.ending,
          sales: sales.find(({ id }) => id === state.store),
          peerComparison: generated ? undefined : preview.stores.find(([id]) => id === state.store) }
      : preview.calls[callId];
    showTrace(entry);
  }
});

function showTrace(entry) {
  const output = document.createElement("pre");
  output.textContent = JSON.stringify(entry, null, 2);
  document.querySelector("#trace-content").replaceChildren(output);
  dialog.showModal();
}

page.addEventListener("input", (event) => {
  if (event.target.id === "search") {
    state.query = event.target.value;
    renderRows();
  } else if (event.target.form?.id === "next-action-email") {
    const form = event.target.form;
    emailDrafts.set(form.dataset.draftKey, {
      recipient: form.elements.recipient.value, subject: form.elements.subject.value, body: form.elements.body.value,
    });
  }
});

page.addEventListener("submit", (event) => {
  const form = event.target;
  if (form.id !== "next-action-email") return;
  event.preventDefault();
  if (!form.reportValidity()) return;
  const { recipient, subject, body } = form.elements;
  const address = encodeURIComponent(recipient.value.trim()).replace("%40", "@");
  const message = encodeURIComponent(body.value.replace(/\r?\n/g, "\r\n"));
  window.location.href = `mailto:${address}?subject=${encodeURIComponent(subject.value)}&body=${message}`;
});

page.addEventListener("change", (event) => {
  if (event.target.dataset?.filterGroup) {
    updateSelection(event.target.dataset.filterGroup, event.target.value, true);
  } else if (event.target.id === "performance-month" || event.target.id === "performance-year") {
    const id = event.target.id;
    const [year, month] = selectedMonth.split("-");
    const targetYear = id === "performance-year" ? event.target.value : year;
    const targetMonth = `${targetYear}-${id === "performance-month" ? event.target.value : month}`;
    selectedMonth = reportingMonths.includes(targetMonth) ? targetMonth :
      reportingMonths.filter((value) => value.startsWith(targetYear)).at(-1);
    period = selectedPeriod();
    if (eventYears.includes(period.ending.slice(0, 4))) calendarYear = period.ending.slice(0, 4);
    render();
    page.querySelector(`#${id}`).focus({ preventScroll: true });
  } else if (event.target.id === "review-language") {
    state.reviewLanguage = event.target.value;
    render();
    page.querySelector("#review-language").focus({ preventScroll: true });
  } else if (event.target.id === "calendar-year") {
    calendarYear = event.target.value;
    renderEvents();
    page.querySelector(".calendar-scroll").scrollTop = 0;
  }
});

render();
