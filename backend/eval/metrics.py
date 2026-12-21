"""Evaluation metrics (Phase 2). Definitions: PROJECT_PLAN.md Section 9.1.

TODO (pure functions, unit-test each on tiny hand-made inputs):
- triage accuracy and macro-F1 (sklearn.metrics.f1_score(average="macro"))
- urgency accuracy
- retrieval hit rate@k: any gold_doc_id in the top-k passages
- escalation precision / recall vs should_escalate
- schema validity: first-try and after-retry rates
- latency median and p95; cost per ticket (0 for local models)
"""
