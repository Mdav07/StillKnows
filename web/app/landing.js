// First screen: the problem, the way in, and (in demo mode) a labelled sample path.
import { api } from "/api.js";
import { h, percent, days } from "/dom.js";

function learner(student, delay, tone) {
  const recall = percent(student.recall);
  return h("li", { class: `learner ${tone}` },
    h("p", { class: "learner-name" }, h("strong", {}, student.name), ` · ${student.schedule}`),
    h("p", { class: "learner-recall" }, h("strong", {}, recall), ` chance of recall ${days(delay)} later`),
    h("span", { class: "meter", "aria-hidden": "true" }, h("span", { style: `width:${Math.round(student.recall * 100)}%` })),
    h("p", { class: "learner-score" }, `Memory half-life: ${days(student.half_life_days)}`));
}

/** Filled from the server's simulation; stays hidden if that is not available. */
function comparison() {
  const card = h("section", { class: "card", hidden: true, "aria-labelledby": "story-title" });
  api.simulation().then((sim) => {
    const students = sim.students.filter((x) => Number.isFinite(x.recall));
    if (!sim.label || students.length < 2) return;
    const lowest = Math.min(...students.map((x) => x.recall));
    card.append(
      h("h2", { id: "story-title" }, "Same practice questions, different schedule"),
      h("p", { class: "sim-label" }, sim.label),
      h("ul", { class: "learners" },
        students.map((x) => learner(x, sim.delay_days, x.recall === lowest ? "fragile" : "lasting"))));
    card.hidden = false;
  }).catch(() => { /* older server: leave the card out */ });
  return card;
}

const fact = (text, url, source) => h("li", {}, h("p", {}, text),
  h("a", { href: url, target: "_blank", rel: "noopener noreferrer", "aria-label": `${source} (opens in a new tab)` }, source));

const step = (title, text) => h("li", {}, h("h3", {}, title), h("p", {}, text));

export function landing(view, { demo, message, start, sample }) {
  const error = h("p", { class: "error", role: "alert" });
  const progress = h("p", { class: "small muted", role: "status" });
  const yes = h("button", { type: "button", class: "primary" }, "I am 13 or older: start");
  const no = h("button", { type: "button" }, "I am under 13");
  const tour = demo ? h("button", { type: "button" }, "I am 13 or older: load a sample forecast") : null;
  const buttons = [yes, no, tour].filter(Boolean);

  async function run(task) {
    buttons.forEach((b) => { b.disabled = true; });
    error.textContent = "";
    try {
      await task();
    } catch (err) {
      error.textContent = err.message;
      progress.textContent = "";
      buttons.forEach((b) => { b.disabled = false; });
    }
  }
  yes.addEventListener("click", () => run(start));
  tour?.addEventListener("click", () => run(() => sample((text) => { progress.textContent = text; })));
  no.addEventListener("click", () => {
    view.show(h("section", { class: "card" },
      h("h1", { tabindex: "-1" }, "Not yet, sorry"),
      h("p", {}, "StillKnows is for people aged 13 and up. Nothing was saved.")));
  });

  return [
    message ? h("p", { class: "note" }, message) : null,
    h("section", { class: "hero" },
      h("p", { class: "eyebrow" }, "A tutor for force and motion"),
      h("h1", { tabindex: "-1" }, "Same score today. Different memory next week."),
      h("p", { class: "lead" }, "A right answer can hide fragile learning. StillKnows forecasts what you will still know next month, then times your practice to change that forecast."),
      h("div", { class: "actions" }, yes, no),
      h("p", { class: "muted small" }, "You get a random ID, not an account. You can delete your data at any time."),
      error,
      tour ? h("div", { class: "demo-path" },
        h("h2", {}, "Just looking? Take the demo path"),
        h("p", { class: "small" }, "A scripted sample student answers 16 questions on a simulated clock, so you can see a filled forecast and the brain view without waiting days. It is labelled as sample data."),
        h("div", { class: "actions" }, tour),
        progress) : null),
    comparison(),
    h("section", { class: "card" },
      h("h2", {}, "Why this matters"),
      h("ul", { class: "facts" },
        fact("US high school GPA rose from 3.00 to 3.11 between 2009 and 2019, while twelfth-grade math scores fell for students in mid-level and rigorous courses.",
          "https://www.nagb.gov/content/dam/nagb/en/documents/newsroom/press-releases/2022/20220311_NAGB_HSTSpressrelease_vF.pdf", "NAGB 2022"),
        fact("Restudying beat self-testing after five minutes, 83% to 71%. A week later it lost, 40% to 61%.",
          "https://doi.org/10.1111/j.1467-9280.2006.01693.x", "Roediger 2006"),
        fact("An unguarded AI tutor raised practice scores by 48%. Once it was removed, students scored 17% lower than peers who never had it.",
          "https://doi.org/10.1073/pnas.2422633122", "Bastani 2025"))),
    h("section", { class: "card" },
      h("h2", {}, "How a session works"),
      h("ol", { class: "steps" },
        step("Answer alone", "Say how sure you are and whether you will know it next week. Hints open only after you try."),
        step("See the forecast", "For each idea: the chance you still recall it in 7 and 28 days, and when to review."),
        step("Check without help", "At 7 and 28 days, new questions with hints and explanations off. Those are the scores that count.")),
      h("p", { class: "small muted" }, "A 3D view of an average brain shows the networks your questions draw on. It is not your brain, and it stays out of the forecast unless brain wiring proves it predicts better than scrambled wiring."),
      h("p", {}, h("a", { href: "#how" }, "How we know: what is and is not tested"))),
  ];
}
