import { FIRST, LAST, SEVERITY, build, byCountry, count, harvest, label, rainWords, sum, tally, tonnes, verdict, worst, yieldWords } from "./model.js?v=dev";

const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const YEARS = LAST - FIRST + 1;
const SHOWN = 8;
// Three real harvests, one of each kind worth seeing first.
const EXAMPLES = [
  { region: "SO1990A22504", year: 2011, crop: "Sorghum", text: "Waajid, Somalia, 2011: a drought, and it paid" },
  { region: "ZM2011A20414", year: 1998, crop: "Maize", text: "Mwense, Zambia, 1998: 90% lost in a wet year, paid nothing" },
  { region: "ZM2011A20906", year: 2003, crop: "Maize", text: "Livingstone, Zambia, 2003: a big harvest, and it paid" },
];

const state = { year: 2005, crop: "", country: null, region: null, contract: "five", record: null, all: false };
let model, paths, chosen, hovered, zoom, timer = null, totals;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (value !== null && value !== false) node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.filter((c) => c !== null));
  return node;
}
function draw(tag, attrs = {}, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}
const regionOf = (i) => model.map.regions[i];
const countryOf = (i) => model.map.countries[regionOf(i).c].n;
const button = (text, onclick, kind = "link") => el("button", { type: "button", class: kind, onclick }, text);

/* ---------- address bar ---------- */

function readAddress() {
  const ask = new URLSearchParams(location.search);
  const year = Number(ask.get("year"));
  if (Number.isInteger(year) && year >= FIRST && year <= LAST) state.year = year;
  if (["Maize", "Sorghum", "Millet"].includes(ask.get("crop"))) state.crop = ask.get("crop");
  if (["ten", "five", "three"].includes(ask.get("pays"))) state.contract = ask.get("pays");
  const country = model.map.countries.findIndex((c) => c.n === ask.get("country"));
  if (country >= 0) state.country = country;
  const region = model.map.regions.findIndex((r) => r.id === ask.get("region"));
  if (region >= 0 && hasCrop(region)) state.region = region;
  if (state.region !== null) state.country = regionOf(state.region).c;
}
let writing;
// Browsers refuse too many address changes in a row, so dragging the years writes only once it settles.
function writeAddress() {
  clearTimeout(writing);
  writing = setTimeout(putAddress, 200);
}
function putAddress() {
  const say = new URLSearchParams({ year: state.year });
  if (state.crop) say.set("crop", state.crop);
  if (state.contract !== "five") say.set("pays", state.contract);
  if (state.country !== null) say.set("country", model.map.countries[state.country].n);
  if (state.region !== null) say.set("region", regionOf(state.region).id);
  history.replaceState(null, "", `?${say}${location.hash}`);
}

/* ---------- changing things ---------- */

const hasCrop = (region) => !state.crop || model.byRegion[region].some((r) => r.crop === state.crop);

function change(next, { keepPlaying = false } = {}) {
  if (!keepPlaying) stop();
  hideTip();
  if ("region" in next || "crop" in next) state.record = null;
  if ("country" in next || "crop" in next || "region" in next) state.all = false;
  Object.assign(state, next);
  if ("country" in next && !("region" in next) && state.region !== null && regionOf(state.region).c !== state.country) state.region = null;
  if (next.region != null) state.country = regionOf(next.region).c;
  if (state.region !== null && !hasCrop(state.region)) state.region = null;
  render("country" in next || "crop" in next || "contract" in next || "region" in next);
}

function render(wide = true) {
  if (wide) { totals = tally(model, state); paintControls(); paintStrip(); paintZoom(); }
  paintMap();
  paintYear();
  paintStory();
  writeAddress();
}

/* ---------- controls ---------- */

function paintControls() {
  const form = $("filters").elements;
  form.crop.value = state.crop;
  form.contract.value = state.contract;
  form.country.value = state.country ?? "";
  const list = form.region, regions = [];
  if (state.country !== null)
    model.map.regions.forEach((r, i) => { if (r.c === state.country && hasCrop(i)) regions.push([i, r.in ? `${r.n}, ${r.in}` : r.n]); });
  regions.sort((a, b) => a[1].localeCompare(b[1]));
  list.disabled = state.country === null;
  list.replaceChildren(el("option", { value: "" }, state.country === null ? "Pick a country first" : "All regions"),
    ...regions.map(([i, name]) => el("option", { value: i }, name)));
  list.value = state.region ?? "";
}

