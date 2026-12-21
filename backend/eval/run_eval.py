"""Run systems x models over a ticket split and save results (Phase 2 / 4).

TODO: CLI such as
    python -m eval.run_eval --system baseline --split dev
    python -m eval.run_eval --system multi_agent --split test --no-reviewer
Save raw predictions + metrics to config paths.eval_results_dir with a run id,
model name, timestamp and git commit hash so every number is reproducible.
Keep test-set runs rare (Section 6, Phase 4).
"""
