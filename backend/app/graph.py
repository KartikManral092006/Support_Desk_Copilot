"""LangGraph wiring and routing rules (Phase 3).

TODO:
- a state object holding: ticket id/text, triage, passages, draft, review,
  revision_count, final_status, steps (Section 2.5)
- routing rules from Section 2.6 as PLAIN functions, e.g.
      route_after_triage(state) -> "retriever" | "escalate"
      route_after_retriever(state) -> "drafter" | "escalate"
      route_after_reviewer(state) -> "human" | "drafter" | "escalate"
  and unit-test them in tests/ without any model
- honour pipeline.reviewer_enabled and pipeline.max_revisions from config.yaml
- pause for human approval (check current LangGraph docs for interrupts)
"""
