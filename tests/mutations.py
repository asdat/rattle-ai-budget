"""Require a concrete witness for each deliberate bug in a temporary copy."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import z3

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'proof'))
from verify import obligations

source = (root / 'budget/src/lib.rt').read_text()
header, body = source.split('\n{\n')
bugs = [
    ('no_replay_induction', 'id > last', 'id >= last'),
    ('reservation_binding', 'id == last', 'id >= last'),
    ('overflow_or_missing_return', 'amount <= pool && ', ''),
    ('overflow_or_missing_return', 'spent <= u64::MAX - amount', 'spent <= u64::MAX'),
    ('conservation', 'pool - amount', 'pool'),
    ('conservation', 'pool + amount', 'pool'),
    ('reserve', 'free - amount, amount', 'free, amount'),
    ('exact_charge', 'spent + amount, id', 'spent, id'),
    ('settlement', 'free + held - amount', 'free + held'),
    ('cancellation', 'free + held, 0', 'free, 0'),
    ('admission', 'kind == 5 && amount == 0', 'kind == 5'),
    ('release_available', 'amount <= held', 'amount < held'),
    ('atomic_rejection', 'spent, last, 0', 'spent, id, 0'),
]
with tempfile.TemporaryDirectory() as work:
    os.chdir(work)
    Path('budget/src').mkdir(parents=True)
    for prop, old, new in bugs:
        if old not in body:
            raise RuntimeError(old)
        Path('budget/src/lib.rt').write_text(header + "\n{\n" + body.replace(old, new, 1))
        subprocess.run([root / 'compile.sh'], check=True)
        s = z3.Solver()
        s.add(obligations()[prop])
        if s.check() != z3.sat:
            raise RuntimeError(f'No counterexample for {prop} after changing {old}')
        print('Detected', prop, old.strip())
    os.chdir(root)
