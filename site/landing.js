// First screen: the problem, the way in, and (in demo mode) a labelled sample path.
// Told in scroll chapters over the 3D backdrop; all the content works without it.
import { api } from "./api.js";
import { stage } from "./cinema.js";
import { h, percent, days } from "./dom.js";

const still = window.matchMedia("(prefers-reduced-motion: reduce)");
const clamp = (v) => Math.min(1, Math.max(0, v));

/** Scroll-linked chapter filled from the server's simulation; hidden if that is unavailable. */
function comparison() {
  const section = h("section", { class: "compare", hidden: true, "aria-labelledby": "story-title" });
  let update = () => {};
  let inView = () => false;

  api.simulation().then((sim) => {
    const students = sim.students.filter((x) => Number.isFinite(x.recall) && x.half_life_days > 0);
    if (!sim.label || students.length < 2) return;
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
    const day = h("strong", {});
    const slider = h("input", { type: "range", id: "days-later", min: "0", max: String(span), step: "0.1" });
    let shown = 0;

    function show(value) {
      shown = value;
      slider.value = String(value);
      slider.setAttribute("aria-valuetext", `${Math.round(value)} days later`);
      day.textContent = `Day ${Math.round(value)}`;
      const recalls = people.map((p) => 2 ** (-value / p.half));
      people.forEach((p, i) => {
        p.score.textContent = percent(recalls[i]);
        p.bar.style.width = `${Math.round(recalls[i] * 100)}%`;
      });
      return recalls;
    }
    slider.addEventListener("input", () => {
      const recalls = show(Number(slider.value));
      stage.set({ memory: recalls });
    });

    section.append(h("div", { class: "compare-stage" },
      h("header", { class: "compare-head" },
        h("h2", { id: "story-title" }, "Two students, the same five right answers"),
        h("p", { class: "sim-label" }, sim.label)),
      h("ul", { class: "learners" }, people.map((p) => p.node)),
      h("div", { class: "timeline" },
        h("label", { for: "days-later" }, day, h("span", {}, " after the last answer")),
        slider,
        h("p", { class: "small muted" }, "The glow illustrates the model’s forecast on an average brain. It is not a brain measurement."))));
    section.hidden = false;

    inView = () => {
      const box = section.getBoundingClientRect();
      return box.top < window.innerHeight * 0.45 && box.bottom > window.innerHeight * 0.75;
    };
    update = () => {
      const box = section.getBoundingClientRect();
      const travel = Math.max(1, box.height - window.innerHeight);
      // hold briefly at day 0 and at the end
      const recalls = show(still.matches ? span : clamp((-box.top / travel - 0.08) / 0.75) * span);
      return recalls;
    };
    show(shown);
    window.dispatchEvent(new Event("scroll"));
  }).catch(() => { /* older server: leave the chapter out */ });

  return { section, inView: () => inView(), update: () => update() };
}

const fact = (figure, text, url, source) => h("li", { class: "card" },
  h("p", { class: "figure" }, figure),
  h("p", {}, text),
  h("a", { href: url, target: "_blank", rel: "noopener noreferrer", "aria-label": `${source} (opens in a new tab)` }, source));

/** Drives the backdrop from the scroll position. Returns a function that stops it. */
function direct(hero, story, finale) {
  let queued = 0;
  function frame() {
    queued = 0;
    if (!hero.isConnected) return;
    const opening = hero.getBoundingClientRect().bottom > window.innerHeight * 0.55;
    const closing = finale.getBoundingClientRect().top < window.innerHeight * 0.5;
    if (opening || closing) {
      stage.set({ mode: "hero", fade: 1, memory: [1, 1] });
    } else if (story.inView()) {
      stage.set({ mode: "compare", fade: 1, memory: story.update() });
    } else {
      stage.set({ mode: "ambient", fade: 0.16, memory: [1, 1] });
    }
  }
  const request = () => { if (!queued) queued = requestAnimationFrame(frame); };
  window.addEventListener("scroll", request, { passive: true });
  window.addEventListener("resize", request);
  request();
  return () => {
    window.removeEventListener("scroll", request);
    window.removeEventListener("resize", request);
    cancelAnimationFrame(queued);
  };
}

/** The app in three screens: the picture stays put while the steps scroll past. */
function tour() {
  const shots = [
    ["Answer alone", "You answer first, then say how sure you are. Hints open only after you try.",
      "./shots/question.png", "A practice question beside the 3D brain, with an answer box and a sureness scale"],
    ["Get your next steps", "For each idea you see what to do, when, and the reason. The brain glows with the chance you still know it.",
      "./shots/dashboard.png", "The What to do next screen: three numbered instructions beside the 3D brain"],
    ["Check without help", "After 7 and 28 days you get new questions with hints and explanations off. Those are the scores that count.",
      "./shots/check.png", "A 7-day check question with help switched off"],
  ];
  const pictures = shots.map(([, , src, alt], i) => h("img", { src, alt, loading: "lazy", width: 1440, height: 900, class: i ? null : "on" }));
  const steps = shots.map(([title, text, src, alt], i) => h("li", {},
    h("h3", {}, title), h("p", {}, text),
    h("img", { class: "tour-inline", src, alt, loading: "lazy", width: 1440, height: 900 })));
  const watch = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const at = steps.indexOf(entry.target);
      pictures.forEach((img, i) => img.classList.toggle("on", i === at));
    }
  }, { rootMargin: "-45% 0px -45% 0px" });
  steps.forEach((li) => watch.observe(li));
  return {
    stop: () => watch.disconnect(),
    node: h("section", { class: "chapter" },
      h("h2", { class: "chapter-title" }, "What you do in StillKnows"),
      h("div", { class: "tour" },
        h("ol", { class: "tour-steps" }, steps),
        h("div", { class: "tour-figure", "aria-hidden": "true" }, pictures))),
  };
}

