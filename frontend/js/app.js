import { api, disposeCharts, el } from "./core.js";
import overview from "./views/overview.js";
import explorer from "./views/explorer.js";
import compare from "./views/compare.js";
import forecast from "./views/forecast.js";
import clusters from "./views/clusters.js";
import socio from "./views/socio.js";
import quality from "./views/quality.js";

const routes = { overview, explorer, compare, forecast, clusters, socio, data: quality };
const view = document.getElementById("view");
let shared = null;
let generation = 0;

function parseHash() {
  const [path, query = ""] = location.hash.replace(/^#\/?/, "").split("?");
  return { name: routes[path] ? path : "overview", params: new URLSearchParams(query) };
}

async function render() {
  const current = ++generation;
  const { name, params } = parseHash();
  for (const link of document.querySelectorAll("#nav a")) {
    if (link.getAttribute("href") === `#/${name}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  disposeCharts();
  const root = el("div", {}, el("p", { class: "loading" }, "Loading…"));
  view.replaceChildren(root);
  try {
    if (!shared) {
      const [countries, fields] = await Promise.all([api("/countries"), api("/fields")]);
      countries.sort((a, b) => a.country.localeCompare(b.country));
      shared = { countries, fields };
    }
    if (current !== generation) return;
    root.replaceChildren();
    await routes[name](root, { ...shared, params, isStale: () => current !== generation });
  } catch (error) {
    if (current !== generation) return;
    console.error(error);
    root.replaceChildren(el("div", { class: "note error", role: "alert" }, error.message),
      el("button", { class: "btn", type: "button", onclick: render }, "Try again"));
  }
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem("theme", theme); } catch { /* storage may be blocked */ }
}

let saved = null;
try { saved = localStorage.getItem("theme"); } catch { /* storage may be blocked */ }
setTheme(saved || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
document.getElementById("theme").addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  render();
});
window.addEventListener("hashchange", render);
api("/overview").then((o) => { document.getElementById("as-of").textContent = `Data up to ${o.as_of}`; })
  .catch(() => {});
render();
