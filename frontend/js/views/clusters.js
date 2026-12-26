import { api, el, fmt, series, css, field, select, card, table, draw, escapeHtml } from "../core.js";
import { panel } from "../panel.js";

const SHAPES = ["circle", "rect", "triangle", "diamond", "pin", "arrow", "roundRect"];

export default async function clusters(root, ctx) {
  let k = "";
  const scatter = el("div", { class: "chart tall" });
  const silhouette = el("div", { class: "chart" });
  const groups = el("div");
  const note = el("p", { class: "muted" });

  const loader = panel(ctx, async () => {
    const r = await api("/clusters", { k });
    return () => {
      const strength = r.silhouettes[r.k];
      note.textContent = `Silhouette score ${fmt(strength, 2)} (1 is perfectly separated). ` +
        (strength < 0.35 ? "The groups overlap considerably, so read them as tendencies, not fixed types. " : "") +
        `The two axes keep ${fmt(100 * (r.explained_variance[0] + r.explained_variance[1]))}% of the variation.`;
      draw(scatter, {
        tooltip: { trigger: "item", formatter: (p) => `<b>${escapeHtml(p.data[2])}</b><br>${p.seriesName}` },
        legend: {},
        xAxis: { type: "value", name: "Component 1", nameLocation: "middle", nameGap: 26 },
        yAxis: { type: "value", name: "Component 2" },
        grid: { left: 8, right: 16, top: 56, bottom: 26, containLabel: true },
        series: r.clusters.map((c) => ({
          name: `Group ${c.id + 1}`, type: "scatter", symbol: SHAPES[c.id], symbolSize: 10,
          itemStyle: { color: series(c.id), borderColor: css("--surface"), borderWidth: 1 },
          data: r.points.filter((p) => p.cluster === c.id).map((p) => [p.x, p.y, p.country]),
        })),
      });
      const ks = Object.keys(r.silhouettes);
      draw(silhouette, {
        tooltip: { trigger: "axis", valueFormatter: (v) => fmt(v, 3) },
        xAxis: { type: "category", data: ks, name: "Number of groups", nameLocation: "middle", nameGap: 26 },
        yAxis: { type: "value", axisLabel: { color: css("--muted"), formatter: (v) => v.toFixed(2) } },
        grid: { left: 8, right: 16, top: 16, bottom: 26, containLabel: true },
        series: [{ type: "bar", barMaxWidth: 28, data: ks.map((key) => ({ value: r.silhouettes[key],
          itemStyle: { color: Number(key) === r.k ? series(0) : css("--nodata"), borderRadius: [4, 4, 0, 0] } })) }],
      });
      const metrics = Object.keys(r.clusters[0].medians);
      groups.replaceChildren(
        card("Group profiles (medians)", table(
          [{ key: "name", label: "Group" }, { key: "size", label: "Countries", num: true },
            ...metrics.map((m) => ({ key: m, label: m, num: true, format: (v) => fmt(v, 1) }))],
          r.clusters.map((c) => ({ name: `Group ${c.id + 1}`, size: c.size, ...c.medians })))),
        ...r.clusters.map((c) => card(`Group ${c.id + 1}: ${c.size} countries`,
          el("p", {}, `Compared with the average: ${c.description}.`),
          el("p", { class: "muted" }, c.countries.join(", ")))));
    };
  });

  root.append(
    el("h1", {}, "Country clusters"),
    el("p", { class: "lead" }, "K-Means groups countries with at least 5,000 cases using severity, timing and recent momentum."),
    el("div", { class: "filters" }, field("Number of groups",
      select([["", "Best by silhouette"], ...[2, 3, 4, 5, 6, 7].map((n) => [n, `${n} groups`])], k,
        (v) => { k = v; loader.refresh(); }))),
    loader.message,
    el("div", { class: "grid" }, card("Countries on two principal components", note, scatter),
      card("How well separated is each choice?", silhouette)),
    groups,
  );
  await loader.refresh();
}
