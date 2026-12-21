import operator
from functools import partial
from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.drafter import draft
from app.agents.retriever import SearchFn, retrieve, rewrite_query
from app.agents.reviewer import review
from app.agents.triage import triage
from app.baseline import HOLDING_REPLY
from app.config import get_config
from app.llm import CompletionFn
from app.schemas import DraftReply, RetrievedPassage, ReviewResult, RunOutput, StepRecord, TriageResult


class PipelineState(TypedDict, total=False):
    ticket: dict[str, Any]
    triage: TriageResult | None
    query: str | None
    passages: list[RetrievedPassage]
    draft: DraftReply | None
    review: ReviewResult | None
    revision_count: int
    steps: Annotated[list[StepRecord], operator.add]


def route_after_triage(state: PipelineState) -> Literal["retriever", "escalate"]:
    result = state.get("triage")
    return "escalate" if result is None or result.needs_human else "retriever"


def route_after_retriever(state: PipelineState, min_score: float) -> Literal["drafter", "escalate"]:
    passages = state.get("passages") or []
    if state.get("query") is None or not passages or max(p.score for p in passages) < min_score:
        return "escalate"
    return "drafter"


def route_after_drafter(state: PipelineState, reviewer_enabled: bool) -> Literal["reviewer", "done", "escalate"]:
    if state.get("draft") is None:
        return "escalate"
    return "reviewer" if reviewer_enabled else "done"


def effective_verdict(result: ReviewResult | None) -> str | None:
    if result is None:
        return None
    if result.verdict == "revise" and not result.unsupported_claims:
        return "approve"
    return result.verdict


def route_after_reviewer(state: PipelineState, max_revisions: int) -> Literal["done", "drafter", "escalate"]:
    verdict = effective_verdict(state.get("review"))
    if verdict is None or verdict == "escalate":
        return "escalate"
    if verdict == "approve":
        return "done"
    return "drafter" if state.get("revision_count", 0) < max_revisions else "escalate"


def escalation_reason(state: PipelineState) -> str:
    steps = state.get("steps") or []
    if steps and not steps[-1].valid:
        return "invalid_output"
    if state.get("review") is not None:
        return "reviewer" if effective_verdict(state["review"]) == "escalate" else "revision_limit"
    if "passages" in state:
        return "low_retrieval_score"
    return "triage"


def build_graph(
    *,
    reviewer_enabled: bool,
    completion_fn: CompletionFn | None = None,
    search_fn: SearchFn | None = None,
):
    pipeline = get_config()["pipeline"]

    def triage_node(state: PipelineState) -> dict[str, Any]:
        result, step = triage(state["ticket"], completion_fn)
        return {"triage": result, "steps": [step]}

    def retriever_node(state: PipelineState) -> dict[str, Any]:
        rewritten, step = rewrite_query(state["ticket"], state["triage"].summary, completion_fn)
        if rewritten is None:
            return {"query": None, "steps": [step]}
        passages = retrieve(rewritten.query, pipeline["retrieval_top_k"], search_fn)
        return {"query": rewritten.query, "passages": passages, "steps": [step]}

    def drafter_node(state: PipelineState) -> dict[str, Any]:
        previous = state.get("draft")
        result, step = draft(state["ticket"], state["passages"], previous, state.get("review"), completion_fn)
        count = state.get("revision_count", 0) + (1 if previous is not None else 0)
        return {"draft": result, "revision_count": count, "steps": [step]}

    def reviewer_node(state: PipelineState) -> dict[str, Any]:
        result, step = review(state["ticket"], state["passages"], state["draft"], completion_fn)
        return {"review": result, "steps": [step]}

    graph = StateGraph(PipelineState)
    graph.add_node("triage", triage_node)
    graph.add_node("retriever", retriever_node)
    graph.add_node("drafter", drafter_node)
    graph.add_node("reviewer", reviewer_node)
    graph.add_node("escalate", lambda state: {})
    graph.add_edge(START, "triage")
    graph.add_conditional_edges("triage", route_after_triage, {"retriever": "retriever", "escalate": "escalate"})
    graph.add_conditional_edges(
        "retriever",
        partial(route_after_retriever, min_score=pipeline["min_retrieval_score"]),
        {"drafter": "drafter", "escalate": "escalate"},
    )
    graph.add_conditional_edges(
        "drafter",
        partial(route_after_drafter, reviewer_enabled=reviewer_enabled),
        {"reviewer": "reviewer", "done": END, "escalate": "escalate"},
    )
    graph.add_conditional_edges(
        "reviewer",
        partial(route_after_reviewer, max_revisions=pipeline["max_revisions"]),
        {"done": END, "drafter": "drafter", "escalate": "escalate"},
    )
    graph.add_edge("escalate", END)
    return graph.compile()


def run_multi_agent(
    ticket: dict[str, Any],
    *,
    reviewer_enabled: bool | None = None,
    completion_fn: CompletionFn | None = None,
    search_fn: SearchFn | None = None,
) -> RunOutput:
    if reviewer_enabled is None:
        reviewer_enabled = get_config()["pipeline"]["reviewer_enabled"]
    graph = build_graph(reviewer_enabled=reviewer_enabled, completion_fn=completion_fn, search_fn=search_fn)
    state: PipelineState = graph.invoke({"ticket": ticket, "revision_count": 0, "steps": []})

    triage_result = state.get("triage")
    final_draft = state.get("draft")
    review_result = state.get("review")
    approved = final_draft is not None and (not reviewer_enabled or effective_verdict(review_result) == "approve")
    escalated = not approved
    return RunOutput(
        ticket_id=ticket["id"],
        system="multi_agent" if reviewer_enabled else "multi_agent_no_reviewer",
        model=get_config()["model"]["chat"],
        category=triage_result.category if triage_result else None,
        urgency=triage_result.urgency if triage_result else None,
        escalated=escalated,
        escalation_reason=escalation_reason(state) if escalated else None,
        reply=HOLDING_REPLY if escalated else final_draft.reply,
        cited_chunk_ids=[] if escalated else final_draft.cited_chunk_ids,
        passages=state.get("passages") or [],
        steps=state["steps"],
    )
