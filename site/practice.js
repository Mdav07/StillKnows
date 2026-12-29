// Answer alone -> ratings -> feedback -> optional hint and one retry.
import { api } from "./api.js";
import { h, s, announce, days, percent, tile } from "./dom.js";
import { brainLayout } from "./brainstage.js";

const ICONS = { right: "M5 13l4 4L19 7", partly: "M6 12h12", notyet: "M12 5v9M12 18v1" };
const verdictIcon = (tone) => s("svg", { viewBox: "0 0 24 24", width: 28, height: 28, "aria-hidden": "true" },
  s("path", { d: ICONS[tone], fill: "none", stroke: "currentColor", "stroke-width": 3, "stroke-linecap": "round", "stroke-linejoin": "round" }));

const CONFIDENCE = [[0, "Pure guess"], [0.25, "Not very sure"], [0.5, "Half sure"], [0.75, "Fairly sure"], [1, "Certain"]];
const JOL = [[0, "No"], [0.25, "Probably not"], [0.5, "Maybe"], [0.75, "Probably"], [1, "Definitely"]];

export async function renderPractice(view) {
  const data = await api.next();
  if (!view.current()) return;
  if (data.done) return renderDone(view, data);
  // state lives for one question, including its single retry
  renderQuestion(view, { q: data.question, mode: data.mode, retry: false, hints: [], hintsLeft: null, misconception: null });
}

function renderDone(view, data) {
  const due = data.next_due_days;
  view.show(h("section", { class: "card" },
    h("h1", { tabindex: "-1" }, "Nothing is due right now"),
    h("p", {}, due === null || due === undefined
      ? "No more reviews are scheduled."
      : `Your next review is due in about ${days(due)}. Waiting is part of the practice.`),
    h("div", { class: "actions" }, h("a", { class: "button primary", href: "#forecast" }, "See what to do next")),
  ));
}

function steps(current) {
  return h("ol", { class: "progress", "aria-label": "Steps for this question" },
    ["Answer alone", "Rate yourself", "See feedback"].map((t, i) =>
      h("li", { "aria-current": i === current ? "step" : null, class: i < current ? "done" : null }, t)));
}

const modeNote = (mode) => mode === "practice" ? null : h("p", { class: "note" },
  h("strong", {}, `${mode === "check28" ? "28" : "7"}-day check. `),
  "Help is off: no hints or explanations. This is the score that counts.");

function scale(name, legend, options) {
  return h("fieldset", {},
    h("legend", {}, legend),
    h("div", { class: "scale" }, options.map(([value, text]) =>
      h("label", {}, h("input", { type: "radio", name, value, required: true }), h("span", {}, text)))));
}

function hintList(state) {
  return state.hints.length
    ? h("div", { class: "note" }, state.hints.map((t, i) => h("p", {}, h("strong", {}, `Hint ${i + 1}: `), t)))
    : null;
}

function confrontation(m) {
  return m ? h("div", { class: "note" },
    h("h2", {}, `A common idea to check: ${m.name}`),
    h("p", {}, m.confrontation)) : null;
}

/** Hint button plus the place its result appears. Only rendered after an attempt. */
function hintControl(view, state) {
  const out = h("div", { "aria-live": "polite" }, hintList(state));
  const button = h("button", { type: "button" }, state.hints.length ? "Another hint" : "Show a hint");
  button.hidden = state.hintsLeft === 0;
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      const res = await api.hint(state.q.id);
      if (!view.current()) return;
      state.hints.push(res.hint);
      state.hintsLeft = res.remaining;
      out.replaceChildren(hintList(state));
      button.textContent = "Another hint";
      button.hidden = res.remaining <= 0;
    } catch (err) {
      out.append(h("p", { class: "error" }, err.message));
    } finally {
      button.disabled = false;
    }
  });
  return { out, button };
}

const BRAIN_NOTE = "Lit: the kinds of thinking this question uses, according to group studies.";
const comeBack = (d) => (d < 1 ? "within a day" : `in ${days(d)}`);

/** The question beside the brain it draws on. */
function withBrain(view, state, card, level = 1, text = BRAIN_NOTE) {
  const layout = brainLayout(view, card);
  layout.light(state.q.brain ?? [], level, text);
  view.show(layout.node);
}

