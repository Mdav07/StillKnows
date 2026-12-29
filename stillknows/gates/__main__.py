"""python -m stillknows.gates --format ... --data ... --out ...  (see README.md)"""
from __future__ import annotations

import argparse

from .data import read_assistments2012, read_ednet_kt1, read_generic
from .evaluate import N_SCRAMBLES, run_gate_a
from .report import write_report
from .wiring import brain_wiring


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(prog="python -m stillknows.gates", description="Gate A")
    ap.add_argument("--format", required=True, choices=["generic", "assistments2012", "ednet"])
    ap.add_argument("--data", required=True, help="CSV file, or the KT1 folder for ednet")
    ap.add_argument("--data-label", required=True,
                    help="what the data are; say SYNTHETIC if they are")
    ap.add_argument("--questions", help="EdNet contents/questions.csv")
    ap.add_argument("--skills", help="JSON tags for the dataset's skills")
    ap.add_argument("--processes", default="content/processes.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n-regions", type=int, choices=[68, 82], default=82)
    ap.add_argument("--scramble", choices=["length", "degree"], default="length")
    ap.add_argument("--scrambles", type=int, default=N_SCRAMBLES)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-students", type=int, help="ednet: random subsample of students")
    ap.add_argument("--fit-max-students", type=int)
    a = ap.parse_args(argv)

    if a.format == "ednet":
        if not a.questions:
            ap.error("ednet needs --questions")
        logs = read_ednet_kt1(a.data, a.questions, a.max_students, a.seed)
    else:
        if a.max_students:
            ap.error("--max-students is for ednet only")
        logs = {"generic": read_generic, "assistments2012": read_assistments2012}[a.format](a.data)
    wiring = None
    if a.skills:
        wiring = brain_wiring(a.skills, a.processes, a.n_regions, a.scramble)
    report = run_gate_a(logs, wiring, data_label=a.data_label, n_scrambles=a.scrambles,
                        seed=a.seed, fit_max_students=a.fit_max_students,
                        progress=lambda m: print(m, flush=True))
    paths = write_report(report, a.out)
    print(f"wrote {paths[0]} and {paths[1]}")
    return report


if __name__ == "__main__":
    main()
