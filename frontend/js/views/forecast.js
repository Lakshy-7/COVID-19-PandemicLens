import { api, el, fmt, series, css, field, select, card, table, draw, lineSeries, timeTooltip } from "../core.js";
import { panel } from "../panel.js";

export default async function forecast(root, ctx) {
  const state = { country: "India", metric: "confirmed", horizon: 14, model: "auto" };
  const chart = el("div", { class: "chart tall" });
  const summary = el("p", { class: "muted" });
  const scores = el("div");
  const board = el("div");
  const boardNote = el("p", { class: "muted" });
  const horizonText = el("output", {}, "14 days");
  const pct = (v) => (v === null ? "n/a" : `${fmt(v, 1)}%`);

  const one = panel(ctx, async () => {
    const r = await api("/forecast", state);
    return () => {
      const dates = [...r.history.dates, ...r.forecast.dates];
      const past = r.history.dates.length;
      const pad = (values, offset) => dates.map((_, i) => values[i - offset] ?? null);
      const backtestStart = dates.indexOf(r.backtest.dates[0]);
      const color = series(1);
      draw(chart, {
        tooltip: { ...timeTooltip, formatter: (items) => [items[0].axisValue,
          ...items.filter((p) => p.seriesName !== "band-base" && p.value != null).map((p) =>
            `${p.marker} ${p.seriesName}: ${p.seriesName === "80% interval"
              ? `${fmt(r.forecast.lower[p.dataIndex - past])} to ${fmt(r.forecast.upper[p.dataIndex - past])}`
              : fmt(p.value, 1)}`)].join("<br>") },
        legend: { data: ["Actual", "Forecast", "80% interval", "Backtest"] },
        xAxis: { type: "category", data: dates }, yAxis: { type: "value" },
        series: [
          lineSeries("Actual", pad(r.history.values, 0), series(0)),
          lineSeries("Forecast", pad(r.forecast.values, past), color),
          { name: "band-base", type: "line", data: pad(r.forecast.lower, past), stack: "band", showSymbol: false,
            lineStyle: { opacity: 0 }, silent: true },
          { name: "80% interval", type: "line", stack: "band", showSymbol: false, lineStyle: { opacity: 0 },
            data: pad(r.forecast.upper.map((u, i) => u - r.forecast.lower[i]), past),
            areaStyle: { color, opacity: 0.18 }, itemStyle: { color } },
          lineSeries("Backtest", pad(r.backtest.predicted, backtestStart), css("--muted"),
            { lineStyle: { width: 2, type: "dashed", color: css("--muted") } }),
        ],
      });
      const last = r.forecast.values.at(-1);
      summary.textContent = `${r.auto ? "Auto picked" : "Using"} ${r.model_label.toLowerCase()}. ` +
        `Forecast 7-day average on ${r.forecast.dates.at(-1)}: ${fmt(last)} new ${r.metric === "deaths" ? "deaths" : "cases"} per day ` +
        `(80% interval ${fmt(r.forecast.lower.at(-1))} to ${fmt(r.forecast.upper.at(-1))}). ` +
        `In holdout tests across all countries, this interval contained the true value ${fmt(r.interval_coverage_pct)}% of the time.`;
      scores.replaceChildren(table([
        { key: "label", label: "Model" },
        { key: "selection_wape", label: "Error, older periods", num: true, format: pct },
        { key: "holdout_wape", label: "Error, holdout periods", num: true, format: pct },
      ], r.scores, { rowClass: (row) => (row.model === r.model ? "best" : null) }));
    };
  });

  const all = panel(ctx, async () => {
    const r = await api("/forecast/leaderboard", { metric: state.metric, horizon: state.horizon });
    return () => {
      boardNote.textContent = `Median error over countries, ${state.horizon}-day forecasts made on ${r.holdout_origins.join(", ")}. Lower is better.`;
      board.replaceChildren(table([
        { key: "label", label: "Model" },
        { key: "median_wape", label: "Median error", num: true, format: pct },
        { key: "beats_baseline_pct", label: "Countries where it beats the flat baseline", num: true,
          format: (v) => (v === null ? "baseline" : pct(v)) },
        { key: "interval_coverage_pct", label: "80% interval coverage", num: true, format: pct },
        { key: "countries", label: "Countries", num: true },
      ], r.rows));
    };
  });

  const refresh = () => { one.refresh(); all.refresh(); };
  const slider = el("input", { type: "range", min: 1, max: 28, value: 14,
    oninput: () => { horizonText.textContent = `${slider.value} days`; },
    onchange: () => { state.horizon = Number(slider.value); refresh(); } });

  root.append(
    el("h1", {}, "Forecast"),
    el("p", { class: "lead" }, `Short-term forecasts of the 7-day average, starting after the last date in the data. ` +
      "These are a modelling exercise on 2020 data, not current health guidance."),
    el("div", { class: "filters" },
      field("Country", select(ctx.countries.map((c) => [c.country, c.country]), state.country,
        (v) => { state.country = v; one.refresh(); })),
      field("Forecast", select([["confirmed", "New cases"], ["deaths", "New deaths"]], state.metric,
        (v) => { state.metric = v; refresh(); })),
      field("Model", select([["auto", "Auto (recommended)"], ["naive", "Flat baseline"], ["trend", "Damped trend"],
        ["ridge", "Ridge regression"], ["gbm", "Gradient boosting"]], state.model,
        (v) => { state.model = v; one.refresh(); })),
      field("How far ahead", slider), horizonText),
    one.message,
    card("Actual, backtest and forecast", summary, chart,
      el("p", { class: "muted" }, "The dashed line shows what this model would have predicted from an earlier date.")),
    card("Accuracy for this country (weighted absolute percentage error)", scores),
    card("Accuracy across all countries", boardNote, all.message, board),
  );
  refresh();
}
