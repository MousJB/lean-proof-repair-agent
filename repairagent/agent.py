"""The repair loop: write a proof, let Lean check it, feed the errors back, try again.

Two modes, so the value of the feedback can be measured:
  repair    each retry sees the previous proof and Lean's error messages
  resample  each try is independent (same budget, no feedback)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from .lean import CompileResult, is_safe

FENCE = re.compile(r"```[ \t]*(?:lean4?|Lean4?)?[ \t]*\n(.*?)```", re.S)
OPEN_FENCE = re.compile(r"```[ \t]*(?:lean4?|Lean4?)[ \t]*\n(.*)", re.S)

SYSTEM = (
    "You are an expert in Lean 4 and Mathlib. You are given a theorem statement and must replace `sorry` "
    "with a complete proof. The file already starts with the imports and `open` lines, so do not repeat them. "
    "Do not change the statement. Do not use `sorry`. Answer with one ```lean code block containing the "
    "theorem and its proof, and nothing else that matters."
)

MAX_FEEDBACK_CHARS = 3000


def extract_code(text: str) -> str | None:
    blocks = FENCE.findall(text)
    if blocks:
        return blocks[-1].strip()
    m = OPEN_FENCE.search(text)
    return m.group(1).strip() if m else None


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def keeps_statement(code: str, statement: str) -> bool:
    """The model must prove the given statement, not an easier one."""
    return norm(statement) in norm(code)


def first_prompt(problem: dict) -> str:
    return (
        f"Problem (informal): {problem['informal']}\n\n"
        f"Prove this theorem:\n```lean\n{problem['statement']} := by\n  sorry\n```"
    )


def feedback_prompt(code: str, output: str) -> str:
    return (
        "Lean rejected that proof. Here is the code and the compiler output. "
        "Fix the proof and answer with the full theorem again.\n\n"
        f"```lean\n{code}\n```\n\nLean output:\n```\n{output[:MAX_FEEDBACK_CHARS]}\n```"
    )


@dataclass
class Attempt:
    n: int
    code: str | None
    status: str  # proved | lean_error | sorry | statement_changed | no_code | forbidden | timeout
    output: str = ""


@dataclass
class Outcome:
    name: str
    solved_at: int | None
    attempts: list[Attempt] = field(default_factory=list)


def judge(code: str | None, problem: dict, header: str, compile_fn: Callable[[str], CompileResult]) -> Attempt:
    if code is None:
        return Attempt(0, None, "no_code", "No ```lean block found in the answer.")
    if not is_safe(code):
        return Attempt(0, code, "forbidden", "The code uses imports, set_option or metaprogramming, which are not allowed.")
    if not keeps_statement(code, problem["statement"]):
        return Attempt(0, code, "statement_changed", "The theorem statement was changed. Keep it exactly as given.")
    res = compile_fn(header.rstrip("\n") + "\n\n" + code + "\n")
    if res.timed_out:
        return Attempt(0, code, "timeout", res.output)
    if res.proved:
        return Attempt(0, code, "proved", res.output)
    if res.ok and res.sorry:
        return Attempt(0, code, "sorry", "The proof still uses sorry.\n" + res.output)
    return Attempt(0, code, "lean_error", res.output)


def solve(
    problem: dict,
    header: str,
    chat_fn: Callable[[list[dict]], str],
    compile_fn: Callable[[str], CompileResult],
    max_attempts: int = 5,
    mode: str = "repair",
) -> Outcome:
    assert mode in ("repair", "resample")
    outcome = Outcome(problem["name"], None)
    base = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": first_prompt(problem)}]
    messages = list(base)
    for n in range(1, max_attempts + 1):
        answer = chat_fn(messages)
        code = extract_code(answer)
        attempt = judge(code, problem, header, compile_fn)
        attempt.n = n
        outcome.attempts.append(attempt)
        if attempt.status == "proved":
            outcome.solved_at = n
            break
        if mode == "repair":
            messages = messages + [
                {"role": "assistant", "content": answer},
                {"role": "user", "content": feedback_prompt(code or "", attempt.output or attempt.status)},
            ]
        else:
            messages = list(base)
    return outcome
