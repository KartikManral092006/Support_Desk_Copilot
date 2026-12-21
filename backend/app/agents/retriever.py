"""Retriever agent (Phase 3). Contract: PROJECT_PLAN.md Section 2.3.

TODO: load prompts/retriever.md, build messages, call llm.call_structured with the
matching schema from app.schemas, return the result plus its step record.
Test this agent alone on dev tickets before wiring it into the graph.
Note: only the query rewrite is an LLM step; the search itself is plain vector
search over Chroma. Say so honestly in the report.
"""
