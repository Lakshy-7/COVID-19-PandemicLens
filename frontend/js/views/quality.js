import { api, el, fmt, card, table, kpi } from "../core.js";

const SOURCES = [
  ["Cases, deaths, recoveries", "Johns Hopkins CSSE COVID-19 repository", "Original publisher", "https://github.com/CSSEGISandData/COVID-19"],
  ["Population, GDP, urban, rural, slum", "World Bank indicators", "GitHub copy: vis-society", "https://github.com/vis-society/World-Bank-Data-by-Indicators"],
  ["Life expectancy, health spending", "World Bank indicators", "GitHub copy: Open Numbers", "https://github.com/open-numbers/ddf--open_numbers--world_development_indicators"],
  ["Country codes and continents", "datasets/country-codes", "Community dataset", "https://github.com/datasets/country-codes"],
];

export default async function quality(root, ctx) {
  const q = await api("/quality");
  if (ctx.isStale()) return;
  const dateCol = { key: "date", label: "Date" };
  root.append(
    el("h1", {}, "Data and quality"),
    el("p", { class: "lead" }, "Where the numbers come from and where they should be treated with care."),
    el("div", { class: "kpis" },
      kpi("Countries", fmt(q.countries_total)),
      kpi("Downward revisions", fmt(q.negative_revisions.length), "Cumulative count went down"),
      kpi("Reporting spikes", fmt(q.spikes.length), "Far above the previous two weeks"),
      kpi("No recovery data", fmt(q.no_recovered_data.length))),
    card("Sources", table([
      { key: "what", label: "Content" }, { key: "who", label: "Source" }, { key: "how", label: "Obtained as" },
      { key: "url", label: "Link", format: (v) => el("a", { class: "link", href: v, target: "_blank", rel: "noopener" }, "Open") },
    ], SOURCES.map(([what, who, how, url]) => ({ what, who, how, url })))),
    card("Limitations", el("ul", { class: "plain" },
      ["Confirmed cases depend on testing, which differed hugely between countries.",
        "Negative daily values come from source corrections; charts and models treat them as zero.",
        "Indicators are the latest available value from 2019 or earlier, so their years differ between countries.",
        "The World Bank values are copies and may not match the Bank's latest revisions.",
        "Forecasts extrapolate recent reporting and cannot foresee policy changes."].map((t) => el("li", {}, t))),
      el("p", { class: "muted" }, `No recovery data: ${q.no_recovered_data.join(", ") || "none"}.`)),
    el("div", { class: "grid" },
      card("Downward revisions", table([
        { key: "country", label: "Country" }, { key: "metric", label: "Series" }, dateCol,
        { key: "change", label: "Change", num: true, format: (v) => fmt(v) },
      ], q.negative_revisions)),
      card("Reporting spikes (new cases)", table([
        { key: "country", label: "Country" }, dateCol,
        { key: "value", label: "Reported", num: true, format: (v) => fmt(v) },
        { key: "typical", label: "Typical before", num: true, format: (v) => fmt(v) },
      ], q.spikes))),
    card("Countries missing each indicator", table([
      { key: "name", label: "Indicator" }, { key: "missing", label: "Missing", num: true },
    ], Object.entries(q.missing_indicators).map(([name, missing]) => ({ name, missing })), { sortKey: "missing" })),
  );
}
