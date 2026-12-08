// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import { fitWindow, zoomWindow, panWindow } from "../web/chart-window.mjs";
import { plot } from "../web/interactive-chart.mjs";
test("zoom and pan keep the time window in bounds and preserve its width", () => {
  for (let count = 1; count < 300; count++) {
    const full = fitWindow(count),
      zoom = zoomWindow(count, full, 0.5);
    for (const view of [
      zoom,
      panWindow(count, zoom, -100),
      panWindow(count, zoom, 100),
      zoomWindow(count, zoom, 2),
    ]) {
      assert.ok(view.start >= 0);
      assert.ok(view.end < count);
      assert.ok(view.end >= view.start);
    }
    assert.equal(
      panWindow(count, zoom, -100).end - panWindow(count, zoom, -100).start,
      zoom.end - zoom.start,
    );
  }
});
class Element {
  constructor(tag) {
    this.tag = tag;
    this.children = [];
    this.attrs = {};
    this.style = {};
    this.events = {};
  }
  append(...nodes) {
    this.children.push(...nodes);
  }
  setAttribute(k, v) {
    this.attrs[k] = String(v);
  }
  getAttribute(k) {
    return this.attrs[k];
  }
  replaceChildren(...nodes) {
    this.children = [...nodes];
  }
  addEventListener(k, v) {
    this.events[k] = v;
  }
}
test("forecast focus, zoom, reveal rerender and Home preserve the numerical forecast", () => {
  const original = globalThis.document;
  globalThis.document = {
    createElement: (t) => new Element(t),
    createElementNS: (_, t) => new Element(t),
  };
  try {
    const months = Array.from({ length: 37 }, (_, i) =>
      new Date(Date.UTC(2020, i, 1)).toISOString().slice(0, 10),
    );
    const container = new Element("div"),
      actual = {
        color: "#182338",
        values: new Map(months.slice(0, -1).map((m) => [m, 27])),
      },
      forecast = {
        connect: true,
        color: "#78899e",
        values: new Map([
          [months[35], 27],
          [months[36], 28.2],
        ]),
      };
    plot(container, months, [actual, forecast], "Skinny Jeans");
    const status = () => container.children[0].children.at(-1).textContent;
    const click = (label) =>
      container.children[0].children
        .find((b) => b.attrs["aria-label"] === label)
        .onclick();
    assert.equal(status(), "2020-01 – 2023-01");
    click("Zoom to the forecast period");
    assert.equal(status(), "2022-10 – 2023-01");
    actual.values.set(months[36], 28);
    plot(container, months, [actual, forecast], "Skinny Jeans");
    assert.equal(status(), "2022-10 – 2023-01");
    assert.equal(forecast.values.get(months[36]), 28.2);
    click("Reset chart view");
    assert.equal(status(), "2020-01 – 2023-01");
    click("Zoom in");
    assert.equal(status(), "2021-07 – 2023-01");
    click("View earlier months");
    assert.equal(status(), "2020-10 – 2022-04");
  } finally {
    globalThis.document = original;
  }
});
