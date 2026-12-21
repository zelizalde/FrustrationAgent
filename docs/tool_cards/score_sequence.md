# score_sequence

Scores one amino-acid sequence with FrustrAI-Seq. A sequence longer than 512 residues is refused before the model is loaded.

## Call

`sequence`. Spaces are removed and the letters are read in uppercase. The scored alphabet is the standard twenty amino acids.

## What comes back

The length, and one FrustrAI-Seq value and class per position.

## Check

The peptide MQIFVKTLTG has length 10. The first value is 0.3273075222969055, class 1, neutral.

A sequence of 513 alanines is refused. The error says the sequence is longer than 512, so FrustrAI-Seq was not run.

## Refusal

An empty sequence, a sequence longer than 512, or a letter outside the twenty amino acids returns an error and no scores.
