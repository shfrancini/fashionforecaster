// AI-assisted implementation; see ATTRIBUTION.md.
const views = {
  start: [
    "Fashion Forecaster",
    "Explore how fashion changes over time – and test whether economic and geopolitical data help predict those changes.",
  ],
  outlook: [
    "Forecasts",
    "Explore a style’s history, forecast, accuracy, and relationships with world context.",
  ],
  about: [
    "About the data",
    "Understand the measurements, source coverage, and limits of this historical study.",
  ],
};
function route() {
  const aliases = {
      forecast: "outlook",
      methods: "outlook",
      models: "outlook",
      context: "outlook",
      world: "outlook",
      chat: "outlook",
      method: "about",
    },
    raw = location.hash.slice(1),
    key = aliases[raw] || (views[raw] ? raw : "start");
  document.body.dataset.page = key;
  for (const section of document.querySelectorAll(".broad-page"))
    section.hidden = section.id !== (key === "outlook" ? "analysis" : key);
  for (const link of document.querySelectorAll("[data-broad-page]")) {
    const active = link.dataset.broadPage === key;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  document.getElementById("broad-view-title").textContent = views[key][0];
  document.getElementById("broad-view-intro").textContent = views[key][1];
  document.title =
    key === "start"
      ? "Fashion Forecaster – Start here"
      : views[key][0] + " – Fashion Forecaster";
  window.dispatchEvent(new Event("fashion-page-change"));
  if (raw === "chat") window.dispatchEvent(new Event("fashion-open-chat"));
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);
route();
