# Futoshiki Blitz — Fastest Inequality Grid Solver

[![make.fun bounty](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/competitions/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/janiyabautista613/futoshiki-blitz-dec17/rank.svg)](https://make.fun/competitions/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/janiyabautista613/futoshiki-blitz-dec17/reward.svg)](https://make.fun/competitions/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)

Entry for the [make.fun Futoshiki Blitz bounty](https://make.fun/competitions/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989):
solve batches of Futoshiki puzzles (N×N Latin square, N = 4..8, with
inequality clues) in the least CPU time. `main.py` (Python 3.13, standard
library only) reads the batch from `$MAKEFUN_INPUT_DIR/<id>.in` (falling back
to `/input`) and writes solved grids to `$MAKEFUN_OUTPUT_DIR/<id>.out`
(falling back to `/output`); run by hand it also accepts the batch on stdin.

## Approach

- **Bitmask domains** — each cell's candidates are an 8-bit mask; min/max and
  above/below trims are table lookups.
- **Inequality-chain bounds** up front: longest chain below/above a cell
  clips its domain before search starts.
- **Queue-driven propagation**: singleton elimination across row/column
  peers, and inequality bound trimming carried through empty cells in both
  directions.
- **Hidden singles + naked pairs** in rows/columns, scanned only in units
  whose cells changed since the last scan (dirty-unit tracking). Hidden
  singles are found with a seen-once/seen-twice OR trick — two ORs per cell.
- **Branching** on the most constrained cell (score `3·candidates − inequality
  degree`), values ascending, domains copied per branch (64 small ints).

Variants measured and rejected on the benchmark below: least-constraining
value order, inequality-directed value order, dom/deg branching, and hidden
pairs — each raised search-node counts on one of the two test sets.

## Benchmarks (local, Python 3.12, shared machine — best observed)

Generated hard set: 36 minimal-clue puzzles made like the hidden tests
(random Latin square → neighbour inequalities + givens → clues removed while
the solution stayed unique): twelve 8×8 many-inequality/few-given, eight 8×8
few-inequality, six 7×7, six 8×8 no-inequality, four 6×6.

| set | result |
| --- | --- |
| 36 generated hard puzzles | 20.3 ms total per pass, mean 0.56 ms, median 0.34 ms, worst 3.46 ms; 181 search nodes total |
| public practice file (31 puzzles) | ~15–19 ms per `run()`; 114 search nodes; output byte-exact vs reference |
| public examples (3 files) | all byte-exact vs reference, each well under the 1.9 s cap |

Correctness: `tests/test_solver.py` checks the sample, compares against
brute-force enumeration on random 4×4 puzzles, and validates every
constraint (Latin rows/columns, givens, inequalities) on random puzzles of
every size 4–8.

## License

MIT — see [LICENSE](LICENSE).
