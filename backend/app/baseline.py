"""Single-prompt baseline (Phase 2) - build this BEFORE the agents.

TODO: retrieve top-k passages, then ONE prompt that returns category, urgency,
reply, cited chunk ids and an escalate flag. Use the same retriever, embedding
model and temperature as the multi-agent system so the comparison is fair.
"""
