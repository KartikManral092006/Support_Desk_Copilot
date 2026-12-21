import csv
import json

import pytest

import eval.score_labels as score
from app.schemas import RunOutput

TICKETS = ["T1", "T2", "T3", "T4"]
BASELINE = {"T1": "fully", "T2": "partly", "T3": "unsupported", "T4": "fully"}
MULTI = {"T1": "fully", "T2": "fully", "T3": "partly", "T4": "unsupported"}
FLAGGED = {"T1": True, "T2": False, "T3": True, "T4": False}


def write_csv(path, header, rows):
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


@pytest.fixture
def folders(tmp_path):
    run = tmp_path / "multi_run"
    run.mkdir()
    outputs = [
        RunOutput(ticket_id=t, system="multi_agent", model="m", category="billing", urgency="low", escalated=False,
                  escalation_reason=None, reply="r", cited_chunk_ids=[], passages=[], steps=[],
                  flagged_claims=["claim"] if FLAGGED[t] else [])
        for t in TICKETS
    ]
    (run / "outputs.jsonl").write_text("".join(o.model_dump_json() + "\n" for o in outputs))

    g = tmp_path / "groundedness"
    g.mkdir()
    key, labels = {}, []
    for n, t in enumerate(TICKETS):
        key[f"G{2 * n + 1:03d}"] = {"ticket_id": t, "systems": ["baseline"]}
        key[f"G{2 * n + 2:03d}"] = {"ticket_id": t, "systems": ["multi_agent", "multi_agent_no_reviewer"]}
        labels += [[f"G{2 * n + 1:03d}", BASELINE[t], "", ""], [f"G{2 * n + 2:03d}", MULTI[t], "", ""]]
    (g / "key.json").write_text(json.dumps(key))
    (g / "sample.json").write_text(json.dumps({"sampled_tickets": TICKETS, "runs": {"multi_agent": str(run)}}))
    write_csv(g / "labels.csv", ["item", "label", "unsupported_claims", "notes"], labels)
    write_csv(g / "labels_second.csv", ["item", "label", "unsupported_claims", "notes"],
              [["G001", "fully", "", ""], ["G002", "partly", "", ""], ["G003", "partly", "", ""], ["G004", "partly", "", ""]])

    f = tmp_path / "failures"
    f.mkdir()
    write_csv(f / "failures.csv", ["ticket", "system", "error", "escalated_by", "suggested", "category", "notes"], [
        ["T1", "baseline", "missed", "", "unsupported claim", "unsupported claim", ""],
        ["T2", "multi_agent", "false alarm", "drafter", "missed retrieval", "over-escalation", ""],
        ["T2", "multi_agent_no_reviewer", "false alarm", "drafter", "missed retrieval", "", ""],
    ])
    return g, f


def run(folders, capsys):
    g, f = folders
    score.main(["--groundedness", str(g), "--failures", str(f)])
    return capsys.readouterr().out


def test_statistics_match_known_values():
    lo, hi = score.wilson(15, 28)
    assert (round(lo, 2), round(hi, 2)) == (0.36, 0.70)
    assert score.mcnemar_exact(1, 11) == pytest.approx(0.0063, abs=1e-4)
    assert score.cohen_kappa(["y", "y", "n", "n"], ["y", "n", "n", "n"]) == pytest.approx(0.5)
    assert score.cohen_kappa(["y", "y"], ["y", "y"]) is None


def test_groundedness_is_not_scored_until_every_item_is_labelled(folders, capsys):
    g, _ = folders
    rows = list(csv.reader((g / "labels.csv").open()))
    rows[3][1] = ""
    write_csv(g / "labels.csv", rows[0], rows[1:])
    (g / "key.json").unlink()
    out = run(folders, capsys)
    assert "7 of 8 items labelled" in out
    assert "Baseline" not in out.split("## Failure categories")[0]


def test_groundedness_shares_flags_and_pairing(folders, capsys):
    out = run(folders, capsys)
    assert "| Baseline | 2/4 = 0.50" in out
    assert "| Multi-agent | 2/4 = 0.50" in out
    assert "| Has an unsupported claim | 1 | 1 |" in out
    assert "| Fully supported | 1 | 1 |" in out
    assert "Flag recall (unsupported replies that were flagged): 1/2" in out
    assert "on 1; the reverse on 1. Exact McNemar p = 1.000" in out
    assert "identical replies" in out


def test_agreement_with_the_second_labeller(folders, capsys):
    out = run(folders, capsys)
    assert "4 of 4 items labelled by both. Same label on 2 (50%)." in out
    assert "Cohen's kappa, three labels: 0.20. Fully supported or not: 0.20." in out


def test_failure_categories_are_counted_per_system(folders, capsys):
    out = run(folders, capsys)
    assert "2 of 3 routing failures categorised." in out
    assert "| missed | unsupported claim | 1 | 0 | 0 |" in out
    assert "| false alarm | over-escalation | 0 | 1 | 0 |" in out
    assert "The suggested category was kept for 1 of 2." in out


def test_invalid_values_are_reported(folders, capsys):
    g, f = folders
    rows = list(csv.reader((g / "labels.csv").open()))
    rows[1][1] = "mostly"
    write_csv(g / "labels.csv", rows[0], rows[1:])
    with pytest.raises(SystemExit, match="'mostly' is not one of fully, partly, unsupported"):
        run(folders, capsys)
    assert "Fix the labels" in capsys.readouterr().out
