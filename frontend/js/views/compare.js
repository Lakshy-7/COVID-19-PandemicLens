import { api, el, series, field, select, checkbox, card, draw, lineSeries, timeTooltip } from "../core.js";
import { panel } from "../panel.js";

const LIMIT = 8;

export default async function compare(root, ctx) {
  // Each country keeps its colour slot until it is removed.
  const state = { picked: new Map([["India", 0], ["United States", 1], ["Brazil", 2]]),
    metric: "confirmed", mode: "daily", perMillion: true, align: false, since: 100 };
  const chart = el("div", { class: "chart tall" });
  const chips = el("div", { class: "chips" });
  const warning = el("p", { class: "muted" });
  const notes = el("p", { class: "muted" });

  const loader = panel(ctx, async () => {
    if (!state.picked.size) return () => { chips.replaceChildren(); echarts.getInstanceByDom(chart)?.clear();
      notes.textContent = "Add a country to start comparing."; };
    if (state.align && !(Number.isInteger(state.since) && state.since >= 1 && state.since <= 1000000)) {
      throw new Error("The case threshold must be a whole number from 1 to 1,000,000.");
    }
    const result = await api("/compare", { country: [...state.picked.keys()], metric: state.metric,
      mode: state.mode, per_million: state.perMillion, since: state.align ? state.since : null });
    return () => {
      notes.textContent = result.series.filter((s) => s.note).map((s) => `${s.country}: ${s.note}.`).join(" ");
      draw(chart, {
        tooltip: timeTooltip, legend: {},
        xAxis: { type: "category", data: result.x, name: state.align ? `Days since case ${state.since}` : "",
          nameLocation: "middle", nameGap: 28 },
        yAxis: { type: "value" },
        grid: { left: 8, right: 16, top: 36, bottom: state.align ? 28 : 8, containLabel: true },
        series: result.series.map((s) => lineSeries(s.country, s.values, series(state.picked.get(s.country)))),
      });
    };
  });

  const drawChips = () => chips.replaceChildren(...[...state.picked].map(([name, slot]) =>
    el("span", { class: "chip" }, el("i", { style: `background:var(--s${slot + 1})` }), name,
      el("button", { type: "button", "aria-label": `Remove ${name}`,
        onclick: () => { state.picked.delete(name); warning.textContent = ""; update(); } }, "×"))));
  const update = () => { drawChips(); loader.refresh(); };

  const adder = select([["", "Choose a country…"], ...ctx.countries.map((c) => [c.country, c.country])], "", (v) => {
    adder.value = "";
    if (!v || state.picked.has(v)) return;
    if (state.picked.size >= LIMIT) { warning.textContent = `You can compare up to ${LIMIT} countries. Remove one first.`; return; }
    warning.textContent = "";
    const used = new Set(state.picked.values());
    state.picked.set(v, [...Array(LIMIT).keys()].find((i) => !used.has(i)));
    update();
  });
  const since = el("input", { type: "number", min: 1, max: 1000000, step: 1, value: 100,
    onchange: () => { state.since = Number(since.value); loader.refresh(); } });

  root.append(
    el("h1", {}, "Compare countries"),
    el("p", { class: "lead" }, "Put up to eight outbreaks side by side, per capita or aligned to the same starting point."),
    el("div", { class: "filters" },
      field("Add country", adder),
      field("Metric", select([["confirmed", "Cases"], ["deaths", "Deaths"]], state.metric,
        (v) => { state.metric = v; loader.refresh(); })),
      field("View", select([["daily", "Daily (7-day average)"], ["cumulative", "Cumulative"]], state.mode,
        (v) => { state.mode = v; loader.refresh(); })),
      checkbox("Per million people", true, (v) => { state.perMillion = v; loader.refresh(); }),
      checkbox("Align at case number", false, (v) => { state.align = v; loader.refresh(); }),
      field("Threshold", since)),
    warning, chips, loader.message,
    card("Comparison", notes, chart),
  );
  update();
}