/* ---------- map ---------- */

function makeMap() {
  const { size, land, borders, regions } = model.map, svg = $("africa");
  svg.setAttribute("viewBox", `0 0 ${size[0]} ${size[1]}`);
  paths = regions.map((r, i) => draw("path", { d: r.d, class: "r", "data-i": i }));
  hovered = draw("path", { class: "hover" });
  chosen = draw("path", { class: "chosen" });
  zoom = draw("g", { id: "zoom" }, draw("path", { class: "land", d: land }), draw("g", {}, ...paths),
    draw("path", { class: "borders", d: borders }), hovered, chosen);
  svg.replaceChildren(zoom);
  svg.addEventListener("click", (e) => {
    const i = e.target.dataset?.i;
    if (i !== undefined && hasCrop(Number(i))) change({ region: Number(i) });
  });
  svg.addEventListener("pointermove", (e) => {
    const i = e.target.dataset?.i;
    if (e.pointerType === "touch" || i === undefined) return leave();
    hovered.setAttribute("d", regionOf(i).d);
    const h = worst(model, i, state.year, state.crop, state.contract);
    tip(e, `${regionOf(i).n}, ${countryOf(i)}`, h ? `${h.record.crop} ${yieldWords(h.loss)}. ${h.pay > 0 ? `Paid ${h.pay}%.` : "Paid nothing."}` : `No record in ${state.year}`);
  });
  const leave = () => { hovered.removeAttribute("d"); hideTip(); };
  svg.addEventListener("pointerleave", leave);
}

function paintMap() {
  paths.forEach((path, i) => {
    const h = worst(model, i, state.year, state.crop, state.contract);
    const off = state.country !== null && regionOf(i).c !== state.country;
    path.setAttribute("class", `r ${h ? h.state : ""}${off ? " off" : ""}`);
  });
  if (state.region === null) chosen.removeAttribute("d");
  else chosen.setAttribute("d", regionOf(state.region).d);
}

function paintZoom() {
  const [width, height] = model.map.size;
  const near = state.country !== null;
  $("reset").hidden = !near;
  $("sheet").classList.toggle("zoomed", near);
  if (!near) { zoom.style.transform = "none"; return; }
  const [x, y, w, h] = model.map.countries[state.country].box;
  const scale = Math.min((width * 0.9) / w, (height * 0.9) / h, 14);
  zoom.style.transform = `translate(${width / 2}px, ${height / 2}px) scale(${scale}) translate(${-(x + w / 2)}px, ${-(y + h / 2)}px)`;
}

/* ---------- years ---------- */

const ticks = [1985, 1990, 1995, 2000, 2005, 2010, 2015, 2020];

function paintStrip() {
  const top = Math.max(1, ...totals.map((t) => t.failed)), H = 64, bars = [];
  totals.forEach((t, i) => {
    const low = (t.unpaid / top) * (H - 4), high = ((t.failed - t.unpaid) / top) * (H - 4);
    bars.push(draw("rect", { class: "b-unpaid", x: i + 0.15, width: 0.7, y: H - low, height: low }));
    bars.push(draw("rect", { class: "b-paid", x: i + 0.15, width: 0.7, y: H - low - high, height: Math.max(0, high - (low ? 1 : 0)) }));
  });
  $("strip").setAttribute("viewBox", `0 0 ${YEARS} ${H}`);
  $("strip").setAttribute("preserveAspectRatio", "none");
  $("strip").replaceChildren(...bars);
}

function paintYear() {
  const t = totals[state.year - FIRST], range = $("when");
  range.value = state.year;
  const failures = count(t.failed, "crop failure", "crop failures");
  range.setAttribute("aria-valuetext", `${state.year}, ${failures}, ${t.unpaid} paid nothing`);
  $("year").textContent = state.year;
  const all = sum(totals, "failed"), none = sum(totals, "unpaid");
  $("tally").replaceChildren(
    t.failed ? `${failures}, ${t.unpaid} got nothing` : t.harvests ? "No crop failures" : "No harvest records", el("br"),
    all ? `All years: ${none.toLocaleString("en-GB")} of ${all.toLocaleString("en-GB")} got nothing, ${Math.round((100 * none) / all)}%` : "No failures in any year");
}

