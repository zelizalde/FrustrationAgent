# Tool cards

The layer has four tools. Each card states the call, what comes back, one checked example, and what the tool refuses.

- [lookup_residue](lookup_residue.md) reads one stored residue.
- [compare_sites](compare_sites.md) counts the labeled sites on one structure.
- [score_structure](score_structure.md) scores one structure with FrustraMPNN.
- [score_sequence](score_sequence.md) scores one sequence with FrustrAI-Seq.

A score of −1 or lower is class 0, highly frustrated. A score of 0.55 or higher is class 2, minimally frustrated. A score between those cutoffs is class 1, neutral. A blank binding probability is absent.
