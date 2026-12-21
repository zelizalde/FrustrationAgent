# lookup_residue

Reads one stored residue from CASBench, AlloBench, AlloPockets, or CryptoBench. The row is returned as stored. The tool does not retrain a model and does not edit the table.

## Call

`dataset`, `pdb_id`, `chain`, `residue`, and an optional insertion code.

The dataset name has to be one of `casbench`, `allobench`, `allopockets`, or `cryptobench`.

## What comes back

The site label, the wild-type amino acid, the FrustraMPNN score, the FrustrAI-Seq score, the stored frustration class, and the stored binding probability.

A blank binding probability is absent. It is not zero. A chain longer than 512 residues has no FrustrAI-Seq score.

## Class

The class follows the score that is present. A score of −1 or lower is class 0, highly frustrated. A score of 0.55 or higher is class 2, minimally frustrated. A score between those cutoffs is class 1, neutral.

## Examples

CASBench PDB 11ba, chain A, residue 14 is allosteric. FrustrAI-Seq is 0.5615301132202148, class 2. The binding probability is 0.662109.

CASBench PDB 1a9x, chain A, residue 1038 is in the table. FrustraMPNN is 1.3261752128601074, class 2. FrustrAI-Seq is blank, and the binding probability is absent.

CASBench PDB 9zzz is not in the table. The answer cites no residue.

## Refusal

A dataset outside the four benchmarks returns no row.
