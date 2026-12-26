// Shared helpers: API access, DOM building, formatting and chart lifecycle.

export async function api(path, params = {}) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === "") continue;
    for (const item of [].concat(value)) query.append(key, item);
  }
  let response;
  try {
    response = await fetch(`/api${path}${query.size ? `?${query}` : ""}`);
  } catch {
    throw new Error("Cannot reach the server. Is `python run.py` still running?");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map((d) => d.msg).join("; ") : body.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return body;
}

/** Create an element. Text is always inserted as text, never as HTML. */
export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (value === true) node.setAttribute(key, "");
    else if (value !== false && value !== null && value !== undefined) node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

export const fmt = (v, digits = 0) =>
  v === null || v === undefined ? "n/a" : v.toLocaleString("en-US", { maximumFractionDigits: digits });
export const compact = (v) =>
  v === null || v === undefined ? "n/a"
    : new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 }).format(v);
export const escapeHtml = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
export const series = (i) => css(`--s${(i % 8) + 1}`);

export function field(label, control) {
  return el("label", { class: "field" }, label, control);
}

export function select(options, value, onchange) {
  const node = el("select", { onchange: () => onchange(node.value) },
    options.map(([v, text]) => el("option", { value: v }, text)));
  node.value = String(value);
  return node;
}

export function checkbox(label, checked, onchange) {
  const input = el("input", { type: "checkbox", onchange: () => onchange(input.checked) });
  input.checked = checked;
  return el("label", { class: "check" }, input, label);
}

export function kpi(label, value, note) {
  return el("div", { class: "kpi" }, el("div", { class: "muted" }, label),
    el("div", { class: "value" }, value), note ? el("div", { class: "muted" }, note) : null);
}

export function card(title, ...children) {
  return el("section", { class: "card" }, el("div", { class: "card-head" }, el("h2", {}, title)), ...children);
}

/** Sortable table. columns: {key, label, num, format(value, row)} */
export function table(columns, rows, { sortKey = null, descending = true, rowClass = null } = {}) {
  let key = sortKey, desc = descending;
  const wrap = el("div", { class: "table-wrap" });
  const draw = () => {
    const sorted = [...rows];
    if (key) {
      sorted.sort((a, b) => {
        const x = a[key], y = b[key];
        if (x === null || y === null) return (x === null) - (y === null); // missing values last
        const order = typeof x === "string" ? x.localeCompare(y) : x - y;
        return desc ? -order : order;
      });
    }
    wrap.replaceChildren(el("table", {},
      el("thead", {}, el("tr", {}, columns.map((c) => el("th", { class: c.num ? "num" : null },
        el("button", { type: "button", onclick: () => { desc = key === c.key ? !desc : !!c.num; key = c.key; draw(); } },
          c.label + (key === c.key ? (desc ? " ▼" : " ▲") : "")))))),
      el("tbody", {}, sorted.map((row) => el("tr", { class: rowClass?.(row) || null },
        columns.map((c) => el("td", { class: c.num ? "num" : null },
          c.format ? c.format(row[c.key], row) : row[c.key] ?? "n/a")))))));
  };
  draw();
  return wrap;
}

// ---------- charts ----------
const charts = new Set();
const observer = new ResizeObserver((entries) => {
  for (const entry of entries) echarts.getInstanceByDom(entry.target)?.resize();
});

export function disposeCharts() {
  for (const chart of charts) { observer.unobserve(chart.getDom()); chart.dispose(); }
  charts.clear();
}

/** Draw into a chart container that is already in the document. */
export function draw(node, option) {
  let chart = echarts.getInstanceByDom(node);
  if (!chart) {
    chart = echarts.init(node);
    charts.add(chart);
    observer.observe(node);
  }
  const axis = (a) => a && [].concat(a).map((item) => ({
    axisLine: { lineStyle: { color: css("--border") } },
    axisLabel: { color: css("--muted"), ...(item.type === "value" || item.type === "log" ? { formatter: compact } : {}) },
    splitLine: { lineStyle: { color: css("--grid") } },
    nameTextStyle: { color: css("--muted"), ...(item.nameLocation ? {} : { align: "left" }) },
    ...item,
  }));
  chart.setOption({
    animationDuration: 250,
    textStyle: { color: css("--text"), fontFamily: "Segoe UI, system-ui, sans-serif" },
    grid: { left: 8, right: 28, top: 36, bottom: 8, containLabel: true },
    ...option,
    tooltip: { confine: true, backgroundColor: css("--surface"), borderColor: css("--border"),
      textStyle: { color: css("--text") }, ...option.tooltip },
    legend: option.legend && { top: 0, type: "scroll", textStyle: { color: css("--text") }, ...option.legend },
    xAxis: axis(option.xAxis), yAxis: axis(option.yAxis),
  }, true);
  return chart;
}

export const lineSeries = (name, data, color, extra = {}) => ({
  name, type: "line", data, showSymbol: false, lineStyle: { width: 2, color }, itemStyle: { color }, ...extra,
});
export const timeTooltip = { trigger: "axis", valueFormatter: (v) => fmt(v, 2) };
