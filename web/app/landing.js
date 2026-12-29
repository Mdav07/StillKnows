// First screen: the problem, the way in, and (in demo mode) a labelled sample path.
// The opening chart and the comparison come from the server's simulation; the rest works without it.
import { api } from "/api.js";
import { stage } from "/cinema.js";
import { h, s, percent, days } from "/dom.js";

const still = window.matchMedia("(prefers-reduced-motion: reduce)");
const clamp = (v) => Math.min(1, Math.max(0, v));

/** The headline as a picture: both start at 100% today, then the lines part. */
function forgetting(people, span) {
  const W = 460, H = 330, left = 8, right = 104, top = 26, bottom = 34;
  const x = (t) => left + (t / span) * (W - left - right);
  const y = (v) => H - bottom - v * (H - top - bottom);
  const at = (p, t) => 2 ** (-t / p.half_life_days);
  const steps = Array.from({ length: 57 }, (_, i) => (i / 56) * span);
  const lowest = Math.min(...people.map((p) => p.recall));
  return s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Simulated chance of recall over ${span} days. ${people.map((p) => `${p.name}: 100% today, ${percent(at(p, span))} on day ${span}`).join(". ")}.` },
  s("line", { class: "axis", x1: x(0), x2: x(span), y1: y(0), y2: y(0) }),
  s("line", { class: "axis", x1: x(0), x2: x(0), y1: y(0), y2: y(1) }),
  s("text", { x: x(0), y: H - 10 }, "Today"),
  s("text", { x: x(span), y: H - 10, "text-anchor": "end" }, `Day ${Math.round(span)}`),
  s("text", { x: x(0) + 12, y: y(1) - 10 }, "100% chance of recall"),
  people.map((p) => {
    const end = at(p, span);
    return s("g", { class: p.recall === lowest ? "fragile" : "lasting" },
      s("polyline", { points: steps.map((t) => `${x(t).toFixed(1)},${y(at(p, t)).toFixed(1)}`).join(" ") }),
      s("circle", { cx: x(span), cy: y(end), r: 5 }),
      s("text", { class: "end", x: x(span) + 14, y: y(end) + 2 }, percent(end)),
      s("text", { class: "who", x: x(span) + 14, y: y(end) + 20 }, p.name));
  }),
  s("circle", { class: "origin", cx: x(0), cy: y(1), r: 5 }));
}

/** Scroll-linked chapter filled from the server's simulation; hidden if that is unavailable. */
function comparison() {
  const section = h("section", { class: "compare", hidden: true, "aria-labelledby": "story-title" });
  const figure = h("figure", { class: "hero-figure" });
  let update = () => {};
  let inView = () => false;

  api.simulation().then((sim) => {
    const students = sim.students.filter((x) => Number.isFinite(x.recall) && x.half_life_days > 0);
    if (!sim.label || students.length < 2) { figure.hidden = true; return; }
    const span = sim.delay_days;
    const lowest = Math.min(...students.map((x) => x.recall));
    const people = students.slice(0, 2).map((x) => {
      const score = h("strong", { class: "recall" });
      const bar = h("span", {});
      return {
        half: x.half_life_days, score, bar,
        node: h("li", { class: `learner ${x.recall === lowest ? "fragile" : "lasting"}` },
          h("h3", {}, x.name),
          h("p", { class: "learner-schedule" }, x.schedule),
          h("p", { class: "learner-recall" }, score, h("span", {}, "chance of recall")),
          h("span", { class: "meter", "aria-hidden": "true" }, bar),
          h("p", { class: "learner-half" }, `Memory half-life: ${days(x.half_life_days)}`)),
      };
    });
    figure.append(forgetting(students.slice(0, 2), span),
      h("figcaption", {}, `Two made-up students, five right answers each. ${students.slice(0, 2).map((x) => `${x.name}: ${x.schedule.replace(/^5 correct answers /, "")}`).join(". ")}. `,
        h("span", { class: "sim-label" }, sim.label)));
    const day = h("strong", {});
    const slider = h("input", { type: "range", id: "days-later", min: "0", max: String(span), step: "0.1" });
    let shown = null, recalls = [1, 1];
    let picked = null; // the day chosen on the slider, and the scroll position it was chosen at

    function show(value) {
      if (value === shown) return recalls;
      shown = value;
      slider.value = String(value);
      slider.setAttribute("aria-valuetext", `${Math.round(value)} days later`);
      day.textContent = `Day ${Math.round(value)}`;
      recalls = people.map((p) => 2 ** (-value / p.half));
      people.forEach((p, i) => {
        p.score.textContent = percent(recalls[i]);
        p.bar.style.width = `${Math.round(recalls[i] * 100)}%`;
      });
      return recalls;
    }
    slider.addEventListener("input", () => {
      picked = { at: progress(), day: Number(slider.value) };
      show(picked.day);
      if (inView()) stage.set({ memory: recalls });
    });

    /** Scroll position through the chapter, 0 to 1, with a brief hold at each end. */
    function progress() {
      const box = section.getBoundingClientRect();
      return clamp((-box.top / Math.max(1, box.height - window.innerHeight) - 0.08) / 0.75);
    }
    // reduced motion and very short screens do not pin the chapter, so scrolling has no room to move the day
    const pinned = () => !still.matches && section.offsetHeight - window.innerHeight > 200;
    /** Scrolling carries on from a day picked on the slider, and is back in step at either end. */
    function dayAt(at) {
      if (!picked) return pinned() ? at * span : span;
      if (!pinned() || at === picked.at) return picked.day;
      const day = at < picked.at ? picked.day * at / picked.at
        : picked.day + (span - picked.day) * (at - picked.at) / (1 - picked.at);
      if (at === 0 || at === 1) picked = null;
      return day;
    }

    section.append(h("div", { class: "compare-stage" },
      stage.canvas,
      h("header", { class: "compare-head" },
        h("h2", { id: "story-title" }, "Two students, the same five right answers"),
        h("p", { class: "sim-label" }, sim.label)),
      h("ul", { class: "learners" }, people.map((p) => p.node)),
      h("div", { class: "timeline" },
        h("label", { for: "days-later" }, day, h("span", {}, " after the last answer. Scroll, or drag.")),
        slider,
        h("p", { class: "small muted" }, "The glow illustrates the model’s forecast on an average brain. It is not a brain measurement."))));
    section.hidden = false;

    inView = () => {
      const box = section.getBoundingClientRect();
      return box.top < window.innerHeight * 1.5 && box.bottom > 0; // early, so the brains are ready on arrival
    };
    update = () => show(dayAt(progress()));
    update();
    window.dispatchEvent(new Event("scroll"));
  }).catch(() => { figure.hidden = true; /* older server: leave the chapter out */ });

  return { section, figure, inView: () => inView(), update: () => update() };
}

const fact = (figure, text, url, source) => h("li", {},
  h("p", { class: "figure" }, figure),
  h("p", {}, text, " ", h("a", { href: url, target: "_blank", rel: "noopener noreferrer", "aria-label": `${source} (opens in a new tab)` }, source)));

const step = (title, text) => h("li", {}, h("h3", {}, title), h("p", {}, text));

/** Keeps the comparison in step with the scroll position. Returns a function that stops it. */
function direct(hero, story) {
  let queued = 0;
  function frame() {
    queued = 0;
    if (!hero.isConnected) return;
    const memory = story.update(); // off screen too, so a fast scroll never leaves a stale day
    stage.set(story.inView() ? { mode: "compare", memory } : { mode: "off" });
  }
  const request = () => { if (!queued) queued = requestAnimationFrame(frame); };
  window.addEventListener("scroll", request, { passive: true });
  window.addEventListener("resize", request);
  still.addEventListener("change", request);
  request();
  return () => {
    window.removeEventListener("scroll", request);
    window.removeEventListener("resize", request);
    still.removeEventListener("change", request);
    cancelAnimationFrame(queued);
  };
}

export function landing(view, { demo, message, start, sample }) {
  const error = h("p", { class: "error", role: "alert" });
  const progress = h("p", { class: "small muted", role: "status" });
  const yes = h("button", { type: "button", class: "primary" }, "I am 13 or older: start");
  const no = h("button", { type: "button" }, "I am under 13");
  const tour = demo ? h("button", { type: "button", class: "demo-button" }, "I am 13 or older: load a sample forecast") : null;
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

  const story = comparison();
  const hero = h("section", { class: "hero" },
    h("div", { class: "hero-copy" },
      h("p", { class: "eyebrow" }, "A tutor for force and motion"),
      h("h1", { tabindex: "-1" }, "Same score today. Different memory next week."),
      h("p", { class: "lead" }, "A right answer can hide fragile learning. StillKnows forecasts what you will still know next month, and suggests when to practise again."),
      h("div", { class: "actions" }, yes, no),
      h("p", { class: "muted small" }, "You get a random ID, not an account. You can delete your data at any time."),
      error,
      tour ? h("div", { class: "demo-path" },
        h("p", { class: "small" }, h("strong", {}, "Just looking? "),
          "A scripted sample student answers 16 questions on a simulated clock. It is labelled as sample data."),
        tour,
        progress) : null),
    story.figure);
  const leave = direct(hero, story);
  view.onLeave(leave);

  no.addEventListener("click", () => {
    leave();
    stage.set({ mode: "off" });
    view.show(h("section", { class: "card gate" },
      h("h1", { tabindex: "-1" }, "Not yet, sorry"),
      h("p", {}, "StillKnows is for people aged 13 and up. Nothing was saved.")));
  });

  return [
    message ? h("p", { class: "note flash" }, message) : null,
    hero,
    story.section,
    h("section", { class: "chapter" },
      h("h2", { class: "chapter-title" }, "Why this matters"),
      h("ul", { class: "facts" },
        fact("3.00 → 3.11", "US high school GPA rose between 2009 and 2019, while twelfth-grade math scores fell for students in mid-level and rigorous courses.",
          "https://www.nagb.gov/content/dam/nagb/en/documents/newsroom/press-releases/2022/20220311_NAGB_HSTSpressrelease_vF.pdf", "NAGB 2022"),
        fact("40% vs 61%", "Restudying beat self-testing after five minutes, 83% to 71%. A week later it lost, 40% to 61%.",
          "https://doi.org/10.1111/j.1467-9280.2006.01693.x", "Roediger 2006"),
        fact("−17%", "An unguarded AI tutor raised practice scores by 48%. Once it was removed, students scored 17% lower than peers who never had it.",
          "https://doi.org/10.1073/pnas.2422633122", "Bastani 2025"))),
    h("section", { class: "chapter" },
      h("h2", { class: "chapter-title" }, "How a session works"),
      h("ol", { class: "steps" },
        step("Answer alone", "Say how sure you are and whether you will know it next week. Hints open only after you try."),
        step("See the forecast", "For each idea: the chance you still recall it in 7 and 28 days, and when to review."),
        step("Check without help", "At 7 and 28 days, new questions with hints and explanations off. Those are the scores that count.")),
      h("p", { class: "small muted footnote" }, "A 3D view of an average brain shows the networks your questions draw on. It is not your brain, and it stays out of the forecast unless brain wiring proves it predicts better than scrambled wiring."),
      h("p", { class: "footnote" }, h("a", { href: "#how" }, "How we know: what is and is not tested"))),
  ];
}
