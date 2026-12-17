# SPDX-License-Identifier: MIT
"""Futoshiki Blitz solver.

Bitmask domains + queue-driven constraint propagation (singleton
elimination in rows/columns, inequality bound trimming through empty
cells) + MRV branching. Inequality-chain bounds trim domains up front.
"""
import os
import sys

# peers[n][i] = tuple of cells sharing a row or column with cell i
_PEERS = {}
for _n in range(4, 9):
    _p = []
    for _r in range(_n):
        for _c in range(_n):
            _p.append(tuple(
                [_r * _n + k for k in range(_n) if k != _c] +
                [k * _n + _c for k in range(_n) if k != _r]))
    _PEERS[_n] = _p

# units[n] = rows + columns, each a tuple of cell indices
_UNITS = {}
_CELL_UNITS = {}  # cell -> bitmask of its row unit and column unit
for _n in range(4, 9):
    _UNITS[_n] = ([tuple(_r * _n + k for k in range(_n)) for _r in range(_n)] +
                  [tuple(k * _n + _c for k in range(_n)) for _c in range(_n)])
    _CELL_UNITS[_n] = [(1 << _r) | (1 << (_n + _c))
                       for _r in range(_n) for _c in range(_n)]

# Mask tables (domains are at most 8 bits): smallest/largest value in mask,
# values strictly above v / below v.
_MINV = [0] * 256
_MAXV = [0] * 256
for _m in range(1, 256):
    _MINV[_m] = (_m & -_m).bit_length()
    _MAXV[_m] = _m.bit_length()
_ABOVE = [0xFF ^ ((1 << _v) - 1) for _v in range(9)]  # values > v
_BELOW = [(1 << (_v - 1)) - 1 if _v else 0 for _v in range(9)]  # values < v


