import { api, el, fmt, compact, series, field, select, checkbox, kpi, card, draw, lineSeries, timeTooltip } from "../core.js";
import { panel } from "../panel.js";

export default async function explorer(root, ctx) {
  const names = ctx.countries.map((c) => [c.country, c.country]);
  const wanted = ctx.params.get("country");
  const state = { country: names.some(([n]) => n === wanted) ? wanted : "India", window: 7, log: false,
    from: "", to: "" };
  let data = null;

  const kpis = el("div", { class: "kpis" });
  const casesChart = el("div", { class: "chart" });
  const deathsChart = el("div", { class: "chart" });
  const totalChart = el("div", { class: "chart" });
  const rangeError = el("div", { class: "note error", role: "alert" });
  const download = el("a", { class: "btn" }, "Download CSV");
  const from = el("input", { type: "date", onchange: () => { state.from = from.value; redraw(); } });
  const to = el("input", { type: "date", onchange: () => { state.to = to.value; redraw(); } });

  function redraw() {
    if (!data) return;
    const s = data.series;
    const start = state.from || s.dates[0], end = state.to || s.dates.at(-1);
    if (start > end) { rangeError.textContent = "“From” must be on or before “To”."; return; }
    const keep = s.dates.map((d, i) => (d >= start && d <= end ? i : -1)).filter((i) => i >= 0);
    if (!keep.length) { rangeError.textContent = `No data in that range. Available: ${s.dates[0]} to ${s.dates.at(-1)}.`; return; }
    rangeError.textContent = "";
    const cut = (key) => keep.map((i) => s[key][i]);
    const dates = cut("dates");
    const daily = (node, metric, label, color) => draw(node, {
      tooltip: timeTooltip, legend: {},
      xAxis: { type: "category", data: dates }, yAxis: { type: "value" },
      series: [
        { name: `Daily ${label}`, type: "bar", data: cut(`new_${metric}`), itemStyle: { color, opacity: 0.35 } },
        lineSeries(`${state.window}-day average`, cut(`new_${metric}_avg`), color),
      ],
    });
    daily(casesChart, "confirmed", "cases", series(0));
    daily(deathsChart, "deaths", "deaths", series(1));
    const total = (key) => (state.log ? cut(key).map((v) => v || null) : cut(key));
    const reported = data.summary.recovered !== null;
    draw(totalChart, {
      tooltip: timeTooltip, legend: {},
      xAxis: { type: "category", data: dates }, yAxis: { type: state.log ? "log" : "value" },
      series: [lineSeries("Confirmed", total("confirmed"), series(0)),
        ...(reported ? [lineSeries("Recovered", total("recovered"), series(2))] : []),
        lineSeries("Deaths", total("deaths"), series(1))],
    });
  }

  const loader = panel(ctx, async () => {
    const result = await api(`/countries/${encodeURIComponent(state.country)}/series`, { window: state.window });
    return () => {
      data = result;
      const c = result.summary;
      download.href = `/api/countries/${encodeURIComponent(state.country)}/export`;
      from.min = to.min = result.series.dates[0];
      from.max = to.max = result.series.dates.at(-1);
      kpis.replaceChildren(
        kpi("Confirmed", compact(c.confirmed), `${fmt(c.cases_per_million)} per million`),
        kpi("Deaths", compact(c.deaths), `${fmt(c.deaths_per_million)} per million`),
        kpi("Recovered", c.recovered === null ? "Not reported" : compact(c.recovered)),
        kpi("Case fatality ratio", c.cfr === null ? "n/a" : `${fmt(c.cfr, 2)}%`),
        kpi("New cases per day", fmt(c.new_cases_7d), c.weekly_change_pct === null ? "7-day average"
          : `${c.weekly_change_pct >= 0 ? "+" : ""}${fmt(c.weekly_change_pct, 1)}% on the previous week`));
      redraw();
    };
  });

  root.append(
    el("h1", {}, "Country explorer"),
    el("p", { class: "lead" }, "Daily and cumulative trends for one country."),
    el("div", { class: "filters" },
      field("Country", select(names, state.country, (v) => { state.country = v; loader.refresh(); })),
      field("Smoothing window", select([[3, "3 days"], [7, "7 days"], [14, "14 days"], [30, "30 days"]], 7,
        (v) => { state.window = Number(v); loader.refresh(); })),
      field("From", from), field("To", to),
      el("button", { class: "btn", type: "button",
        onclick: () => { from.value = to.value = state.from = state.to = ""; redraw(); } }, "Reset dates"),
      download),
    loader.message, rangeError, kpis,
    el("div", { class: "grid" }, card("New cases per day", casesChart), card("New deaths per day", deathsChart)),
    card("Cumulative totals", checkbox("Logarithmic scale", false, (v) => { state.log = v; redraw(); }), totalChart),
  );
  await loader.refresh();
}
