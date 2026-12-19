"""asl stats: the cards table joined to the card files, the analyses, report and summary."""
import json
import shutil
import sqlite3
import zipfile
from pathlib import Path

from studyloop.analysis import report as REP
from studyloop.analysis.types import Data, Section, Suggestion
from studyloop.core.cli import main
from studyloop.core.config import find_home, resolve_inputs
from studyloop.core.engine.build import build

REPO = Path(__file__).resolve().parents[2]
DAY = 86400000


def _studied_home(tmp: Path) -> tuple[Path, Path]:
    """A copy of the example card home and an export of its tasklog deck with reviews."""
    home = tmp / "home"
    shutil.copytree(REPO / "example-vault/Studying/Anki cards", home)
    apkg = tmp / "built.apkg"
    build(resolve_inputs([str(home / "tasklog")]), apkg)
    out = tmp / "studied.apkg"
    with zipfile.ZipFile(apkg) as z:
        z.extractall(tmp / "x")
    con = sqlite3.connect(tmp / "x" / "collection.anki2")
    for nid, in con.execute("select id from notes").fetchall():          # 100 days old
        con.execute("update notes set id = ? where id = ?", (nid - 100 * DAY, nid))
        con.execute("update cards set nid = ? where nid = ?", (nid - 100 * DAY, nid))
    for i, (cid,) in enumerate(con.execute("select id from cards").fetchall()):
        con.execute("update cards set type = 2, queue = 2, ivl = 30, lapses = ?, data = ? "
                    "where id = ?", (6 if i == 0 else 0, json.dumps({"d": i % 9 + 1, "s": 20}), cid))
        for k in range(12):
            con.execute("insert into revlog values (?, ?, -1, ?, 30, 20, 2500, 8000, 1)",
                        (1_700_000_000_000 + i * 100 + k, cid, 1 if k < 2 else 3))
    con.commit()
    con.close()
    with zipfile.ZipFile(out, "w") as z:
        for p in (tmp / "x").iterdir():
            z.write(p, p.name)
    return home, out


def test_stats_joins_card_files_and_writes_report_and_summary(tmp_path, capsys):
    home, export = _studied_home(tmp_path)
    assert main(["stats", str(export), "--home", str(home)]) == 0
    out = capsys.readouterr().out
    assert "(12 of 12 cards matched to card files)" in out
    ev = home / "evidence"
    report = next(ev.glob("*-report.md")).read_text(encoding="utf-8")
    summary = next(ev.glob("*-summary.md")).read_text(encoding="utf-8")
    for title in ("## Refresh status", "## Overview", "## Suggested limits", "## Leeches"):
        assert title in report
    assert "- **Leeches**: 1 leech(es)" in summary and "## Suggestions" in summary
    assert len(summary) < len(report) / 2                       # the agent reads less
    csv = next(ev.glob("*-cards.csv")).read_text(encoding="utf-8")
    assert "tasklog/tasklog.yaml" in csv and "Atomic file writes" in csv     # the join

    for f in ev.glob("*"):
        f.unlink()
    assert main(["stats", str(export), "--home", str(home), "--only", "overview,leeches"]) == 0
    report = next(ev.glob("*-report.md")).read_text(encoding="utf-8")
    assert "## Leeches" in report and "## Refresh status" not in report


def test_report_renders_figures_and_only_changing_suggestions(tmp_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    fig, ax = plt.subplots()
    ax.bar(["a", "b"], [1, 2])
    keep = Suggestion("limits.code.typed_chars", "limit", "80/120", "80/120", "same", "low")
    change = Suggestion("limits.code.typed_chars", "limit", "80/120", "60/100", "worse above 60", "medium")
    secs = [(30, Section("Weak topics", summary="L03 is weakest", markdown="| x |",
                         figures=[("weak", fig)], suggestions=[keep, change]))]
    data = Data(pd.DataFrame(), pd.DataFrame(), find_home(tmp_path), None, tmp_path / "e.apkg")
    rep = REP.render_report(data, secs, tmp_path, "day")
    assert "![weak](day-weak.svg)" in rep and (tmp_path / "day-weak.svg").read_text().startswith("<?xml")
    summ = REP.render_summary(data, secs, "day-report.md")
    assert "- **Weak topics**: L03 is weakest" in summ
    assert "80/120 → 60/100" in summ and "→ 80/120" not in summ


def test_suggest_and_spearman():
    from studyloop.analysis.analyses import limit_line, spearman, suggest
    assert abs(spearman(list(range(20)), list(range(20))) - 1.0) < 1e-9
    bins = [(0, 40, 0.10, 500, 0), (40, 80, 0.12, 500, 0), (80, 120, 0.20, 500, 0.1),
            (120, 10**9, 0.40, 500, 0.7)]
    s = suggest(bins, 80, 120, "limits.code.typed_chars")
    assert (s.target, s.kind, s.old) == ("limits.code.typed_chars", "limit", "80/120")
    assert s.new in ("80/80", "80/120") and "reference fail rate 10%" in s.evidence
    assert limit_line(s).startswith("- typed chars: target ≈ 80, max ≈ ")
    few = suggest(bins[:2], 80, 120, "limits.code.typed_chars")
    assert few.new == few.old and limit_line(few) == "- typed chars: not enough data yet (keep 80/120)."


def test_suggest_never_trusts_a_raised_max():
    """Lint blocks new cards above the max, so flat fail rates up there come from older cards."""
    from studyloop.analysis.analyses import suggest
    flat = [(0, 80, 0.08, 300, 0), (80, 120, 0.11, 300, 0), (120, 150, 0.11, 300, 0),
            (150, 250, 0.11, 400, 0), (250, 10**9, 0.09, 30, 0)]
    s = suggest(flat, 120, 150, "limits.concept.bold_chars")
    assert s.new == "250/250" and s.confidence == "low" and "predate" in s.evidence
    within = suggest(flat, 120, 250, "limits.concept.bold_chars")        # target up to the max
    assert within.new == "250/250" and within.confidence == "high"


def test_concept_bins_leave_out_cards_without_a_bold_lead(tmp_path):
    import datetime as dt

    import pandas as pd

    from studyloop.analysis.analyses.groups import ByStandards
    from studyloop.analysis.analyses.sizes import ConceptSize
    old = dt.datetime.now() - dt.timedelta(days=90)
    row = dict(kind="concept", created=old, answers=100, reviews=100, timer_hits=0, difficulty=2.0,
               answer_chars=200, lapses=0)
    cards = pd.DataFrame([
        {**row, "bold_chars": 0, "fails": 0, "std": "", "deck": "Old::Core"},        # no lead
        {**row, "bold_chars": 60, "fails": 20, "std": "", "deck": "Old::Core"},
        {**row, "bold_chars": 100, "fails": 20, "std": "1", "deck": "New::Topic", "reviews": 10,
         "fails": 2},
    ])
    data = Data(cards, pd.DataFrame(), find_home(tmp_path), None, tmp_path / "e.apkg")
    sec = ConceptSize().run(data)
    assert "bold lead chars: 0–80 20%" in sec.summary           # not 10%: the 0-char card is out
    assert "no bold lead: 1 cards, fail rate 0%" in sec.summary
    by = ByStandards().run(data)
    assert "1: concept 20%*" in by.summary and "share no deck" in by.summary

