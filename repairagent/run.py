"""    python -m repairagent.run --model deepseek --mode repair --project ../lean-lycee-proofs"""
from __future__ import annotations

import argparse
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from functools import partial
from pathlib import Path

from . import llm
from .agent import solve
from .lean import compile_lean

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="key in models.json")
    ap.add_argument("--mode", choices=["repair", "resample"], default="repair")
    ap.add_argument("--project", required=True, help="Lean project folder with Mathlib built")
    ap.add_argument("--max-attempts", type=int, default=5)
    ap.add_argument("--temperature", type=float, default=0.5)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()

    llm.load_env_file(ROOT / ".env")
    cfg = llm.load_models(ROOT / "models.json")[args.model]
    data = ROOT / "data" / "minif2f_subset.json"
    problems = json.loads(data.read_text(encoding="utf-8"))
    if args.limit:
        problems = problems[: args.limit]
    header = (ROOT / "data" / "HEADER.lean").read_text(encoding="utf-8")
    out = ROOT / "results" / f"{args.model}-{args.mode}.jsonl"
    out.parent.mkdir(exist_ok=True)
    done = {json.loads(l)["name"] for l in out.read_text(encoding="utf-8").splitlines()} if out.exists() else set()
    lock = threading.Lock()

    chat_fn = partial(llm.chat, cfg, temperature=args.temperature)
    compile_fn = partial(compile_lean, project_dir=args.project)

    def work(problem):
        outcome = solve(problem, header, chat_fn, compile_fn, args.max_attempts, args.mode)
        with lock:
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(outcome), ensure_ascii=False) + "\n")
        print(problem["name"], "solved at", outcome.solved_at, flush=True)

    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(work, [p for p in problems if p["name"] not in done]))


if __name__ == "__main__":
    main()