export function landing(view, { demo, hosted, message, start, sample }) {
  const error = h("p", { class: "error", role: "alert" });
  const progress = h("p", { class: "small muted", role: "status" });
  const watchButton = demo ? h("button", { type: "button", class: "primary" }, "View the simulation") : null;
  const tryButton = h("button", { type: "button", class: demo ? null : "primary" }, demo ? "Try the demo" : "Start");
  const no = h("button", { type: "button", class: "link-button" }, "I am under 13");
  const repo = "https://github.com/rajarshi51382/StillKnows#run-it";
  const buttons = [watchButton, tryButton, no].filter(Boolean);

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
  tryButton.addEventListener("click", () => run(start));
  watchButton?.addEventListener("click", () => run(() => sample((text) => { progress.textContent = text; })));

  // Closing section: the two ways in. The age line stands in for the old age buttons.
  const finale = h("section", { class: "hero finale" },
    h("div", { class: "hero-copy" },
      h("h2", {}, "See it for yourself"),
      watchButton ? h("p", { class: "lead" }, "The simulation opens a sample student who has already answered 16 questions, so there is nothing to fill in. It is labelled as sample data.") : null,
      h("p", { class: "lead" }, hosted ? "This hosted copy shows the sample only. To answer questions yourself, run the app on your own computer."
        : demo ? "Or try it yourself: answer a few questions and get your own next steps." : "Answer a few questions and get your own next steps."),
      h("div", { class: "actions" }, watchButton, hosted ? h("a", { class: "button", href: repo }, "Run it yourself (GitHub)") : tryButton),
      progress,
      error,
      h("p", { class: "muted small" }, "StillKnows is for ages 13 and up. Choosing either button says you are 13 or older. You get a random ID, not an account, and can delete your data at any time."),
      no));

  const to = (node) => () => node.scrollIntoView({ behavior: still.matches ? "auto" : "smooth" });
  const story = comparison();
  const screens = tour();
  const why = h("section", { class: "chapter" },
    h("h2", { class: "chapter-title" }, "Why this matters"),
    h("ul", { class: "trio" },
      fact("3.00 → 3.11", "US high school GPA rose between 2009 and 2019, while twelfth-grade math scores fell for students in mid-level and rigorous courses.",
        "https://www.nagb.gov/content/dam/nagb/en/documents/newsroom/press-releases/2022/20220311_NAGB_HSTSpressrelease_vF.pdf", "NAGB 2022"),
      fact("40% vs 61%", "Restudying beat self-testing after five minutes, 83% to 71%. A week later it lost, 40% to 61%.",
        "https://doi.org/10.1111/j.1467-9280.2006.01693.x", "Roediger 2006"),
      fact("−17%", "An unguarded AI tutor raised practice scores by 48%. Once it was removed, students scored 17% lower than peers who never had it.",
        "https://doi.org/10.1073/pnas.2422633122", "Bastani 2025")));

  const hero = h("section", { class: "hero" },
    h("div", { class: "hero-copy" },
      h("h1", { tabindex: "-1" }, "Same score today. ", h("em", {}, "Different memory"), " next week."),
      h("p", { class: "lead" }, "A right answer today can be gone next week. StillKnows shows which ideas in force and motion you are likely to lose, then tells you what to practise, when, and why."),
      h("div", { class: "actions" },
        h("button", { type: "button", class: "primary", onclick: to(why) }, "See how it works"),
        h("button", { type: "button", onclick: to(finale) }, "Skip to the demo"))));

  const leave = direct(hero, story, finale);
  view.onLeave(leave);
  view.onLeave(screens.stop);

  no.addEventListener("click", () => {
    leave();
    stage.set({ mode: "ambient", fade: 0.16, memory: [1, 1] });
    view.show(h("section", { class: "card gate" },
      h("h1", { tabindex: "-1" }, "Not yet, sorry"),
      h("p", {}, "StillKnows is for people aged 13 and up. Nothing was saved.")));
    window.scrollTo(0, 0);
  });

  return [
    message ? h("p", { class: "note flash" }, message) : null,
    hero,
    why,
    story.section,
    screens.node,
    h("section", { class: "chapter closing" },
      h("p", { class: "small muted footnote" }, "The brain you see is an average one, lit by a forecast: brighter means more likely to be remembered. It is not your brain, and brain wiring stays out of the forecast unless it proves it predicts better than scrambled wiring."),
      h("p", { class: "footnote" }, h("a", { href: "#how" }, "How far to trust this"))),
    finale,
  ];
}
