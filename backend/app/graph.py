import operator
from functools import partial
from typing import Annotated, Any, Iterator, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.drafter import draft
from app.agents.lookup import lookup
from app.agents.retriever import SearchFn, retrieve, rewrite_query
from app.agents.reviewer import grounded_flags, review
from app.agents.triage import triage
from app.baseline import HOLDING_REPLY
from app.config import get_config
from app.llm import CompletionFn
from app.orders.store import OrderLookup
from app.schemas import DraftReply, RetrievedPassage, ReviewResult, RunOutput, StepRecord, TriageResult


class PipelineState(TypedDict, total=False):
    ticket: dict[str, Any]
    triage: TriageResult | None
    records: str | None
    query: str | None
    passages: list[RetrievedPassage]
    draft: DraftReply | None
    review: ReviewResult | None
    flags: list[str]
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
    result = state.get("draft")
    if result is None or not result.answerable:
        return "escalate"
    return "reviewer" if reviewer_enabled else "done"


def route_after_reviewer(state: PipelineState) -> Literal["done", "escalate"]:
    result = state.get("review")
    return "escalate" if result is None or result.verdict == "escalate" else "done"


def review_verdict(result: ReviewResult | None, flags: list[str]) -> str | None:
    if result is None:
        return None
    if result.verdict == "escalate":
        return "escalate"
    return "revise" if flags else "approve"


def escalation_reason(state: PipelineState) -> str:
    steps = state.get("steps") or []
    if steps and not steps[-1].valid:
        return "invalid_output"
    if state.get("review") is not None:
        return "reviewer"
    if state.get("draft") is not None:
        return "drafter"
    if "passages" in state:
        return "low_retrieval_score"
    return "triage"


def build_graph(
    *,
    reviewer_enabled: bool,
    completion_fn: CompletionFn | None = None,
    search_fn: SearchFn | None = None,
    order_lookup: OrderLookup | None = None,
):
    pipeline = get_config()["pipeline"]

    def triage_node(state: PipelineState) -> dict[str, Any]:
        result, step = triage(state["ticket"], completion_fn)
        return {"triage": result, "steps": [step]}

    def lookup_node(state: PipelineState) -> dict[str, Any]:
        _, records, step = lookup(state["ticket"], order_lookup)
        return {"records": records, "steps": [step]}

    def retriever_node(state: PipelineState) -> dict[str, Any]:
        rewritten, step = rewrite_query(state["ticket"], state["triage"].summary, completion_fn)
        if rewritten is None:
            return {"query": None, "steps": [step]}
        passages = retrieve(rewritten.query, pipeline["retrieval_top_k"], search_fn)
        return {"query": rewritten.query, "passages": passages, "steps": [step]}

    def drafter_node(state: PipelineState) -> dict[str, Any]:
        result, step = draft(state["ticket"], state["passages"], completion_fn, records=state.get("records"))
        return {"draft": result, "steps": [step]}

    def reviewer_node(state: PipelineState) -> dict[str, Any]:
        result, step = review(state["ticket"], state["passages"], state["draft"], completion_fn, records=state.get("records"))
        flags = grounded_flags(result.unsupported_claims, state["draft"].reply) if result else []
        return {"review": result, "flags": flags, "steps": [step]}

    graph = StateGraph(PipelineState)
    graph.add_node("triage", triage_node)
    graph.add_node("retriever", retriever_node)
    graph.add_node("drafter", drafter_node)
    graph.add_node("reviewer", reviewer_node)
    graph.add_node("escalate", lambda state: {})
    graph.add_edge(START, "triage")
    after_triage = "retriever"
    if order_lookup is not None:
        graph.add_node("lookup", lookup_node)
        graph.add_edge("lookup", "retriever")
        after_triage = "lookup"
    graph.add_conditional_edges("triage", route_after_triage, {"retriever": after_triage, "escalate": "escalate"})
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
    graph.add_conditional_edges("reviewer", route_after_reviewer, {"done": END, "escalate": "escalate"})
    graph.add_edge("escalate", END)
    return graph.compile()


def system_name(reviewer_enabled: bool, orders: bool) -> str:
    if orders:
        return "multi_agent_orders"
    return "multi_agent" if reviewer_enabled else "multi_agent_no_reviewer"


def to_run_output(state: PipelineState, ticket: dict[str, Any], reviewer_enabled: bool, orders: bool = False) -> RunOutput:
    triage_result = state.get("triage")
    final_draft = state.get("draft")
    flags = state.get("flags") or []
    verdict = review_verdict(state.get("review"), flags) if "review" in state else None
    escalated = final_draft is None or not final_draft.answerable or (reviewer_enabled and verdict in (None, "escalate"))
    return RunOutput(
        ticket_id=ticket["id"],
        system=system_name(reviewer_enabled, orders),
        model=get_config()["model"]["chat"],
        category=triage_result.category if triage_result else None,
        urgency=triage_result.urgency if triage_result else None,
        escalated=escalated,
        escalation_reason=escalation_reason(state) if escalated else None,
        reply=HOLDING_REPLY if escalated else final_draft.reply,
        cited_chunk_ids=[] if escalated else final_draft.cited_chunk_ids,
        passages=state.get("passages") or [],
        steps=state["steps"],
        review_verdict=verdict,
        flagged_claims=[] if escalated else flags,
        records=state.get("records"),
    )


def iter_multi_agent(
    ticket: dict[str, Any],
    *,
    reviewer_enabled: bool | None = None,
    completion_fn: CompletionFn | None = None,
    search_fn: SearchFn | None = None,
    order_lookup: OrderLookup | None = None,
) -> Iterator[StepRecord | RunOutput]:
    if reviewer_enabled is None:
        reviewer_enabled = get_config()["pipeline"]["reviewer_enabled"]
    graph = build_graph(
        reviewer_enabled=reviewer_enabled, completion_fn=completion_fn, search_fn=search_fn, order_lookup=order_lookup
    )
    state: PipelineState = {"ticket": ticket, "flags": [], "steps": []}
    seen = 0
    for state in graph.stream(state, stream_mode="values"):
        for step in state["steps"][seen:]:
            yield step
        seen = len(state["steps"])
    yield to_run_output(state, ticket, reviewer_enabled, orders=order_lookup is not None)


def run_multi_agent(
    ticket: dict[str, Any],
    *,
    reviewer_enabled: bool | None = None,
    completion_fn: CompletionFn | None = None,
    search_fn: SearchFn | None = None,
    order_lookup: OrderLookup | None = None,
) -> RunOutput:
    *_, output = iter_multi_agent(
        ticket, reviewer_enabled=reviewer_enabled, completion_fn=completion_fn, search_fn=search_fn, order_lookup=order_lookup
    )
    return output
