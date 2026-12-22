from collections import Counter, defaultdict
from statistics import median
from typing import Any

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score

from app.schemas import RunOutput

CATEGORIES = ["billing", "shipping", "returns", "account", "technical", "other"]


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def category_metrics(gold: list[str], predicted: list[str | None]) -> dict[str, Any]:
    pred = [p if p is not None else "none" for p in predicted]
    present = [c for c in CATEGORIES if c in gold]
    matrix = confusion_matrix(gold, pred, labels=CATEGORIES + ["none"])[: len(CATEGORIES)]
    macro_f1 = f1_score(gold, pred, labels=present, average="macro", zero_division=0) if present else None
    return {
        "accuracy": _ratio(sum(g == p for g, p in zip(gold, pred)), len(gold)),
        "macro_f1": round(float(macro_f1), 4) if macro_f1 is not None else None,
        "confusion": {
            "labels": CATEGORIES,
            "predicted_labels": CATEGORIES + ["none"],
            "matrix": matrix.tolist(),
        },
    }


def urgency_accuracy(gold: list[str], predicted: list[str | None]) -> float | None:
    return _ratio(sum(g == p for g, p in zip(gold, predicted)), len(gold))


def retrieval_hit_rate(gold_doc_ids: list[list[str]], retrieved_doc_ids: list[list[str]]) -> dict[str, Any]:
    pairs = [(set(g), set(r)) for g, r in zip(gold_doc_ids, retrieved_doc_ids) if g]
    hits = sum(bool(g & r) for g, r in pairs)
    return {"hit_rate": _ratio(hits, len(pairs)), "n": len(pairs)}


def escalation_metrics(gold: list[bool], predicted: list[bool]) -> dict[str, Any]:
    tp = sum(g and p for g, p in zip(gold, predicted))
    fp = sum(p and not g for g, p in zip(gold, predicted))
    fn = sum(g and not p for g, p in zip(gold, predicted))
    tn = sum(not g and not p for g, p in zip(gold, predicted))
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    f1 = round(2 * precision * recall / (precision + recall), 4) if precision and recall else None
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def schema_validity(outputs: list[RunOutput]) -> dict[str, Any]:
    steps = [s for o in outputs for s in o.steps if s.agent != "lookup"]
    return {
        "first_try": _ratio(sum(s.valid_first_try for s in steps), len(steps)),
        "after_retry": _ratio(sum(s.valid for s in steps), len(steps)),
        "n_calls": len(steps),
    }


def clean_chunk_id(chunk_id: str) -> str:
    return chunk_id.strip("[] ")


def citation_metrics(outputs: list[RunOutput], gold_doc_ids: list[list[str]]) -> dict[str, Any]:
    answered = [(o, set(g)) for o, g in zip(outputs, gold_doc_ids) if not o.escalated]
    with_citations = valid = cites_gold = 0
    for output, gold in answered:
        retrieved = {p.chunk_id for p in output.passages}
        cited = {clean_chunk_id(c) for c in output.cited_chunk_ids}
        if cited:
            with_citations += 1
        if cited and cited <= retrieved:
            valid += 1
        if gold and any(c.split("#")[0] in gold for c in cited):
            cites_gold += 1
    answered_with_gold = sum(bool(g) for _, g in answered)
    return {
        "answered": len(answered),
        "has_citations": _ratio(with_citations, len(answered)),
        "all_citations_retrieved": _ratio(valid, len(answered)),
        "cites_a_gold_doc": _ratio(cites_gold, answered_with_gold),
    }


def latency_and_cost(outputs: list[RunOutput]) -> dict[str, Any]:
    latencies = [sum(s.latency_ms for s in o.steps) for o in outputs]
    costs = [sum(s.cost_usd for s in o.steps) for o in outputs]
    tokens = [sum(s.prompt_tokens + s.completion_tokens for s in o.steps) for o in outputs]
    if not outputs:
        return {"latency_ms_median": None, "latency_ms_p95": None, "cost_usd_per_ticket": None, "tokens_per_ticket": None}
    return {
        "latency_ms_median": round(median(latencies)),
        "latency_ms_p95": round(float(np.percentile(latencies, 95))),
        "cost_usd_per_ticket": round(sum(costs) / len(costs), 6),
        "tokens_per_ticket": round(sum(tokens) / len(tokens)),
    }


