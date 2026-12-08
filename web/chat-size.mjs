// AI-assisted implementation; see ATTRIBUTION.md.
export function fitChatSize(
  width,
  height,
  viewportWidth,
  viewportHeight,
  right = 24,
  bottom = 24,
) {
  const maxWidth = Math.max(1, viewportWidth - right - 12),
    maxHeight = Math.max(1, viewportHeight - bottom - 12);
  return {
    width: Math.min(maxWidth, Math.max(Math.min(320, maxWidth), width)),
    height: Math.min(maxHeight, Math.max(Math.min(460, maxHeight), height)),
  };
}
export function enableChatSizing(panel, handle, expand) {
  let drag = null,
    previous = null,
    expanded = false;
  const current = () => {
    const r = panel.getBoundingClientRect();
    return { width: r.width, height: r.height };
  };
  function apply(width, height) {
    const css = getComputedStyle(panel),
      size = fitChatSize(
        width,
        height,
        innerWidth,
        innerHeight,
        parseFloat(css.right) || 0,
        parseFloat(css.bottom) || 0,
      );
    panel.style.width = size.width + "px";
    panel.style.height = size.height + "px";
  }
  function expansion(value) {
    expanded = value;
    expand.setAttribute(
      "aria-label",
      value ? "Restore chat size" : "Expand chat",
    );
    expand.setAttribute("aria-pressed", String(value));
    expand.textContent = value ? "⤡" : "⤢";
  }
  expand.addEventListener("click", () => {
    if (expanded) {
      apply(previous.width, previous.height);
      expansion(false);
    } else {
      previous = current();
      apply(800, 850);
      expansion(true);
    }
  });
  handle.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    drag = { x: event.clientX, y: event.clientY, ...current() };
    handle.setPointerCapture(event.pointerId);
    panel.classList.add("chat-resizing");
    event.preventDefault();
  });
  handle.addEventListener("pointermove", (event) => {
    if (!drag) return;
    apply(
      drag.width + drag.x - event.clientX,
      drag.height + drag.y - event.clientY,
    );
    expansion(false);
  });
  const stop = () => {
    drag = null;
    panel.classList.remove("chat-resizing");
  };
  handle.addEventListener("pointerup", stop);
  handle.addEventListener("pointercancel", stop);
  handle.addEventListener("lostpointercapture", stop);
  handle.addEventListener("keydown", (event) => {
    if (
      !["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(event.key)
    )
      return;
    event.preventDefault();
    const size = current(),
      step = event.shiftKey ? 40 : 20;
    apply(
      size.width +
        (event.key === "ArrowLeft"
          ? step
          : event.key === "ArrowRight"
            ? -step
            : 0),
      size.height +
        (event.key === "ArrowUp"
          ? step
          : event.key === "ArrowDown"
            ? -step
            : 0),
    );
    expansion(false);
  });
  window.addEventListener("resize", () => {
    if (panel.hidden) return;
    const size = current();
    apply(size.width, size.height);
  });
}
