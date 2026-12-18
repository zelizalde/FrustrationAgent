# Contributing to FrustrationAgent

FrustrationAgent is the read-only frustration layer for CASBench, AlloBench, AlloPockets, and CryptoBench. The tools are written ahead of time. The agent chooses which of those tools to call.

By contributing you agree that your contribution is licensed under the Apache License 2.0, the licence of this repository (see [`LICENSE`](LICENSE)).

## Before you start

- Read the tool list and the class cutoffs in [`README.md`](README.md).
- Open an issue first for anything larger than a fix.

## Adding or changing a tool

1. Implement the function in [`frustration_agent/tools.py`](frustration_agent/tools.py). The benchmark tools read the residue index. The scoring tools call the existing models. Neither writes a benchmark table.
2. Register it in [`frustration_agent/server.py`](frustration_agent/server.py) and in the tool map in [`frustration_agent/loop.py`](frustration_agent/loop.py), so the system prompt and the page can call it.
3. Add a unit test in `tests/`. A known answer comes from the residue index or from the saved ubiquitin reference, and it is checked outside the prompt the agent sees.
4. Keep the large tables, structures, and weights outside git. Paths belong in environment variables, with the defaults in [`frustration_agent/paths.py`](frustration_agent/paths.py).

## Checks

```bash
python -m pytest
scripts/run_evals.sh
scripts/compare_evals.sh
```

`scripts/run_evals.sh` saves a new run. `scripts/compare_evals.sh` sets that run beside `evals/runs/baseline.json`. Pass `--arm name` to keep a named copy under `evals/runs/arms/`, then give `compare_evals.sh` three or more files when more than two versions need to sit side by side. Leave `evals/prompts_heldout.json` untouched until the system is finished.
