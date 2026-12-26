import { api, el, fmt, series, css, field, select, checkbox, card, table, draw, escapeHtml } from "../core.js";
import { panel } from "../panel.js";

const LOG_DEFAULT = new Set(["gdp_per_capita", "population"]);
const MINIMUMS = [[0, "All countries"], [1000, "1,000+"], [5000, "5,000+"], [50000, "50,000+"]];

export default async function socio(root, ctx) {
  const { socio: xs, outcomes: ys } = ctx.fields;
  const state = { x: "gdp_per_capita", y: "deaths_per_million", min_cases: 5000, log_x: true, method: "pearson",
    target: "deaths_per_million" };
  const scatter = el("div", { class: "chart tall" });
  const heat = el("div", { class: "chart tall", style: "height:520px" });
  const stats = el("p", { class: "muted" });
  const replication = el("div");
  const models = el("div");
  const importance = el("div", { class: "chart" });
  const modelNote = el("p", {});

  const points = panel(ctx, async () => {
    const { target, ...params } = state;
    const r = await api("/socio/scatter", params);
    return () => {
      const xName = xs[state.x] + (state.log_x ? " (log scale)" : "");
      stats.textContent = r.r === null ? "Not enough data for a correlation."
        : `${r.n} countries. ${state.method === "pearson" ? "Pearson" : "Spearman"} r = ${fmt(r.r, 2)}. ` +
          "Correlation between countries does not show cause." +
          (r.excluded_non_positive ? ` ${r.excluded_non_positive} with a value of zero are left out of the log scale.` : "");
      const data = r.points.map((p) => [p.x, p.y, p.country]);
      let fit = [];
      if (r.slope !== null && data.length) {
        const values = data.map((d) => d[0]);
        const low = Math.min(...values), high = Math.max(...values);
        const xsLine = [...Array(40).keys()].map((i) => (state.log_x
          ? low * (high / low) ** (i / 39) : low + (high - low) * (i / 39)));
        fit = xsLine.map((x) => [x, r.slope * (state.log_x ? Math.log10(x) : x) + r.intercept]);
      }
      draw(scatter, {
        tooltip: { trigger: "item", formatter: (p) => (p.data[2]
          ? `<b>${escapeHtml(p.data[2])}</b><br>${escapeHtml(xs[state.x])}: ${fmt(p.data[0], 1)}<br>${escapeHtml(ys[state.y])}: ${fmt(p.data[1], 2)}`
          : "Least-squares fit") },
        legend: { data: ["Country", "Linear fit"] },
        xAxis: { type: state.log_x ? "log" : "value", scale: true, name: xName, nameLocation: "middle", nameGap: 28 },
        yAxis: { type: "value", name: ys[state.y] },
        grid: { left: 8, right: 16, top: 56, bottom: 28, containLabel: true },
        series: [
          { name: "Country", type: "scatter", symbolSize: 9, data,
            itemStyle: { color: series(0), borderColor: css("--surface"), borderWidth: 1 } },
          { name: "Linear fit", type: "line", data: fit, showSymbol: false,
            lineStyle: { color: series(1), width: 2 }, itemStyle: { color: series(1) } },
        ],
      });
    };
  });

  const matrix = panel(ctx, async () => {
    const r = await api("/socio/correlations", { min_cases: state.min_cases, method: state.method });
    return () => {
      const data = r.matrix.flatMap((row, i) => row.map((v, j) => [j, i, v]).filter((d) => d[2] !== null));
      draw(heat, {
        tooltip: { formatter: (p) => `${escapeHtml(r.labels[p.data[1]])}<br>${escapeHtml(r.labels[p.data[0]])}<br><b>${fmt(p.data[2], 2)}</b>` },
        xAxis: { type: "category", data: r.labels, axisLabel: { color: css("--muted"), rotate: 45, width: 140, overflow: "truncate" } },
        yAxis: { type: "category", data: r.labels, inverse: true },
        grid: { left: 24, right: 8, top: 8, bottom: 56, containLabel: true },
        visualMap: { min: -1, max: 1, calculable: true, orient: "horizontal", left: "center", bottom: 0,
          inRange: { color: [css("--s8"), css("--mid"), css("--s1")] }, textStyle: { color: css("--text") } },
        series: [{ type: "heatmap", data, itemStyle: { borderColor: css("--surface"), borderWidth: 2 },
          label: { show: window.innerWidth > 900, color: css("--text"), fontSize: 10, formatter: (p) => p.data[2].toFixed(2) } }],
      });
      replication.replaceChildren(table([
        { key: "x", label: "First variable" }, { key: "y", label: "Second variable" },
        { key: "reference", label: "Original study", num: true, format: (v) => fmt(v, 2) },
        { key: "ours", label: "Recomputed here", num: true, format: (v) => fmt(v, 2) },
        { key: "difference", label: "Difference", num: true, format: (v) => fmt(v, 2) },
      ], r.replication));
    };
  });

  const drivers = panel(ctx, async () => {
    const r = await api("/socio/drivers", { target: state.target });
    return () => {
      const best = r.models.find((m) => m.model === r.best_model);
      modelNote.textContent = best.r2_mean < 0.1
        ? `These indicators explain almost none of the differences in this outcome (R² ${fmt(best.r2_mean, 2)}). Do not read much into the ranking below.`
        : `The best model explains about ${fmt(100 * best.r2_mean)}% of the variation on countries it did not train on.`;
      models.replaceChildren(table([
        { key: "model", label: "Model" },
        { key: "r2_mean", label: "Cross-validated R²", num: true, format: (v) => fmt(v, 2) },
        { key: "r2_std", label: "Spread between folds", num: true, format: (v) => `± ${fmt(v, 2)}` },
      ], r.models, { rowClass: (m) => (m.model === r.best_model ? "best" : null) }),
        el("p", { class: "muted" }, `${r.n} countries. ${r.log_target ? "Outcome modelled on a log scale." : ""}`));
      const rows = [...r.importance].reverse();
      draw(importance, {
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v) => fmt(v, 3) },
        xAxis: { type: "value", axisLabel: { color: css("--muted"), formatter: (v) => v.toFixed(2) } },
        yAxis: { type: "category", data: rows.map((x) => x.feature) },
        series: [{ type: "bar", barMaxWidth: 18, data: rows.map((x) => x.importance),
          itemStyle: { color: series(0), borderRadius: [0, 4, 4, 0] } }],
      });
    };
  });

  const logBox = checkbox("Log scale on X", state.log_x, (v) => { state.log_x = v; points.refresh(); });
  root.append(
    el("h1", {}, "Socio-economic factors"),
    el("p", { class: "lead" }, "World Bank indicators from before the pandemic, compared with outcomes."),
    el("div", { class: "filters" },
      field("Indicator (X)", select(Object.entries(xs), state.x, (v) => {
        state.x = v; state.log_x = LOG_DEFAULT.has(v); logBox.querySelector("input").checked = state.log_x; points.refresh(); })),
      field("Outcome (Y)", select(Object.entries(ys), state.y, (v) => { state.y = v; points.refresh(); })),
      field("Minimum cases", select(MINIMUMS, state.min_cases, (v) => { state.min_cases = Number(v); points.refresh(); matrix.refresh(); })),
      field("Correlation", select([["pearson", "Pearson"], ["spearman", "Spearman (ranks)"]], state.method,
        (v) => { state.method = v; points.refresh(); matrix.refresh(); })),
      logBox),
    points.message,
    card("Indicator against outcome", stats, scatter),
    matrix.message,
    card("Correlation matrix", heat),
    card("Check against the original study", el("p", { class: "muted" },
      "Same filters (more than 5,000 cases, Yemen excluded). Small gaps are expected because both data sources have been revised since."), replication),
    el("div", { class: "filters" }, field("Outcome to model", select(Object.entries(ys), state.target,
      (v) => { state.target = v; drivers.refresh(); }))),
    drivers.message,
    el("div", { class: "grid" }, card("How much do indicators explain?", modelNote, models),
      card("Permutation importance (best model)", importance)),
  );
  await Promise.all([points.refresh(), matrix.refresh(), drivers.refresh()]);
}
