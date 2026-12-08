// AI-assisted implementation; see ATTRIBUTION.md.
import { focusedAnswer } from "./focused-chat.mjs";
import { enableChatSizing } from "./chat-size.mjs";
import { displayText } from "./display.mjs";
import { namedStyle, calculatedAnswer } from "./overview-chat.mjs";
// Local grounded style assistant.
const el = (id) => document.getElementById(id);
let session = null,
  pending = false,
  selectionKey = "",
  assistantReady = false;
const form = el("broad-chat-form"),
  conversation = el("broad-conversation"),
  status = el("broad-chat-status");
function message(title, text) {
  const box = document.createElement("article");
  box.className = "broad-message";
  const heading = document.createElement("h3");
  heading.textContent = title;
  box.append(heading);
  if (text) {
    const p = document.createElement("p");
    p.textContent = displayText(text);
    box.append(p);
  }
  conversation.append(box);
  requestAnimationFrame(() => {
    conversation.scrollTop = conversation.scrollHeight;
  });
  return box;
}
async function check() {
  if (window.fashionForecastSnapshot) {
    assistantReady = true;
    status.textContent = "";
    el("broad-send").disabled = false;
    return;
  }
  if (el("attribute").value === "all" && window.fashionChatEvidence) {
    assistantReady = true;
    status.textContent = "";
    el("broad-send").disabled = false;
    return;
  }
  try {
    const r = await fetch("/api/broad-chat/status");
    if (!r.ok) throw Error();
    const s = await r.json();
    const configResponse = await fetch("data/active-study.json");
    const config = configResponse.ok
      ? await configResponse.json()
      : { payload: "unified-styles.json" };
    assistantReady =
      !!el("value").value &&
      s.dataset_file === config.payload &&
      (config.payload !== "unified-styles.json" ||
        (s.api_version === "unified-v8" &&
          s.payload_sha256 ===
            window.fashionChatEvidence?.assessments.payload_sha256));
    status.textContent = !el("value").value
      ? "Loading the style choices…"
      : assistantReady
        ? ""
        : "The app server needs to restart for this dataset. Run the latest local app before asking questions.";
    el("broad-send").disabled = !assistantReady;
    if (el("attribute").value === "all" && window.fashionChatEvidence) {
      assistantReady = true;
      status.textContent = "";
      el("broad-send").disabled = false;
    }
  } catch {
    assistantReady = false;
    el("broad-send").disabled = true;
    status.textContent =
      "Chat needs the local app server. Start python3 src/run_app.py; the style charts still work without it.";
  }
}
async function ask(question) {
  if (pending || !question.trim()) return;
  const evidence = window.fashionChatEvidence;
  if (evidence) {
    const all = el("attribute").value === "all",
      named = all ? namedStyle(evidence.data, question) : null;
    if (named) {
      evidence.chooseStyle(named.id);
      session = null;
      selectionKey = "";
    }
    const selectedId =
      el("attribute").value === "all" ? null : el("value").value;
    const paragraphs =
      (selectedId
        ? focusedAnswer(evidence.data, question, {
            styleId: selectedId,
            horizon: Number(el("horizon").value),
            approach: el("approach").value,
            origin: el("forecast-from").value,
            revealed: window.fashionForecastSnapshot?.revealed || false,
          })
        : null) ||
      calculatedAnswer(
        evidence.data,
        evidence.assessments,
        question,
        Number(el("horizon").value),
        el("approach").value,
        el("attribute").value === "all" ? null : el("value").value,
        evidence.relationships,
      );
    if (paragraphs) {
      session = null;
      selectionKey = "";
      message("You", question);
      const box = message("Calculated from saved evidence", ""),
        calculations = document.createElement("details"),
        calculationTitle = document.createElement("summary");
      calculationTitle.textContent = "See calculations and checks";
      calculations.append(calculationTitle);
      for (const item of paragraphs) {
        const p = document.createElement("p");
        p.textContent = displayText(item.text);
        (item.detail ? calculations : box).append(p);
      }
      if (calculations.children.length > 1) box.append(calculations);
      const details = document.createElement("details"),
        summary = document.createElement("summary");
      summary.textContent = "Saved evidence";
      details.append(summary);
      for (const path of [...new Set(paragraphs.map((p) => p.source))]) {
        const p = document.createElement("p"),
          link = document.createElement("a");
        link.href = path;
        link.textContent = path.includes("relationship")
          ? "Calculated relationships and statistical checks"
          : path.includes("assessments")
            ? "Saved forecast assessments"
            : "Saved observations, source coverage and model results";
        link.target = "_blank";
        link.rel = "noopener";
        p.append(link);
        details.append(p);
      }
      box.append(details);
      el("broad-question").value = "";
      return;
    }
  }
  if (!assistantReady) {
    await check();
    if (!assistantReady) return;
  }
  const context = {
    style_id: el("value").value,
    horizon: Number(el("horizon").value),
    approach: el("approach").value,
  };
  const key = JSON.stringify(context);
  for (const id of ["attribute", "value", "horizon", "approach"])
    el(id).disabled = true;
  if (selectionKey && selectionKey !== key) {
    session = null;
    message(
      "Selection changed",
      "Starting a new conversation for the selected style, model and horizon.",
    );
  }
  selectionKey = key;
  pending = true;
  el("broad-send").disabled = true;
  message("You", question);
  const reply = message(
    "Style assistant",
    "Looking up the selected style’s evidence…",
  );
  el("broad-question").value = "";
  const controller = new AbortController(),
    timer = setTimeout(() => controller.abort(), 135000);
  try {
    const r = await fetch("/api/broad-chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      body: JSON.stringify({
        question,
        context: session ? {} : context,
        session_id: session,
      }),
    });
    if (!r.ok) {
      const error = await r.json().catch(() => ({}));
      throw Error(
        error.error ||
          "The local chat server could not answer. Please try again.",
      );
    }
    const data = await r.json();
    session = data.session_id;
    window.dispatchEvent(
      new CustomEvent("fashion-chat-context", { detail: data.context }),
    );
    selectionKey = JSON.stringify({
      style_id: el("value").value,
      horizon: Number(el("horizon").value),
      approach: el("approach").value,
    });
    reply.querySelector("p").remove();
    if (data.measurement_notes?.length) {
      const box = document.createElement("aside");
      box.className = "table-note";
      const heading = document.createElement("h4");
      heading.textContent = "What these numbers mean";
      box.append(heading);
      for (const item of data.measurement_notes) {
        const p = document.createElement("p");
        p.textContent = displayText(item.text);
        box.append(p);
        if (item.source_url) {
          const a = document.createElement("a");
          a.textContent = "Google’s explanation of the scale";
          a.href = item.source_url;
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          box.append(a);
        }
      }
      reply.append(box);
    }
    if (data.answer) {
      for (const paragraph of data.answer.paragraphs) {
        const p = document.createElement("p");
        p.textContent = displayText(paragraph.text);
        reply.append(p);
        const cited = document.createElement("p");
        cited.className = "table-note";
        cited.textContent =
          "Sources: " +
          paragraph.sources
            .map((id) => {
              const i = data.sources.findIndex((s) => s.id === id);
              return i < 0 ? "?" : "[" + (i + 1) + "]";
            })
            .join(" ");
        reply.append(cited);
      }
    } else {
      const p = document.createElement("p");
      p.textContent =
        "The AI answer is unavailable. The matching saved evidence is shown below; these excerpts are not a generated response.";
      reply.append(p);
    }
    const note = document.createElement("p");
    note.className = "table-note";
    note.textContent = data.notice;
    reply.append(note);
    const details = document.createElement("details"),
      summary = document.createElement("summary");
    summary.textContent = "Evidence used (" + data.sources.length + " sources)";
    details.append(summary);
    data.sources.forEach((source, i) => {
      const h = document.createElement("h3");
      h.textContent = "[" + (i + 1) + "] " + displayText(source.title);
      const quote = document.createElement("blockquote");
      quote.textContent = displayText(source.text);
      const path = document.createElement("p");
      path.className = "table-note";
      path.textContent = "Saved " + source.kind + " evidence";
      details.append(h, quote, path);
    });
    if (!data.answer) details.open = true;
    reply.append(details);
  } catch (error) {
    const failure = document.createElement("p");
    reply.append(failure);
    failure.textContent =
      error.name === "AbortError"
        ? "The local model took too long. Try a shorter question, or restart the local app."
        : error.message;
  } finally {
    requestAnimationFrame(() => {
      conversation.scrollTop = conversation.scrollHeight;
    });
    clearTimeout(timer);
    pending = false;
    el("broad-send").disabled = false;
    for (const id of ["attribute", "value", "horizon", "approach"])
      el(id).disabled = false;
  }
}
form.addEventListener("submit", (event) => {
  event.preventDefault();
  ask(el("broad-question").value);
});
el("broad-question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!pending && el("broad-question").value.trim()) form.requestSubmit();
  }
});
document
  .querySelectorAll("[data-question]")
  .forEach((button) =>
    button.addEventListener("click", () => ask(button.dataset.question)),
  );
