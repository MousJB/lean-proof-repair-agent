from repairagent.agent import extract_code, keeps_statement, solve
from repairagent.lean import CompileResult, is_safe
from repairagent.report import curve

PROBLEM = {"name": "t", "informal": "x equals x", "statement": "theorem t (x : ℕ) : x = x"}
HEADER = "import Mathlib\n"


def code(proof: str) -> str:
    return f"```lean\ntheorem t (x : ℕ) : x = x := by\n  {proof}\n```"


def fake_compile(source: str) -> CompileResult:
    if "rfl" in source:
        return CompileResult(True, False, "")
    return CompileResult(False, False, "error: unsolved goals\n⊢ x = x")


def test_extract_and_statement():
    assert extract_code("a\n```lean\nfoo\n```") == "foo"
    assert extract_code("nothing") is None
    assert keeps_statement("theorem t (x : ℕ) :\n    x = x := by rfl", PROBLEM["statement"])
    assert not keeps_statement("theorem t (x : ℕ) : x + 0 = x := by rfl", PROBLEM["statement"])


def test_is_safe():
    assert is_safe("theorem a : 1 = 1 := by norm_num")
    assert not is_safe("import Lean\ntheorem a : True := trivial")
    assert not is_safe("#eval 1")
    assert is_safe("-- #eval in a comment\ntheorem a : True := trivial")


def test_repair_uses_feedback():
    answers = iter([code("simp_all"), code("rfl")])
    seen = []

    def chat(messages):
        seen.append(messages)
        return next(answers)

    out = solve(PROBLEM, HEADER, chat, fake_compile, max_attempts=5, mode="repair")
    assert out.solved_at == 2
    assert [a.status for a in out.attempts] == ["lean_error", "proved"]
    # the second call carries the first proof and Lean's error
    assert "unsolved goals" in seen[1][-1]["content"]
    assert len(seen[1]) == 4


def test_resample_has_no_feedback():
    answers = iter([code("simp_all"), code("rfl")])
    seen = []

    def chat(messages):
        seen.append(messages)
        return next(answers)

    out = solve(PROBLEM, HEADER, chat, fake_compile, mode="resample")
    assert out.solved_at == 2
    assert len(seen[1]) == 2


def test_gives_up_after_budget():
    out = solve(PROBLEM, HEADER, lambda m: code("simp_all"), fake_compile, max_attempts=3)
    assert out.solved_at is None and len(out.attempts) == 3


def test_changed_statement_is_rejected():
    changed = "```lean\ntheorem t (x : ℕ) : x + 0 = x := by rfl\n```"
    out = solve(PROBLEM, HEADER, lambda m: changed, fake_compile, max_attempts=1)
    assert out.attempts[0].status == "statement_changed"


def test_sorry_is_not_a_proof():
    out = solve(PROBLEM, HEADER, lambda m: code("sorry"), lambda s: CompileResult(True, True, ""), max_attempts=1)
    assert out.attempts[0].status == "sorry" and out.solved_at is None


def test_curve():
    rows = [{"solved_at": 1}, {"solved_at": 3}, {"solved_at": None}, {"solved_at": 2}]
    assert curve(rows, 3) == [0.25, 0.5, 0.75]


def test_subset_matches_generated_lean_file():
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    subprocess.run([sys.executable, str(root / "scripts" / "gen_statements.py"), "--check"], check=True)