function stop() {
  $("tally").setAttribute("aria-live", "polite");
  clearInterval(timer);
  timer = null;
  $("play").setAttribute("aria-pressed", "false");
  $("play").setAttribute("aria-label", "Play the years");
}
function play() {
  if (timer) return stop();
  if (state.year === LAST) change({ year: FIRST });
  $("tally").setAttribute("aria-live", "off");
  $("play").setAttribute("aria-pressed", "true");
  $("play").setAttribute("aria-label", "Pause");
  timer = setInterval(() => {
    if (state.year === LAST) return stop();
    change({ year: state.year + 1 }, { keepPlaying: true });
  }, 800);
}

/* ---------- story ---------- */

function table(heads, rows) {
  return el("table", {}, el("thead", {}, el("tr", {}, ...heads.map(([text, kind]) => el("th", { scope: "col", class: kind ?? null }, text)))),
    el("tbody", {}, ...rows));
}

/** A table cut to its first rows, with a button for the rest. */
function longTable(heads, rows) {
  const cut = !state.all && rows.length > SHOWN + 1;
  return el("div", { class: "list" }, table(heads, cut ? rows.slice(0, SHOWN) : rows),
    cut ? button(`Show all ${rows.length}`, () => { state.all = true; paintStory(); }, "ghost more") : null);
}

function summaryLine(t) {
  if (!t.harvests) return ["No harvests on record", `Nothing was recorded for ${state.year} here. Try another year.`];
  if (!t.failed) return ["No crops failed", t.harvests === 1 ? "The one harvest on record came in less than 30% below normal." : `All ${count(t.harvests, "harvest", "harvests")} on record came in less than 30% below normal.`];
  const title = t.unpaid === 0 ? "The insurance paid for every failure" : `The insurance paid nothing for ${t.unpaid} of ${count(t.failed, "failure", "failures")}`;
  return [title, `${count(t.harvests, "harvest", "harvests")} on record, ${t.failed} of them at least 30% below normal.`];
}

function everywhere() {
  const rows = byCountry(model, state)
    .filter((c) => c.failed).sort((a, b) => b.unpaid - a.unpaid || b.failed - a.failed);
  const [title, line] = summaryLine(totals[state.year - FIRST]);
  return [
    el("div", { class: "verdict" }, el("h2", {}, `${state.year}: ${title[0].toLowerCase()}${title.slice(1)}`), el("p", {}, line)),
    rows.length ? longTable([["Country"], ["Failures", "num"], ["Got nothing", "num"]], rows.map((c) => el("tr", {},
      el("th", { scope: "row" }, button(c.n, () => change({ country: c.i }))), el("td", { class: "num" }, String(c.failed)), el("td", { class: "num" }, String(c.unpaid))))) : null,
    EXAMPLES.length ? el("div", { class: "examples" }, "Three harvests worth seeing", el("ul", {}, ...EXAMPLES.map((x) =>
      el("li", {}, button(x.text, () => openExample(x)))))) : null,
  ];
}

function oneCountry() {
  const name = model.map.countries[state.country].n, rows = [];
  for (const record of model.records) {
    if (regionOf(record.r).c !== state.country || (state.crop && record.crop !== state.crop)) continue;
    const h = harvest(model, record, state.year, state.contract);
    if (h?.failed) rows.push({ record, h });
  }
  rows.sort((a, b) => SEVERITY[b.h.state] - SEVERITY[a.h.state] || b.h.loss - a.h.loss);
  const [title, line] = summaryLine(totals[state.year - FIRST]);
  return [
    crumbs(),
    el("div", { class: "verdict" }, el("h2", {}, `${name}, ${state.year}: ${title[0].toLowerCase()}${title.slice(1)}`), el("p", {}, line)),
    rows.length ? longTable([["Region"], ["Crop"], ["Below normal", "num"], ["Paid", "num"]], rows.map(({ record, h }) => el("tr", {},
      el("th", { scope: "row" }, button(regionOf(record.r).n, () => { change({ region: record.r }); pick(record); })),
      el("td", {}, label(model, record)), el("td", { class: "num" }, `${h.loss}%`), el("td", { class: "num" }, h.pay > 0 ? `${h.pay}%` : "nothing")))) : null,
  ];
}

function crumbs() {
  const parts = [button("All countries", () => change({ country: null, region: null }))];
  const name = model.map.countries[state.country].n;
  if (state.region === null) parts.push("/", el("span", {}, name));
  else parts.push("/", button(name, () => change({ region: null })), "/", el("span", {}, regionOf(state.region).n));
  return el("nav", { class: "crumbs", "aria-label": "Where you are" }, ...parts);
}