el("broad-clear").addEventListener("click", async () => {
  if (pending) return;
  if (session) {
    try {
      await fetch("/api/chat/clear", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: session }),
      });
    } catch {}
  }
  session = null;
  selectionKey = "";
  conversation.replaceChildren();
});
function selectionChanged() {
  const all = el("attribute").value === "all";
  const buttons = [...document.querySelectorAll("[data-question]")],
    labels = all
      ? [
          "Which relationships are strongest?",
          "What changes are projected?",
          "Does world context improve accuracy?",
        ]
      : [
          "Explain this style’s outlook",
          "Which relationships are strongest?",
          "How reliable is it?",
        ],
    questions = all
      ? [
          "Which styles have the strongest correlation with economic or geopolitical indicators?",
          "What changes are projected across all styles?",
          "Does world context improve accuracy?",
        ]
      : [
          "What changed in this style, and what is its outlook?",
          "Which indicators have the strongest correlation with this style?",
          "How much should I trust this forecast?",
        ];
  buttons.forEach((b, i) => {
    b.textContent = labels[i];
    b.dataset.question = questions[i];
  });
  el("broad-question").placeholder = all
    ? "For example: Does world context improve accuracy across the datasets?"
    : "For example: What does the forecast mean for this style?";
  check();
}
window.addEventListener("fashion-selection-change", selectionChanged);
window.addEventListener("fashion-data-ready", selectionChanged);
check();

const launcher = el("chat-launcher"),
  panel = el("chat-panel");
function openChat() {
  panel.hidden = false;
  launcher.setAttribute("aria-expanded", "true");
  launcher.hidden = true;
  el("broad-question").focus({ preventScroll: true });
  check();
}
function closeChat() {
  panel.hidden = true;
  launcher.hidden = false;
  launcher.setAttribute("aria-expanded", "false");
  launcher.focus();
}
launcher.addEventListener("click", openChat);
el("chat-close").addEventListener("click", closeChat);
panel.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    event.preventDefault();
    closeChat();
  }
});
window.addEventListener("fashion-open-chat", openChat);
if (location.hash === "#chat") openChat();

enableChatSizing(panel, el("chat-resize"), el("chat-expand"));