def escalation_rate_by_type(types: list[str], predicted: list[bool]) -> dict[str, Any]:
    groups: dict[str, list[bool]] = defaultdict(list)
    for t, p in zip(types, predicted):
        groups[t].append(p)
    return {t: {"escalated": _ratio(sum(v), len(v)), "n": len(v)} for t, v in sorted(groups.items())}


def review_metrics(outputs: list[RunOutput]) -> dict[str, Any] | None:
    reviewed = [o for o in outputs if o.review_verdict is not None]
    if not reviewed:
        return None
    answered = [o for o in reviewed if not o.escalated]
    raw = sum(
        len((s.output or {}).get("unsupported_claims", []))
        for o in answered
        for s in o.steps
        if s.agent == "reviewer"
    )
    return {
        "reviewed": len(reviewed),
        "verdicts": dict(sorted(Counter(o.review_verdict for o in reviewed).items())),
        "flagged_share": _ratio(sum(bool(o.flagged_claims) for o in answered), len(answered)),
        "raw_flags": raw,
        "kept_flags": sum(len(o.flagged_claims) for o in answered),
    }


def outcome(output: RunOutput) -> str:
    if output.escalated:
        return "escalated"
    return "flagged" if output.flagged_claims else "answered"


def ticket_outcomes(tickets: list[dict[str, Any]], outputs: list[RunOutput]) -> list[dict[str, Any]]:
    by_id = {o.ticket_id: o for o in outputs}
    rows = []
    for t in tickets:
        o = by_id.get(t["id"])
        if o is None:
            continue
        retrieved = {p.doc_id for p in o.passages}
        rows.append({
            "id": t["id"],
            "subject": t["subject"],
            "type": t.get("type"),
            "note": t.get("note"),
            "gold_category": t["category"],
            "category": o.category,
            "gold_urgency": t["urgency"],
            "urgency": o.urgency,
            "should_escalate": t["should_escalate"],
            "outcome": outcome(o),
            "escalation_reason": o.escalation_reason,
            "flags": len(o.flagged_claims),
            "searched": bool(o.passages),
            "retrieval_hit": bool(set(t["gold_doc_ids"]) & retrieved) if t["gold_doc_ids"] else None,
            "latency_ms": sum(s.latency_ms for s in o.steps),
        })
    return rows


def summarize(tickets: list[dict[str, Any]], outputs: list[RunOutput]) -> dict[str, Any]:
    by_id = {o.ticket_id: o for o in outputs}
    missing = [t["id"] for t in tickets if t["id"] not in by_id]
    if missing or len(by_id) != len(tickets):
        raise ValueError(f"outputs do not match tickets; missing: {missing[:10]}")
    paired = [by_id[t["id"]] for t in tickets]
    gold_docs = [t["gold_doc_ids"] for t in tickets]
    escalated = [o.escalated for o in paired]
    return {
        "n_tickets": len(tickets),
        "category": category_metrics([t["category"] for t in tickets], [o.category for o in paired]),
        "urgency_accuracy": urgency_accuracy([t["urgency"] for t in tickets], [o.urgency for o in paired]),
        "retrieval": retrieval_hit_rate(gold_docs, [[p.doc_id for p in o.passages] for o in paired]),
        "escalation": escalation_metrics([t["should_escalate"] for t in tickets], escalated),
        "needs_attention": escalation_metrics(
            [t["should_escalate"] for t in tickets], [outcome(o) != "answered" for o in paired]
        ),
        "review": review_metrics(paired),
        "escalation_by_type": escalation_rate_by_type([t.get("type", "unknown") for t in tickets], escalated),
        "citations": citation_metrics(paired, gold_docs),
        "schema_validity": schema_validity(paired),
        **latency_and_cost(paired),
    }
