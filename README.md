# FrustrationAgent

FrustrationAgent is a read-only agent over the frustration scores for CASBench, AlloBench, AlloPockets, and CryptoBench. The tools are written ahead of time. The agent chooses which tool to call and reports only the rows that came back.

## Highlights

- `lookup_residue` reads one stored residue, including the LBS-pLM binding probability.
- `compare_sites` lists the labeled sites on one structure. Rest residues are omitted.
- `score_structure` scores one structure with FrustraMPNN. `score_sequence` scores one sequence with FrustrAI-Seq, and refuses a sequence longer than 512.
- A score of −1 or lower is class 0, highly frustrated. A score of 0.55 or higher is class 2, minimally frustrated. A score between those cutoffs is class 1, neutral.
- A blank binding probability is absent. It is not zero.
- The critic accepts an answer only when every cited residue is in the tool rows, the class matches the cutoff, and a blank score stays blank.
- The layer does not train a model and does not edit the benchmark tables.

## Quick start

```bash
git clone https://github.com/zelizalde/FrustrationAgent.git
cd FrustrationAgent
python -m pip install -r requirements.txt
```

Install that into the environment that already has PyTorch, FrustraMPNN, and FrustrAI-Seq. The requirements file does not reinstall PyTorch. On the group DGX the command is:

```bash
/nfshome/zelizalde/miniconda3/envs/frustra/bin/python -m pip install -r requirements.txt
```

The tables, structures, and model weights stay outside git. On this machine the defaults in `frustration_agent/paths.py` already point at them. Copy `.env.example` to `.env` only if those files move or you want a model API key.

Run the demo:

```bash
scripts/run_demo.sh
```

That replays one saved critic transcript, then scores the ubiquitin example and checks it against the saved FireProt wild-type values.

Run the page:

```bash
scripts/run_frontend.sh
```

Open http://127.0.0.1:8766. Ask a question or call one tool. The page prints that tool's output. The ubiquitin button on the page runs the same structure check as the demo script.

The MCP server is `frustration_agent/server.py`. Cursor is pointed at it from `~/.cursor/mcp.json`.

## How a question is answered

The system prompt lists the four tools. The user's question is appended. The model returns JSON naming the calls, and `execute_calls` runs them. With no `OPENAI_API_KEY`, the demo parser reads a dataset name, a PDB id, a chain, and a residue number from the question instead. Paste coordinator JSON if you already know the calls.

## Demo and evaluations

The demo is the page and `scripts/run_demo.sh`. It shows how to use the tools.

Evaluations are separate, in `evals/`. `prompts_dev.json` is the set to edit against. `prompts_heldout.json` stays untouched until the system is finished. The gold files hold the expected tool results and are not part of the prompt. The starter set is small: simple, medium, and complex questions, including one question that asks for two tools. Grow the development set, and keep a mix of single-task and multi-task questions, before reporting a comparison. Run a finished check three times:

```bash
PYTHONPATH=. /nfshome/zelizalde/miniconda3/envs/frustra/bin/python evals/run_evals.py --split dev --repeats 3
PYTHONPATH=. /nfshome/zelizalde/miniconda3/envs/frustra/bin/python evals/run_evals.py --split heldout --repeats 3
```

Unit tests check the cutoffs, the refusals, and the critic:

```bash
PYTHONPATH=. /nfshome/zelizalde/miniconda3/envs/frustra/bin/python -m pytest
```

## What is not in this repository

The residue index, the benchmark CSVs, the structure cache, and the FrustraMPNN and FrustrAI-Seq weights are local data. Docker is not used. This is not a copy of AlloAgent or Biomni.

## License

Apache License 2.0. See `LICENSE`. Keep that file and the copyright notice with any copy. `CITATION.cff` is the citation for the software.
