"""Refute violations of the budget specification on every checked MIR path."""
from pathlib import Path
import z3 as z
from mir import MAX, interpret
from source import evaluate

args = z.Ints('pool free held spent last id kind amount')
pool, free, held, spent, last, seq, kind, amount = args
domain = z.And(*[z.And(0 <= v, v <= MAX) for v in args])
idle = z.And(held == 0, seq >= last + 1, amount >= 1)
active = z.And(held >= 1, last > 0, seq == last, free + held <= MAX)
# Independent specification in mathematical integers. Each row gives the guard
# and the delta of (pool, free, held, spent). Status and watermark are separate.
rules = [
    (z.And(idle, amount <= pool, free + amount <= MAX), (-amount, amount, 0, 0)),
    (z.And(idle, amount <= free, pool + amount <= MAX), (amount, -amount, 0, 0)),
    (z.And(idle, amount <= free), (0, -amount, amount, 0)),
    (z.And(active, amount <= held, spent + amount <= MAX), (0, held-amount, -held, amount)),
    (z.And(active, amount == 0), (0, held, -held, 0)),
]
eligible = [z.And(kind == i, guard) for i, (guard, _) in enumerate(rules, 1)]
admit = z.Or(*eligible)
total = pool + free + held + spent
cap, other, other_spent, closed = z.Ints('cap other other_spent closed')
# other is the sum of all other agents' available, reserved and spent balances.
invariant = z.And(0 <= other_spent, other_spent <= other, cap <= MAX,
                  total + other == cap, z.Implies(held > 0, last > 0))
# closed denotes any previously finalized reservation of this agent.
history = z.And(0 < closed, closed <= last, z.Implies(held > 0, closed < last))


def same(xs, ys):
    return z.And(*[a == b for a, b in zip(xs, ys, strict=True)])


def properties(out):
    p, f, h, s, watermark, flag = out
    yes = flag == 1
    finalizing = z.And(yes, z.Or(kind == 4, kind == 5))
    after = p + f + h + s
    exact = [z.Implies(condition, same(out, (*[x+d for x,d in zip(args[:4], delta, strict=True)], seq, 1)))
             for condition, (_, delta) in zip(eligible, rules, strict=True)]
    return {
        'admission': yes == admit,
        'exact_effects': z.And(*exact),
        'atomic_rejection': z.Implies(z.Not(yes), same(out, (*args[:5], 0))),
        'ranges': z.And(*[z.And(0 <= x, x <= MAX) for x in out], z.Or(flag == 0, yes)),
        'conservation': after == total,
        'pool_isolation': z.Implies(kind >= 3, p == pool),
        'exact_charge': s == spent + z.If(z.And(yes, kind == 4), amount, 0),
        'reserve': z.Implies(z.And(yes, kind == 3), z.And(held == 0, h == amount, h > 0, f+h == free)),
        'settlement': z.Implies(z.And(yes, kind == 4), z.And(amount <= held, f+amount == free+held)),
        'cancellation': z.Implies(z.And(yes, kind == 5), z.And(amount == 0, f == free+held, s == spent)),
        'reservation_binding': z.Implies(finalizing, z.And(held > 0, seq == last, seq > 0, h == 0, watermark == seq)),
        'freshness': z.And(watermark >= last, z.Implies(z.And(yes, z.Not(finalizing)), seq > last)),
        'no_replay_induction': z.Implies(history, z.And(z.Implies(yes, seq > closed),
                                       closed <= watermark, z.Implies(h > 0, closed < watermark))),
        'global_induction': z.Implies(invariant, z.And(after + other == cap, s + other_spent <= cap,
                                       s + other_spent + h <= cap, z.Implies(h > 0, watermark > 0))),
        'release_available': z.Implies(z.And(invariant, held > 0, seq == last,
                                      z.Or(z.And(kind == 4, amount <= held),
                                           z.And(kind == 5, amount == 0))), yes),
    }


def obligations():
    direct, unsafe = evaluate(Path('budget/src/lib.rt').read_text(), args, 6)
    paths, risk = interpret('budget', args, 6)
    cases = {'source_contracts': [unsafe], 'overflow_or_missing_return': [risk]}
    for path, output in paths:
        claims = properties(output)
        claims['source_equals_mir'] = same(output, direct)
        for key, claim in claims.items():
            cases.setdefault(key, []).append(z.And(path, z.Not(claim)))
    return {key: z.And(domain, z.Or(*bad)) for key, bad in cases.items()}


if __name__ == '__main__':
    for name, formula in obligations().items():
        solver = z.Solver()
        solver.add(formula)
        Path('build', name + '.smt2').write_text(solver.to_smt2())
        answer = solver.check()
        if answer != z.unsat:
            raise SystemExit(f'{name}: {solver.model() if answer == z.sat else solver.reason_unknown()}')
        print(name, 'UNSAT')
