# lean-proof-repair-agent

A small agent that writes a Lean 4 proof, lets the compiler check it, and uses the compiler's error messages to fix it. It stops after 5 tries.

```
statement ──► LLM writes proof ──► lake env lean ──► ok? ──► done
                   ▲                                  │ no
                   └──── previous proof + Lean errors ┘
```

## What is measured

The test set is 40 problems taken from [miniF2F](https://github.com/openai/miniF2F) (high-school and competition problems: `mathd_algebra`, `mathd_numbertheory`, `algebra_*`, `induction_*`, `numbertheory_*`). The statements come from the Lean 4 port in [DeepSeek-Prover-V1.5](https://github.com/deepseek-ai/DeepSeek-Prover-V1.5/blob/main/datasets/minif2f.jsonl). I picked them at random from the statements between 60 and 320 characters that do not use `Finset`, then kept 40. Each one compiles on the pinned Mathlib: the CI builds `Statements/All.lean`, which holds all 40 with `sorry`.

The main figure is the **success rate against the number of attempts allowed**. To see how much the feedback helps, there is a second mode with the same budget and no feedback:

| Mode | Each retry sees |
|---|---|
| `repair` | its previous proof and Lean's error output |
| `resample` | nothing new: a fresh independent try |

A proof counts only if Lean accepts it with no `sorry` and the theorem statement is unchanged (checked on the text, so the agent cannot prove an easier statement). Code with `import`, `set_option`, `#eval`, `macro` and similar commands is refused before compiling.

## Run it

You need a Lean project with Mathlib built (for example [lean-lycee-proofs](https://github.com/MousJB/lean-lycee-proofs) after `lake exe cache get`) and an API key in `.env` (see `.env.example`). `models.json` lists the endpoints; any OpenAI-compatible API works.

```
pip install -e ".[dev]"
python -m repairagent.run --model deepseek --mode repair   --project ../lean-lycee-proofs
python -m repairagent.run --model deepseek --mode resample --project ../lean-lycee-proofs
python -m repairagent.report       # results/summary.md and results/curve.svg
```

Runs resume where they stopped, one JSON line per problem with every attempt and Lean's output.

## Results

Not run yet. What is tested without an API or Lean (`pytest`): the loop with fake model and compiler (feedback reaches the next prompt, `resample` does not get it, the budget is respected, a changed statement or a `sorry` is rejected), and the curve computation.

Limits to keep in mind: 40 problems is a small sample, so differences of a few points are noise. The easy `mathd_*` problems are often solved by `norm_num` or `omega` on the first try, which flattens the curve.
