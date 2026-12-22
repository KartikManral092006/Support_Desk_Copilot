import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from app.config import REPO_ROOT, get_config, repo_path
from app.kb.ingest import index_problem
from app.llm import missing_key, model_problem
from app.ollama import ollama_problem
from app.schemas import RunOutput
from eval.metrics import summarize

SystemFn = Callable[[dict[str, Any]], RunOutput]


def available_systems() -> dict[str, SystemFn]:
    from functools import partial

    from app.baseline import run_baseline
    from app.graph import run_multi_agent
    from app.orders import default_lookup

    def with_orders(ticket: dict[str, Any]) -> RunOutput:
        return run_multi_agent(ticket, reviewer_enabled=True, order_lookup=default_lookup())

    return {
        "baseline": run_baseline,
        "multi_agent": partial(run_multi_agent, reviewer_enabled=True),
        "multi_agent_no_reviewer": partial(run_multi_agent, reviewer_enabled=False),
        "multi_agent_orders": with_orders,
    }


def load_tickets(split: str) -> list[dict[str, Any]]:
    path = repo_path(get_config()["paths"][f"tickets_{split}"])
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def prompts_hash() -> str:
    digest = hashlib.sha256()
    for path in sorted((REPO_ROOT / "backend/app/prompts").glob("*.md")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def run_metadata(system: str, split: str) -> dict[str, Any]:
    cfg = get_config()
    return {
        "system": system,
        "split": split,
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "model": cfg["model"]["chat"],
        "embedding": cfg["model"]["embedding"],
        "temperature": cfg["model"]["temperature"],
        "pipeline": cfg["pipeline"],
        "git_commit": _git("rev-parse", "--short", "HEAD"),
        "git_dirty": _git("status", "--porcelain") not in ("", "unknown"),
        "prompts_sha256": prompts_hash(),
    }


def previous_runs(results_dir: Path, system: str, split: str) -> list[Path]:
    runs = []
    for meta_path in results_dir.glob("*/run.json"):
        meta = json.loads(meta_path.read_text())
        if meta.get("system") == system and meta.get("split") == split:
            runs.append(meta_path.parent)
    return sorted(runs)


def read_outputs(path: Path) -> list[RunOutput]:
    if not path.exists():
        return []
    return [RunOutput.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def evaluate(
    system_fn: SystemFn,
    tickets: list[dict[str, Any]],
    out_dir: Path,
    metadata: dict[str, Any],
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    meta_path = out_dir / "run.json"
    if not meta_path.exists():
        meta_path.write_text(json.dumps(metadata, indent=2) + "\n")
    outputs_path = out_dir / "outputs.jsonl"
    done = {o.ticket_id for o in read_outputs(outputs_path)}
    todo = [t for t in tickets if t["id"] not in done]
    if done:
        log(f"resuming: {len(done)} done, {len(todo)} to go")

    with outputs_path.open("a", encoding="utf-8") as f:
        for i, ticket in enumerate(todo, 1):
            start = time.perf_counter()
            output = system_fn(ticket)
            f.write(output.model_dump_json() + "\n")
            f.flush()
            status = "escalated" if output.escalated else "answered"
            log(f"[{len(done) + i}/{len(tickets)}] {ticket['id']} {output.category}/{status} {time.perf_counter() - start:.1f}s")

    outputs = read_outputs(outputs_path)
    ids = {t["id"] for t in tickets}
    summary = summarize(tickets, [o for o in outputs if o.ticket_id in ids])
    if any("must_state" in t for t in tickets):
        from eval.order_metrics import summarize_orders

        summary["orders"] = summarize_orders(tickets, [o for o in outputs if o.ticket_id in ids])
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def format_summary(s: dict[str, Any]) -> str:
    esc = s["escalation"]
    lines = [
        f"tickets               {s['n_tickets']}",
        f"category acc / F1     {s['category']['accuracy']} / {s['category']['macro_f1']}",
        f"urgency acc           {s['urgency_accuracy']}",
        f"hit rate@k            {s['retrieval']['hit_rate']} (n={s['retrieval']['n']})",
        f"escalation P / R      {esc['precision']} / {esc['recall']}  (tp={esc['tp']} fp={esc['fp']} fn={esc['fn']} tn={esc['tn']})",
        f"citations valid       {s['citations']['all_citations_retrieved']} of {s['citations']['answered']} answered",
        f"schema valid 1st/any  {s['schema_validity']['first_try']} / {s['schema_validity']['after_retry']}",
        f"latency median / p95  {s['latency_ms_median']} / {s['latency_ms_p95']} ms",
        f"cost per ticket       ${s['cost_usd_per_ticket']}",
    ]
    if s.get("review"):
        att, rev = s["needs_attention"], s["review"]
        lines += [
            f"attention P / R       {att['precision']} / {att['recall']}  (escalated or flagged)",
            f"review verdicts       {rev['verdicts']}",
            f"flagged drafts        {rev['flagged_share']}  (flags kept {rev['kept_flags']} of {rev['raw_flags']} raw)",
        ]
    if s.get("orders"):
        o = s["orders"]
        lines += [
            f"order facts correct   {o['fact_pass']['k']} of {o['fact_pass']['n']} should-answer tickets",
            f"leaks                 {o['replies_with_leaks']['k']} of {o['replies_with_leaks']['n']} replies",
            f"facts not in records  {o['replies_with_invented_facts']['k']} of {o['replies_with_invented_facts']['n']} replies",
        ]
    lines.append("escalation rate by ticket type")
    lines += [f"  {t}".ljust(22) + f"{v['escalated']} (n={v['n']})" for t, v in s["escalation_by_type"].items()]
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one system over a ticket split and save outputs and metrics.")
    parser.add_argument("--system", required=True)
    parser.add_argument("--split", choices=["dev", "test", "orders_dev", "orders_test"], default="dev")
    parser.add_argument("--model", help="override model.chat from config.yaml for this run")
    parser.add_argument("--ids", help="comma-separated ticket ids, for quick checks")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume", type=Path, help="results folder of an interrupted run")
    parser.add_argument("--confirm-test", action="store_true", help="required to run on the held-out test split")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    systems = available_systems()
    if args.system not in systems:
        sys.exit(f"unknown system {args.system!r}; available: {', '.join(systems)}")
    cfg = get_config()
    if args.model:
        cfg["model"]["chat"] = args.model
    results_dir = repo_path(cfg["paths"]["eval_results_dir"])

    if args.split.endswith("test"):
        earlier = previous_runs(results_dir, args.system, args.split)
        if not args.confirm_test:
            sys.exit(f"{len(earlier)} earlier test run(s) of {args.system}. Tune on dev only; add --confirm-test to run on test.")
        print(f"note: {len(earlier)} earlier test run(s) of {args.system}")

    tickets = load_tickets(args.split)
    if args.ids:
        wanted = set(args.ids.split(","))
        tickets = [t for t in tickets if t["id"] in wanted]
    if args.limit:
        tickets = tickets[: args.limit]

    if args.resume:
        out_dir = args.resume.resolve()
        metadata = json.loads((out_dir / "run.json").read_text())
        if (metadata["system"], metadata["split"]) != (args.system, args.split):
            sys.exit(f"{out_dir} is a {metadata['system']}/{metadata['split']} run")
        cfg["model"]["chat"] = metadata["model"]
        wanted_ids = set(metadata["ticket_ids"])
        tickets = [t for t in load_tickets(args.split) if t["id"] in wanted_ids]
    else:
        metadata = run_metadata(args.system, args.split)
        metadata["ticket_ids"] = [t["id"] for t in tickets]
        model_slug = re.sub(r"[^a-zA-Z0-9.]+", "-", cfg["model"]["chat"]).strip("-")
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        out_dir = results_dir / f"{stamp}_{args.system}_{args.split}_{model_slug}"
    chat = cfg["model"]["chat"]
    problem = model_problem(chat)
    if problem:
        sys.exit(f"model {chat!r}: {problem}")
    done = {o.ticket_id for o in read_outputs(out_dir / "outputs.jsonl")}
    if any(t["id"] not in done for t in tickets):
        if env_var := missing_key(chat):
            sys.exit(f"model {chat!r}: {env_var} is not set in .env")
        if problem := ollama_problem(chat, cfg["model"]["embedding"]):
            sys.exit(problem)
        if problem := index_problem():
            sys.exit(problem)
    if metadata.get("git_dirty"):
        print("warning: uncommitted changes; this run may not be reproducible from git_commit")

    summary = evaluate(systems[args.system], tickets, out_dir, metadata)
    shown = out_dir.relative_to(REPO_ROOT) if out_dir.is_relative_to(REPO_ROOT) else out_dir
    print(f"\n{format_summary(summary)}\n\nsaved to {shown}")


if __name__ == "__main__":
    main()