function openExample({ region, year, crop }) {
  const i = model.map.regions.findIndex((r) => r.id === region);
  change({ crop: "", contract: "five", region: i, year });
  pick(model.byRegion[i].filter((r) => r.crop === crop && r.at.has(year)).sort((a, b) => b.y.length - a.y.length)[0]);
}

function pick(record) { state.record = record; paintStory(); }

function oneRegion() {
  const options = model.byRegion[state.region].filter((r) => !state.crop || r.crop === state.crop);
  const shown = options.includes(state.record) ? state.record : worst(model, state.region, state.year, state.crop, state.contract)?.record ?? options[0];
  const h = harvest(model, shown, state.year, state.contract);
  const out = [crumbs()];
  if (options.length > 1) out.push(el("div", { class: "tabs", role: "group", "aria-label": "Harvest" }, ...options.map((r) => {
    const tab = button(label(model, r), () => pick(r), ""); tab.setAttribute("aria-pressed", r === shown); return tab;
  })));
  if (h) out.push(el("div", { class: "verdict" }, el("h2", {}, verdict(h)),
    el("p", {}, `${label(model, shown)}, ${regionOf(state.region).n}, ${state.year}: ${yieldWords(h.loss)}. Rain from ${h.season.from} to ${h.season.to} was ${rainWords(h.rank, h.season.years)}.`)));
  else {
    const near = shown.y.reduce((a, b) => (Math.abs(b - state.year) < Math.abs(a - state.year) ? b : a));
    out.push(el("div", { class: "verdict" }, el("h2", {}, `No ${label(model, shown).toLowerCase()} harvest on record for ${state.year}`),
      el("p", {}, button(`Go to ${near}, the nearest year on record`, () => { const keep = shown; change({ year: near }); pick(keep); }))));
  }
  out.push(...charts(shown, h?.season ?? shown.seasonAt(shown.y.length - 1)), records(shown));
  return out;
}

/* ---------- two charts that share their years ---------- */

const W = 520, TALL = 112, LEFT = 40, slot = (W - LEFT) / YEARS;
const at = (year) => LEFT + (year - FIRST + 0.5) * slot;

function frame(top, unit) {
  const y = (v) => TALL - 18 - (v / top) * (TALL - 28);
  const nodes = [0, top / 2, top].map((v) => draw("line", { class: "grid", x1: LEFT, x2: W, y1: y(v), y2: y(v) }));
  const label = (v, text) => { const t = draw("text", { x: LEFT - 6, y: y(v) + 4, "text-anchor": "end" }); t.textContent = text; return t; };
  nodes.push(label(0, "0"), label(top, unit(top)));
  for (const year of [1990, 2000, 2010, 2020]) { const t = draw("text", { x: at(year), y: TALL - 2, "text-anchor": "middle" }); t.textContent = year; nodes.push(t); }
  return { y, nodes };
}
function niceTop(v) {
  const unit = 10 ** Math.floor(Math.log10(v));
  return [1, 1.5, 2, 3, 4, 5, 6, 8, 10].map((m) => m * unit).find((t) => t >= v);
}
const now = () => draw("rect", { class: "c-now", x: at(state.year) - slot / 2 - 1, y: 1, width: slot + 2, height: TALL - 18, rx: 2 });

/** Broken wherever a year is missing, so a gap never looks like a measurement. */
function broken(years, value) {
  return years.map((year, i) => `${i && years[i - 1] === year - 1 ? "L" : "M"}${at(year).toFixed(1)},${value(i).toFixed(1)}`).join("");
}