function renderQuestion(view, state) {
  const { q, mode } = state;
  const started = performance.now();
  let answeredAt = null; // response time stops at the last change to the answer, not after the ratings
  const touched = () => { answeredAt = performance.now(); };

  const answer = q.kind === "mc"
    ? h("fieldset", { onchange: touched },
        h("legend", {}, "Your answer"),
        q.choices.map((c) => h("label", { class: "choice" },
          h("input", { type: "radio", name: "answer", value: c.id, required: true }), h("span", {}, c.text))))
    : h("fieldset", {},
        h("legend", {}, h("label", { for: "written" }, "Your answer, in your own words")),
        h("textarea", { id: "written", name: "answer", required: true, maxlength: 2000, oninput: touched }));

  const error = h("p", { class: "error", role: "alert" });
  const submit = h("button", { type: "submit", class: "primary" }, state.retry ? "Submit second try" : "Submit answer");
  const unsure = h("button", { type: "button" }, "I don’t know yet");
  const canHint = state.retry && mode === "practice" && state.canHint;
  const hint = canHint ? hintControl(view, state) : null;

  const form = h("form", { novalidate: true },
    answer,
    scale("confidence", "How sure are you about this answer?", CONFIDENCE),
    scale("jol", "Will you know this next week?", JOL),
    error,
    h("div", { class: "actions" }, submit, unsure, hint?.button));

  unsure.addEventListener("click", async () => {
    unsure.disabled = submit.disabled = true;
    error.textContent = "";
    try {
      const result = await api.attempt({
        question_id: q.id,
        dont_know: true,
        response_s: Math.round((performance.now() - started) / 100) / 10,
      });
      if (view.current()) renderFeedback(view, state, result, true);
    } catch (err) {
      submit.disabled = false;
      if (err.status === 422) {
        unsure.hidden = true; // this server does not take "don't know" yet
        error.textContent = "Please give your best guess instead.";
      } else {
        unsure.disabled = false;
        error.textContent = err.message;
      }
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = new FormData(form);
    const given = String(values.get("answer") ?? "").trim();
    const missing = [
      !given && "an answer",
      !values.has("confidence") && "how sure you are",
      !values.has("jol") && "whether you will know it next week",
    ].filter(Boolean);
    if (missing.length) {
      error.textContent = `Please add ${missing.join(", ")}.`;
      const first = !given ? "[name=answer]" : !values.has("confidence") ? "[name=confidence]" : "[name=jol]";
      form.querySelector(first).focus();
      return;
    }
    error.textContent = "";
    submit.disabled = true;
    try {
      const result = await api.attempt({
        question_id: q.id,
        answer: given,
        confidence: Number(values.get("confidence")),
        jol: Number(values.get("jol")),
        response_s: Math.round(((answeredAt ?? performance.now()) - started) / 100) / 10,
      });
      if (view.current()) renderFeedback(view, state, result);
    } catch (err) {
      error.textContent = err.message;
      submit.disabled = false;
    }
  });

  // The second step lights up once an answer has been given.
  const progress = steps(0);
  answer.addEventListener("input", () => {
    progress.replaceChildren(...steps(1).children);
  }, { once: true });

  withBrain(view, state, h("section", { class: "card" },
    progress,
    h("p", { class: "eyebrow" }, `${q.skill_name}${state.retry ? ", second try" : ""}`),
    modeNote(mode),
    state.retry ? confrontation(state.misconception) : null,
    hint ? hint.out : hintList(state),
    h("h1", { tabindex: "-1" }, q.prompt),
    mode === "practice" && !state.retry ? h("p", { class: "muted small" }, "Answer on your own first. Hints open after you try.") : null,
    form));
}

function halfLifeText(result) {
  const before = result.half_life_before_days;
  const now = result.half_life_days < 1 ? "less than a day" : `about ${days(result.half_life_days)}`;
  if (before === undefined) return now;
  return before === null ? now : `${days(before)} → ${days(result.half_life_days)}`;
}

function renderFeedback(view, state, result, unsure = false) {
  const next = h("button", { type: "button", class: "primary", onclick: () => view.reload() }, "Next question");

  if (state.mode !== "practice") {
    withBrain(view, state, h("section", { class: "card" },
      steps(2),
      modeNote(state.mode),
      h("h1", { tabindex: "-1" }, "Answer recorded"),
      h("p", {}, "No feedback during a check. It counts toward your forecast."),
      h("div", { class: "actions" }, next)));
    return;
  }

  const wrong = result.correct < 1;
  const canRetry = wrong && !state.retry;
  const verdict = unsure ? "Good to know where you are" : !wrong ? "Right" : result.correct > 0 ? "Partly right" : "Not yet";
  state.misconception = result.misconception;
  state.canHint = result.can_hint;

  const hint = result.can_hint ? hintControl(view, state) : null;
  const explanation = !result.explanation ? null
    : canRetry
      ? h("details", {}, h("summary", {}, "Show the full explanation (you may want to retry first)"), h("p", {}, result.explanation))
      : h("div", {}, h("h2", {}, "Explanation"), h("p", {}, result.explanation));
  const retry = canRetry ? h("button", {
    type: "button", class: "primary",
    onclick: () => { state.retry = true; renderQuestion(view, state); },
  }, "Try once more") : null;
  if (retry) next.classList.remove("primary");

  const grader = { llm: "Graded by an AI model, which can make mistakes.", keywords: "Graded by matching key ideas, which can miss things." }[result.grader];

  const tone = unsure ? "partly" : !wrong ? "right" : result.correct > 0 ? "partly" : "notyet";
  const week = result.half_life_days > 0 ? 2 ** (-7 / result.half_life_days) : 0;
  withBrain(view, state, h("section", { class: "card" },
    steps(2),
    h("p", { class: "eyebrow" }, state.q.skill_name),
    h("h1", { tabindex: "-1", class: `verdict ${tone}` }, verdictIcon(tone), verdict),
    h("p", { class: "muted" }, state.q.prompt),
    unsure ? h("p", {}, "Saying “I don’t know” is useful. It is honest information for your forecast, and not knowing yet is where learning starts. Read on, then try again when you are ready.") : null,
    confrontation(result.misconception),
    explanation,
    hint ? hint.out : hintList(state),
    h("dl", { class: "tiles" },
      tile("Come back to this", comeBack(result.next_review_days)),
      tile(result.half_life_before_days === null ? "Likely to last (first estimate)" : "Likely to last", halfLifeText(result))),
    h("p", { class: "small muted" }, "“Likely to last” is the time until your chance of recalling this falls to 50%. The model lengthens it when you come back after a gap and get it right."),
    grader ? h("p", { class: "small muted" }, grader) : null,
    h("div", { class: "actions" }, retry, hint?.button, next)),
  week, `Brightness: ${percent(week).startsWith("under") ? "" : "about "}${percent(week)} chance you still know this in 7 days.`);
  announce(verdict);
}
