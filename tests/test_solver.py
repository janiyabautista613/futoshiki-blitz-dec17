# SPDX-License-Identifier: MIT
"""Correctness checks: brute force on 4x4, constraint validation on
random Latin-square-derived puzzles of every size 4..8."""
import itertools
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import main as M


def valid(n, grid, ineq, sol):
    if sorted(sol) != sorted(list(range(1, n + 1)) * n):
        return False
    for r in range(n):
        if sorted(sol[r * n:(r + 1) * n]) != list(range(1, n + 1)):
            return False
        if sorted(sol[k * n + r] for k in range(n)) != list(range(1, n + 1)):
            return False
    for i, v in enumerate(grid):
        if v and sol[i] != v:
            return False
    for k in range(0, len(ineq), 4):
        a = ineq[k] * n + ineq[k + 1]
        b = ineq[k + 2] * n + ineq[k + 3]
        if not sol[a] < sol[b]:
            return False
    return True


def brute(n, grid, ineq):
    """All solutions by row permutations with column pruning (n=4)."""
    sols = []
    perms = list(itertools.permutations(range(1, n + 1)))

    def rec(r, rows, col_used):
        if r == n:
            sol = [v for row in rows for v in row]
            if valid(n, grid, ineq, sol):
                sols.append(sol)
            return
        for p in perms:
            if any(grid[r * n + c] and grid[r * n + c] != p[c] for c in range(n)):
                continue
            if any(col_used[c] >> (p[c] - 1) & 1 for c in range(n)):
                continue
            rec(r + 1, rows + [p],
                [col_used[c] | (1 << (p[c] - 1)) for c in range(n)])

    rec(0, [], [0] * n)
    return sols


def rand_latin(n, rng):
    rows = list(range(n)); cols = list(range(n)); syms = list(range(1, n + 1))
    rng.shuffle(rows); rng.shuffle(cols); rng.shuffle(syms)
    return [syms[(rows[r] + cols[c]) % n] for r in range(n) for c in range(n)]


def test_bruteforce_4x4():
    rng = random.Random(7)
    for _ in range(30):
        sol = rand_latin(4, rng)
        grid = [v if rng.random() < 0.35 else 0 for v in sol]
        ineq = []
        for r in range(4):
            for c in range(4):
                for dr, dc in ((0, 1), (1, 0)):
                    r2, c2 = r + dr, c + dc
                    if r2 < 4 and c2 < 4 and rng.random() < 0.4:
                        a, b = r * 4 + c, r2 * 4 + c2
                        ineq += [r, c, r2, c2] if sol[a] < sol[b] else [r2, c2, r, c]
        got = M.solve(4, grid, ineq)
        assert valid(4, grid, ineq, got)
        assert got in brute(4, grid, ineq)


def test_random_all_sizes():
    rng = random.Random(11)
    for n in range(4, 9):
        for _ in range(40):
            sol = rand_latin(n, rng)
            grid = [v if rng.random() < 0.25 else 0 for v in sol]
            ineq = []
            for r in range(n):
                for c in range(n):
                    for dr, dc in ((0, 1), (1, 0)):
                        r2, c2 = r + dr, c + dc
                        if r2 < n and c2 < n and rng.random() < 0.35:
                            a, b = r * n + c, r2 * n + c2
                            ineq += [r, c, r2, c2] if sol[a] < sol[b] else [r2, c2, r, c]
            got = M.solve(n, grid, ineq)
            assert valid(n, grid, ineq, got), (n, grid, ineq, got)


def test_sample():
    data = (b"1\n4 6\n0 0 0 0\n3 0 0 0\n4 0 0 0\n0 0 0 0\n"
            b"0 0 0 1\n0 1 0 2\n0 2 0 3\n1 2 1 3\n2 3 2 2\n3 1 3 0\n")
    assert M.run(data) == b"1 2 3 4\n3 4 1 2\n4 3 2 1\n2 1 4 3\n"


if __name__ == '__main__':
    test_sample()
    test_bruteforce_4x4()
    test_random_all_sizes()
    print('all tests passed')