function charts(record, season) {
  const grain = frame(niceTop(Math.max(...record.kg, ...record.normal)), (v) => String(v / 1000));
  grain.nodes.push(now(), draw("path", { class: "c-normal", d: broken(record.y, (i) => grain.y(record.normal[i])) }),
    draw("path", { class: "c-line", d: broken(record.y, (i) => grain.y(record.kg[i])) }));
  record.y.forEach((year, i) => {
    const h = harvest(model, record, year, state.contract), alone = record.y[i - 1] !== year - 1 && record.y[i + 1] !== year + 1;
    if (h.failed) grain.nodes.push(draw("circle", { class: `c-dot ${h.state}`, cx: at(year), cy: grain.y(h.kg), r: 5 }));
    else if (alone) grain.nodes.push(draw("circle", { class: "c-one", cx: at(year), cy: grain.y(h.kg), r: 1.5 }));
  });

  const seen = season.mm.map((mm, k) => [model.firstRain + k, mm, season[state.contract][k]]).filter(([year, mm]) => mm !== null && year >= FIRST);
  const wet = frame(niceTop(Math.max(...seen.map((s) => s[1]))), String), trigger = season[`${state.contract}_line`];
  for (const [year, mm, pay] of seen) wet.nodes.push(draw("rect", { class: `c-rain${pay > 0 ? " paid" : ""}`, x: at(year) - slot * 0.36, width: slot * 0.72, y: wet.y(mm), height: wet.y(0) - wet.y(mm) }));
  wet.nodes.push(draw("line", { class: "c-trigger", x1: LEFT, x2: W, y1: wet.y(trigger), y2: wet.y(trigger) }), now());

  const figure = (title, note, nodes, label) => {
    const svg = draw("svg", { viewBox: `0 0 ${W} ${TALL}`, role: "img", "aria-label": label }, ...nodes);
    const yearAt = (e) => { const box = svg.getBoundingClientRect(), x = ((e.clientX - box.left) / box.width) * W; return Math.min(LAST, Math.max(FIRST, FIRST + Math.floor((x - LEFT) / slot))); };
    svg.addEventListener("click", (e) => { const keep = record; change({ year: yearAt(e) }); pick(keep); });
    svg.addEventListener("pointermove", (e) => {
      if (e.pointerType === "touch") return;
      const year = yearAt(e), h = harvest(model, record, year, state.contract), k = year - model.firstRain;
      const rain = season.mm[k] === null ? "" : ` ${h ? h.mm : season.mm[k]} mm of rain.`;
      tip(e, String(year), h ? `${tonnes(h.kg)} t/ha, ${yieldWords(h.loss)}.${rain} ${h.pay > 0 ? `Paid ${h.pay}%.` : "Paid nothing."}` : `No harvest on record.${rain}`);
    });
    svg.addEventListener("pointerleave", hideTip);
    return el("figure", { class: "chart" }, el("figcaption", {}, title, el("span", {}, note)), svg);
  };
  return [
    figure("Harvest", "tonnes per hectare", grain.nodes, `${record.crop} harvest each year against normal. The table below has every value.`),
    figure(`Rain, ${season.from} to ${season.to}`, `pays below about ${Math.round(trigger).toLocaleString("en-GB")} mm`, wet.nodes, "Season rain each year. Blue-green years are dry enough to pay. The table below has every value."),
    el("ul", { class: "marks" }, el("li", {}, el("i", { class: "unpaid" }), "Failed, paid nothing"), el("li", {}, el("i", { class: "paid" }), "Failed, paid"),
      el("li", {}, el("i", { class: "rule" }), "Normal harvest"), el("li", {}, el("i", { class: "bar" }), "Dry enough to pay")),
  ];
}

function records(record) {
  const rows = [...record.y].reverse().map((year) => {
    const h = harvest(model, record, year, state.contract);
    return el("tr", {}, el("th", { scope: "row", class: "mono" }, String(year)), ...[tonnes(h.kg), tonnes(h.normal), h.mm, h.failed ? "yes" : "no", h.pay > 0 ? `${h.pay}%` : "nothing"]
      .map((v) => el("td", { class: "num" }, String(v))));
  });
  return el("details", {}, el("summary", {}, "See every year as a table"), el("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": "Every year" },
    table([["Year"], ["Harvest", "num"], ["Normal", "num"], ["Rain, mm", "num"], ["Failed", "num"], ["Paid", "num"]], rows)));
}

function paintStory() {
  const box = $("story"), open = box.querySelector("details")?.open;
  const held = box.contains(document.activeElement) && document.activeElement !== box ? document.activeElement.textContent : null;
  const parts = state.region !== null ? oneRegion() : state.country !== null ? oneCountry() : everywhere();
  box.replaceChildren(...parts.filter(Boolean));
  if (open && box.querySelector("details")) box.querySelector("details").open = true;
  // Redrawing removes the control that was pressed, so give its place back to the keyboard.
  if (held !== null) ([...box.querySelectorAll("button, summary")].find((b) => b.textContent === held) ?? box).focus({ preventScroll: true });
}

/* ---------- tooltip ---------- */

