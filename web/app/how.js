// "How we know": what has and has not been tested. Keep the figures in step with data/brain/wiring_check.md.
import { h } from "/dom.js";

const list = (...items) => h("ul", {}, items.map((t) => h("li", {}, t)));

export function howPage() {
  const rows = [
    ["68 regions (cortex)", "0.340", "0.134 / 0.173", "0.296 / 0.330"],
    ["82 regions (with deep structures)", "0.178", "−0.038 / −0.002", "0.099 / 0.132"],
  ];
  return [
    h("h1", { tabindex: "-1" }, "How we know"),
    h("p", { class: "lead" }, "StillKnows is a prototype. This page separates what has been checked from what has not."),
    h("section", { class: "card" },
      h("h2", {}, "Tested"),
      h("h3", {}, "Software tests"),
      h("p", {}, "Automated tests check that the code follows its own rules, for example that hints open only after an attempt and that checks give no help. They say nothing about whether students learn more."),
      h("h3", {}, "A simulation"),
      h("p", {}, "The Maya and Dev comparison runs made-up study schedules through our memory model. Its settings were chosen by hand and have not been fitted to student data."),
      h("h3", {}, "A wiring check on brains"),
      h("p", {}, "Does a signal spreading along real brain wiring match which regions are active together at rest better than 800 scrambled wirings? This uses real group-average data and says nothing about learning. Scores are rank correlations: 1 is a perfect match, 0 is none."),
      h("div", { class: "table-scroll" }, h("table", {},
        h("thead", {}, h("tr", {}, ["Brain regions", "Real wiring", "Scrambled (mean / best)", "Scrambled, similar lengths (mean / best)"]
          .map((t) => h("th", { scope: "col" }, t)))),
        h("tbody", {}, rows.map(([name, ...cells]) => h("tr", {},
          h("th", { scope: "row" }, name), cells.map((c) => h("td", {}, c))))))),
      h("p", {}, "With the settings fixed before scoring, the real wiring beat all 800 scrambles of both kinds. Two cautions:"),
      list(
        "The result depends on how strictly link lengths are matched. With a stricter setting tried afterwards, 78 of 800 scrambles on 68 regions scored at least as high as the real wiring.",
        "These scores differ from those in our proposal (0.437 and 0.196). A different setting, tried after seeing results, reproduces them."),
      h("h3", {}, "A scheduler stress test"),
      h("p", {}, "We simulated students who share a quiz date. The current review scheduler mostly did not beat cramming or fixed spacing when tested after the quiz, because it ignores the quiz date. This is simulation only, and the scheduler has not yet been changed.")),
    h("section", { class: "card" },
      h("h2", {}, "Not tested"),
      list(
        "No students have used StillKnows in a study. We have no evidence yet that it improves learning.",
        "Gate A (does the forecast, and the brain wiring, predict later answers in public practice logs?) has not been run.",
        "Gate B (does the memory map match brain activity on exam questions?) has not been run.",
        "Gate C (a randomized trial with students, scored at 28 days with help off) has not been run.",
        "The physics questions, explanations and misconception tags have not been reviewed by a teacher."),
      h("p", { class: "note" }, "Until Gate A shows otherwise, brain wiring stays out of the forecast by default.")),
    h("p", {}, h("a", { href: "#practice" }, "Back to StillKnows")),
  ];
}
