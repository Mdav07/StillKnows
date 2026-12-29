"""Write the Gate A report as JSON and markdown."""
from __future__ import annotations

import json
from pathlib import Path


def markdown(report: dict) -> str:
    d, decision = report["data"], report["decision"]
    learner, wiring = decision["learner_model"], decision["wiring"]
    lines = [
        "# Gate A report",
        "",
        f"**Data: {report['data_label']}**",
        "",
        f"{d['n_interactions']} interactions, {d['n_students']} students "
        f"({d['train_students']} train, {d['test_students']} test), {d['n_skills']} skills. "
        f"Scored attempts: {d['train_scored_rows']} train, {d['test_scored_rows']} test.",
        "",
        "| Model (held-out students) | Log loss (lower is better) | AUC |",
        "| --- | --- | --- |",
    ]
    for name, m in report["models"].items():
        a = "n/a" if m["test_auc"] is None else f"{m['test_auc']:.4f}"
        lines.append(f"| {name.replace('_', ' ')} | {m['test_log_loss']:.5f} | {a} |")
    s = report["scrambles"]
    if s:
        lines.append(f"| scrambled wiring (mean, best of {report['settings']['n_scrambles']}) | "
                     f"{s['test_log_loss_mean']:.5f}, {s['test_log_loss_min']:.5f} | |")
    lines += [
        "",
        "## Decision (pre-written rule)",
        "",
        f"- **Learner model: {'keep' if learner['keep'] else 'drop'}.** Loss minus baseline "
        f"{learner['loss_minus_baseline']:+.5f} (95% interval over students "
        f"{_ci(learner['ci95_loss_minus_baseline'])}).",
    ]
    if "share_of_scrambles_beaten" in wiring:
        lines.append(
            f"- **Wiring: {wiring['status']}.** Beats no wiring: "
            f"{'yes' if wiring['beats_no_wiring'] else 'no'} ({wiring['loss_minus_no_wiring']:+.5f}, "
            f"interval {_ci(wiring['ci95_loss_minus_no_wiring'])}). Beats "
            f"{wiring['share_of_scrambles_beaten']:.1%} of scrambles (needs "
            f"{wiring['required_share']:.0%}). Fitted gamma {wiring['gamma_real']:.3g}.")
    else:
        lines.append(f"- **Wiring: {wiring['status']}.** {wiring['reason']}.")
    t = report["testability"]
    if t:
        lines += ["", f"Median correlation of real and scrambled relatedness: "
                      f"{t['median_correlation_real_vs_scrambled']:.3f} "
                      f"(untestable at {t['threshold']} or above)."]
    for title, items in (("Deviations from the rule", report["deviations_from_rule"]),
                         ("Notes", report["notes"])):
        if items:
            lines += ["", f"## {title}", ""] + [f"- {x}" for x in items]
    lines += ["", "## Settings", "", "```json",
              json.dumps({"settings": report["settings"], "params": report["params"]}, indent=1),
              "```", ""]
    return "\n".join(lines)


def _ci(ci) -> str:
    return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"


def write_report(report: dict, out_dir) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    j, m = out / "gate_a.json", out / "gate_a.md"
    j.write_text(json.dumps(report, indent=1), encoding="utf-8")
    m.write_text(markdown(report), encoding="utf-8")
    return j, m
