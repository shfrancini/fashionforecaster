// AI-assisted implementation; see ATTRIBUTION.md.
import { dateTickIndices } from "./chart-axis.mjs";
import { fitWindow, zoomWindow, panWindow } from "./chart-window.mjs";
const states = new WeakMap();
let serial = 0;
export function plot(container, months, series, label) {
  const key = label + "|" + months.join(","),
    previous = states.get(container);
  const state =
    previous?.key === key
      ? previous
      : { key, view: fitWindow(months.length), id: "chart-clip-" + ++serial };
  states.set(container, state);
  const ns = "http://www.w3.org/2000/svg",
    toolbar = document.createElement("div");
  toolbar.className = "chart-toolbar";
  toolbar.setAttribute("role", "group");
  toolbar.setAttribute("aria-label", label + " chart controls");
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 1000 340");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", label);
  svg.style.touchAction = "pan-y";
  const range = document.createElement("span");
  range.className = "chart-range";
  range.setAttribute("role", "status");
  const buttons = [];
  const button = (text, title, action) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    b.title = title;
    b.setAttribute("aria-label", title);
    b.onclick = () => {
      action();
      draw();
    };
    toolbar.append(b);
    buttons.push(b);
    return b;
  };
  button(
    "+",
    "Zoom in",
    () => (state.view = zoomWindow(months.length, state.view, 0.5)),
  );
  button(
    "−",
    "Zoom out",
    () => (state.view = zoomWindow(months.length, state.view, 2)),
  );
  button(
    "‹",
    "View earlier months",
    () => (state.view = panWindow(months.length, state.view, -1)),
  );
  button(
    "›",
    "View later months",
    () => (state.view = panWindow(months.length, state.view, 1)),
  );
  button(
    "⌂",
    "Reset chart view",
    () => (state.view = fitWindow(months.length)),
  );
  const forecast = series.find((s) => s.connect && s.values.size > 1);
  if (forecast)
    button("Forecast period", "Zoom to the forecast period", () => {
      const origin = months.indexOf([...forecast.values.keys()][0]);
      state.view = fitWindow(
        months.length,
        Math.max(0, origin - 2),
        months.length - 1,
      );
    });
  toolbar.append(range);
  container.replaceChildren(toolbar, svg);
  const add = (name, attrs, text, parent = svg) => {
    const e = document.createElementNS(ns, name);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (text !== undefined) e.textContent = text;
    parent.append(e);
    return e;
  };
  function draw() {
    svg.replaceChildren();
    const { start, end } = state.view,
      visible = months.slice(start, end + 1);
    const values = series.flatMap((s) =>
      visible.map((m) => s.values.get(m)).filter(Number.isFinite),
    );
    const peak = Math.max(0, ...values),
      ceiling = Math.min(100, Math.max(5, Math.ceil(peak / 5) * 5));
    const x = (i) => 48 + ((i - start) * 928) / Math.max(1, end - start),
      y = (v) => 294 - (v * 250) / ceiling;
    const clip = add("clipPath", { id: state.id }, undefined, add("defs", {}));
    add("rect", { x: 46, y: 40, width: 934, height: 257 }, undefined, clip);
    for (const tick of [
      0,
      ceiling / 4,
      ceiling / 2,
      (3 * ceiling) / 4,
      ceiling,
    ]) {
      add("line", {
        x1: 48,
        x2: 976,
        y1: y(tick),
        y2: y(tick),
        stroke: "#e5eaf0",
      });
      add(
        "text",
        {
          x: 36,
          y: y(tick) + 4,
          "text-anchor": "end",
          fill: "#66758a",
          "font-size": 11,
        },
        Number(tick.toFixed(2)),
      );
    }
    for (const i of dateTickIndices(visible.length))
      add(
        "text",
        {
          x: x(start + i),
          y: 320,
          "text-anchor":
            i === 0 ? "start" : i === visible.length - 1 ? "end" : "middle",
          fill: "#66758a",
          "font-size": 11,
        },
        visible[i].slice(0, 7),
      );
    const group = add("g", { "clip-path": "url(#" + state.id + ")" });
    for (const s of series) {
      let path = "",
        connected = false;
      months.forEach((m, i) => {
        const v = s.values.get(m);
        if (!Number.isFinite(v)) {
          if (!s.connect) connected = false;
          return;
        }
        path +=
          (connected ? "L" : "M") + x(i).toFixed(2) + "," + y(v).toFixed(2);
        connected = true;
      });
      add(
        "path",
        {
          d: path,
          fill: "none",
          stroke: s.color,
          "stroke-width": 2,
          "stroke-dasharray": s.dash || "",
        },
        undefined,
        group,
      );
      const points = [...s.values].filter(
        ([m, v]) =>
          Number.isFinite(v) &&
          months.indexOf(m) >= start &&
          months.indexOf(m) <= end,
      );
      if (points.length) {
        const [m, v] = points.at(-1);
        add(
          "circle",
          { cx: x(months.indexOf(m)), cy: y(v), r: 3.5, fill: s.color },
          undefined,
          group,
        );
      }
    }
    range.textContent = visible.length
      ? visible[0].slice(0, 7) + " – " + visible.at(-1).slice(0, 7)
      : "No observations";
    buttons[0].disabled = end - start <= Math.min(2, months.length - 1);
    buttons[1].disabled = start === 0 && end === months.length - 1;
    buttons[2].disabled = start === 0;
    buttons[3].disabled = end === months.length - 1;
    buttons[4].disabled = start === 0 && end === months.length - 1;
  }
  let drag = null;
  svg.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    drag = { x: e.clientX, view: { ...state.view } };
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const width = svg.getBoundingClientRect().width * 0.928,
      shift = Math.round(
        ((drag.x - e.clientX) / width) * (drag.view.end - drag.view.start),
      );
    state.view = fitWindow(
      months.length,
      drag.view.start + shift,
      drag.view.end + shift,
    );
    draw();
  });
  const endDrag = () => (drag = null);
  svg.addEventListener("pointerup", endDrag);
  svg.addEventListener("pointercancel", endDrag);
  svg.addEventListener("dblclick", () => {
    state.view = fitWindow(months.length);
    draw();
  });
  draw();
}