def solve(n, grid, ineq):
    """grid: flat list of givens (0=empty). ineq: flat list r1 c1 r2 c2...
    Returns flat list of solved values."""
    nn = n * n
    full = (1 << n) - 1
    peers = _PEERS[n]
    units = _UNITS[n]
    cell_units = _CELL_UNITS[n]
    minv = _MINV
    maxv = _MAXV
    above = _ABOVE
    below = _BELOW
    less = [[] for _ in range(nn)]    # less[i]: cells j with i < j
    greater = [[] for _ in range(nn)]  # greater[i]: cells j with j < i
    deg = [0] * nn
    ineq_cells = []
    for k in range(0, len(ineq), 4):
        a = ineq[k] * n + ineq[k + 1]
        b = ineq[k + 2] * n + ineq[k + 3]
        less[a].append(b)
        greater[b].append(a)
        if deg[a] == 0:
            ineq_cells.append(a)
        if deg[b] == 0:
            ineq_cells.append(b)
        deg[a] += 1
        deg[b] += 1

    dom = [full] * nn
    for i, v in enumerate(grid):
        if v:
            dom[i] = 1 << (v - 1)

    # Inequality-chain bounds: lo[i] = length of longest chain ending at i,
    # hi[i] = longest chain starting at i. Value must lie in (lo, n-hi].
    if ineq:
        lo = [0] * nn
        hi = [0] * nn
        for _ in range(n):
            changed = False
            for i in ineq_cells:
                li = lo[i] + 1
                for j in less[i]:
                    if lo[j] < li:
                        lo[j] = li
                        changed = True
                hj = hi[i] + 1
                for j in greater[i]:
                    if hi[j] < hj:
                        hi[j] = hj
                        changed = True
            if not changed:
                break
        for i in ineq_cells:
            if lo[i] or hi[i]:
                dom[i] &= full ^ ((1 << lo[i]) - 1)
                dom[i] &= (1 << (n - hi[i])) - 1

    def propagate(dom, queue):
        """Shrink domains in place; queue holds cells that just shrank.
        Returns False on contradiction. Hidden singles are scanned only
        in units (rows/columns) whose cells changed since the last scan."""
        inq = bytearray(nn)
        dirty = 0
        for i in queue:
            inq[i] = 1
            dirty |= cell_units[i]
        while True:
            while queue:
                i = queue.pop()
                inq[i] = 0
                d = dom[i]
                d0 = d
                if d == 0:
                    return False
                if d & (d - 1) == 0:  # singleton: remove from peers
                    nd_bit = ~d
                    for p in peers[i]:
                        pd = dom[p]
                        if pd & d:
                            pd &= nd_bit
                            if pd == 0:
                                return False
                            dom[p] = pd
                            dirty |= cell_units[p]
                            if not inq[p]:
                                inq[p] = 1
                                queue.append(p)
                li = less[i]
                gi = greater[i]
                if li or gi:
                    # Inequality bounds through i, both directions.
                    keep_above = above[minv[d]]  # values > min(i)
                    keep_below = below[maxv[d]]  # values < max(i)
                    for j in li:       # i < j: j > min(i), i < max(j)
                        jd = dom[j]
                        nj = jd & keep_above
                        if nj != jd:
                            if nj == 0:
                                return False
                            dom[j] = nj
                            dirty |= cell_units[j]
                            if not inq[j]:
                                inq[j] = 1
                                queue.append(j)
                        lim = below[maxv[dom[j]]]
                        if d & ~lim:
                            d &= lim
                            if d == 0:
                                return False
                            dom[i] = d
                            keep_above = above[minv[d]]
                    for j in gi:       # j < i: j < max(i), i > min(j)
                        jd = dom[j]
                        nj = jd & keep_below
                        if nj != jd:
                            if nj == 0:
                                return False
                            dom[j] = nj
                            dirty |= cell_units[j]
                            if not inq[j]:
                                inq[j] = 1
                                queue.append(j)
                        lim = above[minv[dom[j]]]
                        if d & ~lim:
                            d &= lim
                            if d == 0:
                                return False
                            dom[i] = d
                            keep_below = below[maxv[d]]
                    # If i shrank while processing, some effects may not
                    # have fired yet; requeue it.
                    if d != d0:
                        dirty |= cell_units[i]
                        if not inq[i]:
                            inq[i] = 1
                            queue.append(i)
            if not dirty:
                return True
            # Hidden singles in dirty units: a value that fits in only
            # one cell of a row/column must go there. once & ~twice
            # finds such values with two ORs per cell.
            while dirty:
                bit = dirty & -dirty
                dirty ^= bit
                unit = units[bit.bit_length() - 1]
                once = 0
                twice = 0
                for i in unit:
                    d = dom[i]
                    twice |= once & d
                    once |= d
                if once != full:
                    return False  # some value fits nowhere in unit
                # Naked pairs: two cells sharing the same two values
                # reserve them; remove from the rest of the unit.
                for a in range(n):
                    da = dom[unit[a]]
                    if da.bit_count() != 2:
                        continue
                    for b in range(a + 1, n):
                        if dom[unit[a]] != da or dom[unit[b]] != da:
                            continue
                        for c in range(n):
                            if c == a or c == b:
                                continue
                            i = unit[c]
                            nd = dom[i] & ~da
                            if nd != dom[i]:
                                if nd == 0:
                                    return False
                                dom[i] = nd
                                dirty |= cell_units[i]
                                if not inq[i]:
                                    inq[i] = 1
                                    queue.append(i)
                hidden = once & ~twice
                while hidden:
                    vbit = hidden & -hidden
                    hidden ^= vbit
                    for i in unit:
                        if dom[i] & vbit:
                            if dom[i] != vbit:
                                dom[i] = vbit
                                dirty |= cell_units[i]
                                if not inq[i]:
                                    inq[i] = 1
                                    queue.append(i)
                            break
                if queue:
                    break

    def search(dom):
        # Branch on the most constrained cell: fewest candidates, with
        # inequality degree breaking near-ties (score = 3*candidates-deg).
        best = -1
        best_score = 999
        for i in range(nn):
            d = dom[i]
            if d & (d - 1):
                score = d.bit_count() * 3 - deg[i]
                if score < best_score:
                    best_score = score
                    best = i
        if best < 0:
            return dom
        d = dom[best]
        while d:
            bit = d & -d
            d ^= bit
            nd = dom[:]
            nd[best] = bit
            if propagate(nd, [best]):
                r = search(nd)
                if r is not None:
                    return r
        return None

    # Only cells already shrunk (givens, chain-trimmed) can start
    # propagation; every later shrink queues and dirties its units.
    if not propagate(dom, [i for i in range(nn) if dom[i] != full]):
        return [0] * nn
    sol = search(dom)
    return [d.bit_length() for d in sol]


def run(data):
    nums = list(map(int, data.split()))
    pos = 1
    out_lines = []
    for _ in range(nums[0]):
        n, k = nums[pos], nums[pos + 1]
        pos += 2
        grid = nums[pos:pos + n * n]
        pos += n * n
        ineq = nums[pos:pos + 4 * k]
        pos += 4 * k
        sol = solve(n, grid, ineq)
        for r in range(n):
            out_lines.append(' '.join(map(str, sol[r * n:(r + 1) * n])))
    return ('\n'.join(out_lines) + '\n').encode()


def main():
    in_dir = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    name = None
    try:
        for f in os.listdir(in_dir):
            if f.endswith('.in'):
                name = f
                break
    except OSError:
        pass
    if name is None:
        data = sys.stdin.buffer.read()
        if data.strip():
            sys.stdout.buffer.write(run(data))
        return
    with open(os.path.join(in_dir, name), 'rb') as fh:
        data = fh.read()
    result = run(data)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + '.out'), 'wb') as fh:
        fh.write(result)


if __name__ == '__main__':
    main()