function tip(e, title, text) {
  const box = $("tip");
  box.replaceChildren(el("b", {}, title), text);
  box.hidden = false;
  const { width, height } = box.getBoundingClientRect();
  const x = Math.min(e.clientX + 14, innerWidth - width - 8), y = e.clientY + 18 + height > innerHeight ? e.clientY - height - 12 : e.clientY + 18;
  box.style.transform = `translate(${Math.max(8, x)}px, ${y}px)`;
}
const hideTip = () => { $("tip").hidden = true; };

/* ---------- country table ---------- */

let findings = [], order = { key: "missed", up: true };
function paintFindings() {
  const sorted = [...findings].sort((a, b) => (order.key === "n" ? a.n.localeCompare(b.n) : a[order.key] - b[order.key]) * (order.up ? 1 : -1));
  const percent = (v) => `${Math.round(v * 100)}%`;
  $("countries").tBodies[0].replaceChildren(...sorted.map((c) => {
    const bar = draw("svg", { viewBox: "0 0 100 14", preserveAspectRatio: "none", "aria-hidden": "true" }, draw("rect", { class: "base", width: 100, y: 3, height: 8 }),
      draw("rect", { class: "share", width: c.missed * 100, y: 3, height: 8 }), draw("rect", { class: "luck", x: c.luck * 100 - 0.4, width: 0.8, height: 14 }));
    return el("tr", {}, el("th", { scope: "row" }, button(c.n, () => { change({ country: model.map.countries.findIndex((m) => m.n === c.n), region: null, crop: "", contract: "five" }); $("map").scrollIntoView({ behavior: "smooth" }); })),
      el("td", { class: "num" }, c.failures.toLocaleString("en-GB")), el("td", {}, el("div", { class: "meter" }, percent(c.missed), bar)), el("td", { class: "num" }, percent(c.luck)));
  }));
  for (const th of $("countries").tHead.rows[0].cells) {
    if (th.firstElementChild.dataset.sort === order.key) th.setAttribute("aria-sort", order.up ? "ascending" : "descending");
    else th.removeAttribute("aria-sort");
  }
}

/* ---------- start ---------- */

function listen() {
  $("filters").addEventListener("change", ({ target: { name, value } }) => {
    if (name === "country") change({ country: value === "" ? null : Number(value), region: null });
    else if (name === "region") change({ region: value === "" ? null : Number(value) });
    else change({ [name]: value });
  });
  $("filters").addEventListener("submit", (e) => e.preventDefault());
  $("reset").addEventListener("click", () => change({ country: null, region: null }));
  $("play").addEventListener("click", play);
  $("when").addEventListener("input", (e) => change({ year: Number(e.target.value) }));
  $("when").addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return;
    const box = e.target.getBoundingClientRect(), i = Math.min(YEARS - 1, Math.max(0, Math.floor(((e.clientX - box.left) / box.width) * YEARS))), t = totals[i];
    tip(e, String(FIRST + i), t.failed ? `${count(t.failed, "crop failure", "crop failures")}, ${t.unpaid} got nothing` : "No crop failures on record");
  });
  $("when").addEventListener("pointerleave", hideTip);
  new ResizeObserver(([entry]) => $("when").style.setProperty("--slot", `${entry.contentRect.width / YEARS}px`)).observe($("when").parentElement);
  $("countries").tHead.addEventListener("click", ({ target: { dataset } }) => {
    if (!dataset.sort) return;
    order = { key: dataset.sort, up: order.key === dataset.sort ? !order.up : dataset.sort !== "failures" };
    paintFindings();
  });
  $("ticks").replaceChildren(...ticks.map((y) => el("span", { style: `left:${((y - FIRST + 0.5) / YEARS) * 100}%` }, String(y))));
}

async function load() {
  $("sheet").dataset.state = "loading";
  $("cover-text").textContent = "Loading 39,217 harvests";
  $("retry").hidden = true;
  try {
    const get = async (name) => { const answer = await fetch(`data/${name}.json?v=dev`); if (!answer.ok) throw new Error(answer.status); return answer.json(); };
    const [map, harvests, table] = await Promise.all([get("map"), get("harvests"), get("findings")]);
    model = build(map, harvests);
    findings = table;
  } catch {
    $("sheet").dataset.state = "error";
    $("cover-text").textContent = "The harvest data didn’t load. Check your connection.";
    $("retry").hidden = false;
    return;
  }
  $("filters").elements.country.append(...model.map.countries.map((c, i) => el("option", { value: i }, c.n)));
  readAddress();
  makeMap();
  listen();
  render();
  paintFindings();
  $("sheet").dataset.state = "ready";
}
$("retry").addEventListener("click", load);
load();
