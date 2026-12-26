import { api, el, fmt, compact, css, series, field, select, checkbox, kpi, card, table, draw, lineSeries,
  timeTooltip, escapeHtml } from "../core.js";

const METRICS = [["confirmed", "Confirmed cases"], ["deaths", "Deaths"], ["cases_per_million", "Cases per million"],
  ["deaths_per_million", "Deaths per million"], ["cfr", "Case fatality ratio (%)"], ["active", "Active cases"],
  ["new_cases_7d", "New cases per day (7-day avg)"]];
let geoLoaded = false;

export default async function overview(root, ctx) {
  const data = await api("/overview");
  if (!geoLoaded) {
    const response = await fetch("data/world.geo.json");
    if (!response.ok) throw new Error("Could not load the world map file");
    echarts.registerMap("world", await response.json());
    geoLoaded = true;
  }
  if (ctx.isStale()) return;
  const t = data.totals;
  const state = { log: false, metric: "cases_per_million", top: 10 };

  const worldChart = el("div", { class: "chart" });
  const continentChart = el("div", { class: "chart" });
  const mapChart = el("div", { class: "chart tall" });
  const rankChart = el("div", { class: "chart tall" });

  const drawWorld = () => draw(worldChart, {
    tooltip: timeTooltip, legend: {},
    xAxis: { type: "category", data: data.dates },
    yAxis: { type: state.log ? "log" : "value" },
    series: [["Confirmed", "confirmed"], ["Recovered", "recovered"], ["Deaths", "deaths"]].map(([name, key], i) =>
      lineSeries(name, state.log ? data.world[key].map((v) => v || null) : data.world[key], series([0, 2, 1][i]))),
  });

  const drawMap = () => {
    const metric = state.metric;
    const values = ctx.countries.filter((c) => c[metric] !== null)
      .map((c) => ({ name: c.iso_numeric || c.country, value: c[metric], country: c.country }));
    // Quantile bins keep a few very large countries from washing out everyone else.
    const sorted = values.map((v) => v.value).sort((a, b) => a - b);
    const cuts = [0.2, 0.4, 0.6, 0.8].map((q) => sorted[Math.floor(q * (sorted.length - 1))]);
    const bounds = [-Infinity, ...cuts, Infinity];
    const round = (v) => (metric === "cfr" ? fmt(v, 1) : compact(v));
    const pieces = bounds.slice(0, -1).map((low, i) => ({
      color: css(`--seq${i}`),
      ...(i ? { gt: low } : {}), ...(i < 4 ? { lte: bounds[i + 1] } : {}),
      label: i === 0 ? `up to ${round(cuts[0])}` : i === 4 ? `over ${round(cuts[3])}`
        : `${round(low)} to ${round(bounds[i + 1])}`,
    }));
    const chart = draw(mapChart, {
      tooltip: { trigger: "item", formatter: (p) => p.data
        ? `<b>${escapeHtml(p.data.country)}</b><br>${fmt(p.data.value, 2)}`
        : `${escapeHtml(p.name)}: no data` },
      visualMap: { type: "piecewise", pieces, left: 0, bottom: 0, textStyle: { color: css("--text") } },
      series: [{ type: "map", map: "world", roam: true, top: 8, bottom: 8, left: 8, right: 8, scaleLimit: { min: 1, max: 8 }, data: values,
        itemStyle: { areaColor: css("--nodata"), borderColor: css("--surface") },
        emphasis: { label: { show: false }, itemStyle: { areaColor: css("--s4") } }, select: { disabled: true } }],
    });
    chart.off("click");
    chart.on("click", (p) => { if (p.data) location.hash = `#/explorer?country=${encodeURIComponent(p.data.country)}`; });
  };

  const drawRank = () => {
    const metric = state.metric;
    // Ratios are noisy for tiny outbreaks, so require a minimum number of cases.
    const minimum = metric === "cfr" || metric.endsWith("per_million") ? 1000 : 0;
    const rows = ctx.countries.filter((c) => c[metric] !== null && c.confirmed >= minimum)
      .sort((a, b) => b[metric] - a[metric]).slice(0, state.top).reverse();
    rankNote.textContent = minimum ? "Countries with at least 1,000 confirmed cases." : "";
    draw(rankChart, {
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v) => fmt(v, 2) },
      xAxis: { type: "value" },
      yAxis: { type: "category", data: rows.map((r) => r.country) },
      series: [{ type: "bar", data: rows.map((r) => r[metric]), barMaxWidth: 18,
        itemStyle: { color: series(0), borderRadius: [0, 4, 4, 0] } }],
    });
  };
  const rankNote = el("p", { class: "muted" });

  root.append(
    el("h1", {}, "Global overview"),
    el("p", { class: "lead" }, `${data.countries} countries and territories, ${data.start} to ${data.as_of}.`),
    el("div", { class: "kpis" },
      kpi("Confirmed cases", compact(t.confirmed), fmt(t.confirmed)),
      kpi("Deaths", compact(t.deaths), fmt(t.deaths)),
      kpi("Recovered", compact(t.recovered), "Incomplete: not all countries report it"),
      kpi("Case fatality ratio", `${fmt(t.cfr, 2)}%`, "Deaths ÷ confirmed cases"),
      kpi("New cases per day", compact(t.new_cases_7d), "Average of the last 7 days")),
    el("div", { class: "grid" },
      card("Cumulative totals", checkbox("Logarithmic scale", false, (v) => { state.log = v; drawWorld(); }), worldChart),
      card("New cases per day by continent (7-day average)", continentChart)),
    el("div", { class: "filters" },
      field("Map and ranking metric", select(METRICS, state.metric, (v) => { state.metric = v; drawMap(); drawRank(); })),
      field("Ranking size", select([[5, "Top 5"], [10, "Top 10"], [15, "Top 15"], [20, "Top 20"]], state.top,
        (v) => { state.top = Number(v); drawRank(); }))),
    el("div", { class: "grid" },
      card("World map", el("p", { class: "muted" }, "Scroll to zoom, drag to pan, click a country to explore it."), mapChart),
      card("Ranking", rankNote, rankChart)),
  );

  const search = el("input", { type: "search", placeholder: "Type a country name", maxlength: 60 });
  const holder = el("div");
  const columns = [
    { key: "country", label: "Country", format: (v) => el("a", { class: "link", href: `#/explorer?country=${encodeURIComponent(v)}` }, v) },
    { key: "continent", label: "Continent" },
    { key: "confirmed", label: "Confirmed", num: true, format: (v) => fmt(v) },
    { key: "deaths", label: "Deaths", num: true, format: (v) => fmt(v) },
    { key: "cases_per_million", label: "Cases / million", num: true, format: (v) => fmt(v) },
    { key: "cfr", label: "CFR %", num: true, format: (v) => fmt(v, 2) },
    { key: "weekly_change_pct", label: "Weekly change %", num: true, format: (v) => fmt(v, 1) },
  ];
  const drawTable = () => {
    const term = search.value.trim().toLowerCase();
    const rows = ctx.countries.filter((c) => c.country.toLowerCase().includes(term));
    holder.replaceChildren(rows.length ? table(columns, rows, { sortKey: "confirmed" })
      : el("p", { class: "muted" }, "No country matches that search."));
  };
  search.addEventListener("input", drawTable);
  root.append(card("All countries", field("Search", search), holder));
  drawTable();

  const names = Object.keys(data.continents).filter((n) => n !== "Other");
  drawWorld();
  draw(continentChart, {
    tooltip: timeTooltip, legend: { type: "plain" },
    grid: { left: 8, right: 28, top: 58, bottom: 8, containLabel: true },
    xAxis: { type: "category", data: data.dates }, yAxis: { type: "value" },
    series: names.map((name, i) => lineSeries(name, data.continents[name], series(i))),
  });
  drawMap();
  drawRank();
}
