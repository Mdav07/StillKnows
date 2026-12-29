"""Practice-log readers for Gate A.

Column layouts were checked on 2026-12-28 against the publishers' documentation
pages (through an automated page summary), NOT against the data files, which
have not been downloaded. See README.md in this folder.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


@dataclass
class Logs:
    """Interactions sorted by (student, time); ties keep their input order."""

    student: np.ndarray        # int codes into student_ids
    skill: np.ndarray          # int codes into skill_ids
    correct: np.ndarray        # 0..1
    t_days: np.ndarray         # days, arbitrary epoch
    response_s: np.ndarray
    student_ids: list[str]
    skill_ids: list[str]
    meta: dict = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.student)


def make_logs(student, skill, correct, t_days, response_s, meta: dict | None = None) -> Logs:
    student_ids, s = np.unique(np.asarray(student, dtype=str), return_inverse=True)
    skill_ids, k = np.unique(np.asarray(skill, dtype=str), return_inverse=True)
    t = np.asarray(t_days, dtype=float)
    order = np.lexsort((t, s))  # stable
    return Logs(
        student=s[order].astype(np.int64),
        skill=k[order].astype(np.int64),
        correct=np.asarray(correct, dtype=float)[order],
        t_days=t[order],
        response_s=np.asarray(response_s, dtype=float)[order],
        student_ids=[str(x) for x in student_ids],
        skill_ids=[str(x) for x in skill_ids],
        meta=dict(meta or {}),
    )


def _days(text: str) -> float:
    """Unix seconds, or an ISO-like date-time (no zone means UTC)."""
    try:
        return float(text) / 86400.0
    except ValueError:
        d = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.timestamp() / 86400.0


class _Rows:
    def __init__(self):
        self.cols = ([], [], [], [], [])
        self.dropped: dict[str, int] = {}

    def drop(self, reason: str) -> None:
        self.dropped[reason] = self.dropped.get(reason, 0) + 1

    def add(self, *values) -> None:
        for col, v in zip(self.cols, values):
            col.append(v)

    def logs(self, meta: dict) -> Logs:
        if not self.cols[0]:
            raise ValueError(f"no usable rows (dropped: {self.dropped})")
        return make_logs(*self.cols, meta={**meta, "dropped_rows": self.dropped,
                                           "n_rows_used": len(self.cols[0])})


def _need(header: list[str], names, path) -> list[int]:
    missing = [n for n in names if n not in header]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}; found {header}")
    return [header.index(n) for n in names]


def _add_row(rows: _Rows, student, skill, correct, time, response) -> None:
    """``time`` and ``response`` are callables so parse errors are counted."""
    if not student or skill in ("", "NA", "NaN", "null"):
        rows.drop("missing student or skill")
        return
    try:
        y, t, r = float(correct), time(), response()
    except (ValueError, TypeError):
        rows.drop("unparseable value")
        return
    if not (0.0 <= y <= 1.0) or not np.isfinite(t):
        rows.drop("value out of range")
        return
    rows.add(student, skill, y, t, max(0.0, r))


def read_generic(path) -> Logs:
    """Columns student, skill, correct, timestamp, response_time (seconds)."""
    rows = _Rows()
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader)
        iu, ik, ic, it, ir = _need(
            header, ["student", "skill", "correct", "timestamp", "response_time"], path)
        for row in reader:
            _add_row(rows, row[iu], row[ik], row[ic],
                     lambda: _days(row[it]), lambda: float(row[ir]))
    return rows.logs({"format": "generic"})


def read_assistments2012(path, skill_column: str = "skill_id",
                         original_only: bool = True) -> Logs:
    """ASSISTments 2012-13 school data: user_id, skill_id (or skill),
    start_time, correct, ms_first_response (ms), original (1 = main problem,
    0 = scaffolding, dropped by default).
    """
    rows = _Rows()
    csv.field_size_limit(10_000_000)
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        header = [h.lstrip("\ufeff") for h in next(reader)]
        names = ["user_id", skill_column, "correct", "start_time", "ms_first_response"]
        iu, ik, ic, it, ir = _need(header, names, path)
        io = _need(header, ["original"], path)[0] if original_only else None
        for row in reader:
            if io is not None and row[io] != "1":
                rows.drop("scaffolding (original != 1)")
                continue
            _add_row(rows, row[iu], row[ik].strip(), row[ic],
                     lambda: _days(row[it]), lambda: float(row[ir]) / 1000.0)
    return rows.logs({"format": "assistments2012", "skill_column": skill_column,
                      "original_only": original_only})


def read_ednet_kt1(kt1_dir, questions_csv, max_students: int | None = None,
                   seed: int = 0) -> Logs:
    """EdNet KT1: one ``u<id>.csv`` per student (timestamp in ms, question_id,
    user_answer, elapsed_time in ms) plus contents/questions.csv (question_id,
    correct_answer, tags separated by ';').

    A question with several tags is assigned to its FIRST tag only.
    """
    answers: dict[str, tuple[str, str]] = {}
    with open(questions_csv, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader)
        iq, ia, ig = _need(header, ["question_id", "correct_answer", "tags"], questions_csv)
        for row in reader:
            tags = [t for t in row[ig].split(";") if t.strip() not in ("", "-1")]
            answers[row[iq]] = (row[ia], tags[0].strip() if tags else "")

    files = sorted(Path(kt1_dir).glob("u*.csv"))
    if not files:
        raise ValueError(f"no u*.csv files in {kt1_dir}")
    n_files = len(files)
    if max_students is not None and max_students < n_files:
        pick = np.random.default_rng(seed).choice(n_files, max_students, replace=False)
        files = [files[i] for i in sorted(pick)]

    rows = _Rows()
    for path in files:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header is None:
                continue
            it, iq, ia, ie = _need(
                header, ["timestamp", "question_id", "user_answer", "elapsed_time"], path)
            for row in reader:
                if row[iq] not in answers:
                    rows.drop("unknown question")
                    continue
                key, skill = answers[row[iq]]
                _add_row(rows, path.stem, skill, float(row[ia] == key),
                         lambda: float(row[it]) / 86_400_000.0,
                         lambda: float(row[ie]) / 1000.0)
    return rows.logs({"format": "ednet_kt1", "files_found": n_files,
                      "files_read": len(files), "multi_tag_rule": "first tag"})
