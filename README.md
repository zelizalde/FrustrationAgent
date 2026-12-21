# FrustrationAgent

FrustrationAgent is a read-only agent over the frustration scores for CASBench, AlloBench, AlloPockets, and CryptoBench. The tools are written ahead of time. The agent chooses which tool to call and reports only the rows that came back.

**[Code](https://github.com/zelizalde/FrustrationAgent)** · **[Demo](#demo)** · **[Video](docs/demo/frustration-agent-demo.mp4)** · **[Tool cards](docs/tool_cards/)** · **[Visualization](#visualization)**

## Demo

The demo replays one saved critic transcript, then scores the ubiquitin example and checks it against the saved FireProt wild-type values.

```bash
scripts/run_demo.sh
```

The page serves the same tools on this machine only:

```bash
scripts/run_frontend.sh
```

Open http://127.0.0.1:8766. Ask a question or call one tool. The page prints that tool's output. The ubiquitin button runs the same structure check as the demo script.

The [video](docs/demo/frustration-agent-demo.mp4) is that demo: the CASBench 11ba question is accepted again, and ubiquitin returns 76 residues with mean absolute error 0 against the FireProt file.

## Visualization

A question becomes one or more tool calls. The tools return rows. The written answer may cite only those rows, and the critic accepts or rejects it.

```mermaid
flowchart LR
    question[Question] --> calls[Tool calls]
    calls --> rows[Returned rows]
    rows --> answer[Written answer]
    answer --> critic[Critic]
```

| Score | Class | Meaning |
| --- | --- | --- |
| −1 or lower | 0 | Highly frustrated |
| Between the cutoffs | 1 | Neutral |
| 0.55 or higher | 2 | Minimally frustrated |

A blank binding probability stays blank. The critic rejects an answer that calls it zero, cites a residue the tool did not return, or names a class other than the cutoff class.

## Tool cards

- [lookup_residue](docs/tool_cards/lookup_residue.md) reads one stored residue.
- [compare_sites](docs/tool_cards/compare_sites.md) counts the labeled sites on one structure. Rest residues are omitted.
- [score_structure](docs/tool_cards/score_structure.md) scores one structure with FrustraMPNN.
- [score_sequence](docs/tool_cards/score_sequence.md) scores one sequence with FrustrAI-Seq, and refuses a sequence longer than 512.

## What stays fixed

- A blank binding probability is absent. It is not zero.
- The critic accepts an answer only when every cited residue is in the tool rows and the class matches the cutoff.
- The layer does not train a model and does not edit the benchmark tables.

## Quick start

```bash
git clone https://github.com/zelizalde/FrustrationAgent.git
cd FrustrationAgent
python -m pip install -r requirements.txt
```

Install that into the environment that already has PyTorch, FrustraMPNN, and FrustrAI-Seq. The requirements file does not reinstall PyTorch. The scripts use `python3` on `PATH`. Set `FRUSTRA_PYTHON` when that interpreter is not the environment with the models. On the group DGX:

```bash
export FRUSTRA_PYTHON=/nfshome/zelizalde/miniconda3/envs/frustra/bin/python
```

The tables, structures, and model weights stay outside git. On this machine the defaults in `frustration_agent/paths.py` already point at them. Copy `.env.example` to `.env` only if those files move or you want a model API key.

The MCP server is `frustration_agent/server.py`.

## How a question is answered

The system prompt lists the four tools. The user's question is appended. The model returns JSON naming the calls, and `execute_calls` runs them. With no `OPENAI_API_KEY`, the demo parser reads a dataset name, a PDB id, a chain, and a residue number from the question instead. Paste coordinator JSON if you already know the calls.

## Evaluations

Evaluations are separate from the demo, in `evals/`. The development set has one prompt for each behavior of the four tools: a lookup in each dataset, a missing residue, a blank score, a site comparison for each dataset, one question that uses two tools, a refusal, a sequence the model must not score, one short sequence, and ubiquitin. Three held-out prompts stay unused until the edits are finished. The gold files hold the expected results and are not part of the prompt.

Each saved prompt records the tool result, the step count, the time, a short answer, whether that answer stays inside the tool rows, how many facts the answer states, and an estimated token count for the prompt plus the answer. The estimate is the character length divided by four. It is the same measure for every arm, and it is not a model bill.

`scripts/run_evals.sh` runs the development set three times and writes the outputs to `evals/runs/`. `evals/runs/baseline.json` is the previous run. Name a run with `--arm` when the run is one specific change:

```bash
scripts/run_evals.sh
scripts/run_evals.sh --arm current
scripts/compare_evals.sh
scripts/compare_evals.sh evals/runs/baseline.json evals/runs/arms/current.json evals/runs/arms/other.json
```

Two files list prompts that started passing, prompts that started failing, and prompts whose answer, step count, detail, or token estimate changed. Three or more files are arms. The first file is the control.

Unit tests check the cutoffs, the refusals, and the critic:

```bash
PYTHONPATH=. python -m pytest
```

## What is not in this repository

The residue index, the benchmark CSVs, the structure cache, and the FrustraMPNN and FrustrAI-Seq weights are local data. Docker is not used. This is not a copy of AlloAgent or Biomni.

## License

Apache License 2.0. See `LICENSE`. Keep that file and the copyright notice with any copy. `CITATION.cff` is the citation for the software.
