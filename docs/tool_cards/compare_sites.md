# compare_sites

Counts the labeled sites on one structure. Rest residues are omitted. The tool reads the stored table and does not edit it.

## Call

`dataset` and `pdb_id`. An optional `chain` limits the count to that chain.

## Groups

| Dataset | Groups that are counted |
| --- | --- |
| CASBench | allosteric, catalytic, both |
| AlloBench | allosteric, active, both |
| AlloPockets | allosteric |
| CryptoBench | cryptic, noncryptic, both |

## Examples

CASBench PDB 11ba, the whole structure: 11 allosteric, 58 catalytic, 0 both.

The same structure, chain A only: 8 allosteric, 29 catalytic, 0 both.

AlloBench PDB 1frz: 2 allosteric, 8 active, 0 both.

AlloPockets PDB 1a3w: 22 allosteric.

CryptoBench PDB 1a4u: 40 cryptic, 0 noncryptic, 0 both.

## Refusal

A dataset outside the four benchmarks, or a structure that is not in the table, returns no counts.
