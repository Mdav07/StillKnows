// "How we know": what has and has not been tested. Keep the figures in step with data/brain/wiring_check.md.
import { h } from "./dom.js";

const list = (...items) => h("ul", {}, items.map((t) => h("li", {}, t)));
const more = (title, ...body) => h("details", {}, h("summary", {}, title), body);

export function howPage() {
  const rows = [
    ["68 regions (cortex)", "0.340", "0.134 / 0.173", "0.296 / 0.330"],
    ["82 regions (with deep structures)", "0.178", "−0.038 / −0.002", "0.099 / 0.132"],
  ];
  return [
    h("h1", { tabindex: "-1" }, "How far to trust this"),
    h("p", { class: "lead" }, "StillKnows is a prototype. No student has used it in a study, and we have no evidence yet that it improves learning."),
    h("section", { class: "card" },
      h("h2", {}, "What to do with what you see"),
      h("h3", {}, "The forecast"),
      h("p", {}, "Use it to choose what to practise next. Do not use it as a grade. It is an estimate from settings we chose by hand, not from student data."),
      h("h3", {}, "A named wrong idea"),
      h("p", {}, "Treat it as a suggestion. Read the explanation and see if it fits what you were thinking. It comes from one answer at a time and can be wrong."),
      h("h3", {}, "A written answer marked wrong"),
      h("p", {}, "Compare it with the explanation before you believe the mark. The grader looks for key ideas and can miss them. On 120 test answers written by AI, not students, it gave the intended mark 92% of the time."),
      h("h3", {}, "The 7 and 28 day checks"),
      h("p", {}, "Trust these most. They use new questions with all help off."),
      h("h3", {}, "A quiz on a set date"),
      h("p", {}, "Practise again just before it, even if no review is due. The review schedule does not know your quiz date."),
      h("h3", {}, "The brain"),
      h("p", {}, "It is an average of many people, not yours. It does not change your forecast or your questions.")),
    h("section", { class: "card" },
      h("h2", {}, "What we tested"),
      h("h3", {}, "Does the review schedule beat cramming?"),
      h("p", {}, "Mostly no, when everyone is tested after a shared quiz date. This was a simulation, not students. Holding one practice back for quiz day helped, but it still usually trailed the best simple schedule. The app does not do that yet."),
      h("h3", {}, "Does real brain wiring carry useful information?"),
      h("p", {}, "Some, about brains at rest. Nothing here is about learning, so wiring stays out of the forecast by default."),
      more("Show the wiring numbers",
        h("p", {}, "We asked whether a signal spreading along real wiring matches which regions are active together at rest better than 800 scrambled wirings. Scores are rank correlations: 1 is a perfect match, 0 is none."),
        h("div", { class: "table-scroll" }, h("table", {},
          h("thead", {}, h("tr", {}, ["Brain regions", "Real wiring", "Scrambled (mean / best)", "Scrambled, similar lengths (mean / best)"]
            .map((t) => h("th", { scope: "col" }, t)))),
          h("tbody", {}, rows.map(([name, ...cells]) => h("tr", {},
            h("th", { scope: "row" }, name), cells.map((c) => h("td", {}, c))))))),
        h("p", {}, "With the settings fixed before scoring, real wiring beat all 800 scrambles of both kinds. Two cautions:"),
        list(
          "With stricter matching of link lengths, tried afterwards, 78 of 800 scrambles on 68 regions did at least as well.",
          "Our proposal gave different scores (0.437 and 0.196). A different setting, tried after seeing results, reproduces them.")),
      h("h3", {}, "Does the software follow its own rules?"),
      h("p", {}, "Yes, in automated tests: for example, hints open only after you try, and checks give no help. That says nothing about whether students learn more.")),
    h("section", { class: "card" },
      h("h2", {}, "What we have not tested"),
      list(
        "Whether students remember more with StillKnows. This needs a trial with students, scored after 28 days with help off.",
        "Whether the forecast, or brain wiring, predicts real students’ later answers.",
        "Whether the brain regions we show match brain activity on exam questions.",
        "Whether a physics teacher agrees with our questions, explanations and wrong-idea labels. None has reviewed them."),
      h("p", {}, "The Maya and Dev comparison and the what-if page are simulations from the same hand-set model.")),
    h("p", {}, h("a", { href: "#practice" }, "Back to StillKnows")),
  ];
}
