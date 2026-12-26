// A refreshable region: shows loading and error states and ignores out-of-date responses.
import { el } from "./core.js";

export function panel(ctx, load) {
  const message = el("div", { class: "note error", role: "alert" });
  let latest = 0;
  return {
    message,
    async refresh() {
      const id = ++latest;
      message.textContent = "";
      message.className = "note error";
      const slow = setTimeout(() => {
        if (id === latest) { message.className = "note"; message.textContent = "Working… (models train on first use)"; }
      }, 400);
      try {
        const render = await load();
        if (id !== latest || ctx.isStale()) return;
        message.textContent = "";
        render();
      } catch (error) {
        if (id !== latest || ctx.isStale()) return;
        message.className = "note error";
        message.textContent = error.message;
      } finally {
        clearTimeout(slow);
      }
    },
  };
}
