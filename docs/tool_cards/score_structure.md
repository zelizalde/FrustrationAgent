# score_structure

Scores one structure with FrustraMPNN. The score is computed for this call. It is not written back into a benchmark table.

## Call

A four-character `pdb_id` for a structure already in the project PDB cache, or a `path` inside that cache or the ubiquitin example directory.

A path outside those two directories is rejected.

## What comes back

One wild-type score per residue: chain, sequence position, residue number, amino acid, FrustraMPNN value, and the class of that value.

## Check

The ubiquitin example, `1ubq`, has 76 residues. The first wild-type value is 1.1404218673706055, class 2. The demo requires the mean absolute error against the saved FireProt wild-type file to be under 0.000001. The current check matches with error 0.

## Refusal

A missing structure, a PDB id that is not four characters, or a path outside the project directories returns an error and no scores.
