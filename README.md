# Rattle AI Budget

[![Native Rattle](https://github.com/asdat/rattle-ai-budget/actions/workflows/native.yml/badge.svg)](https://github.com/asdat/rattle-ai-budget/actions/workflows/native.yml)
[![Symbolic checks](https://github.com/asdat/rattle-ai-budget/actions/workflows/check.yml/badge.svg)](https://github.com/asdat/rattle-ai-budget/actions/workflows/check.yml)

Give a team of agents one spending limit. Reserve the maximum cost before each model call, settle the invoice once and put unused units back into the agent's available balance. The [Rattle function](budget/src/lib.rt) makes each decision using integer units, such as microdollars.

## Follow 1,000 units through two agents

A writer gets 600 units and a critic gets 400. Both reserve funds. The writer reserves 250 but spends 180, so 70 comes back. A duplicate invoice changes nothing. The critic cancels its reservation. The parent reclaims the writer's remaining 420 and gives it to the critic, who can now spend 820.

| After | Parent pool | Writer free / held / spent | Critic free / held / spent |
| --- | ---: | ---: | ---: |
| Allocation | 0 | 600 / 0 / 0 | 400 / 0 / 0 |
| Both reservations | 0 | 350 / 250 / 0 | 0 / 400 / 0 |
| Settlement and cancellation | 0 | 420 / 0 / 180 | 400 / 0 / 0 |
| Reallocation | 0 | 0 / 0 / 180 | 820 / 0 / 0 |
| Final invoice | 0 | 0 / 0 / 180 | 0 / 0 / 820 |

Replay the [commands](tests/team.txt) with Rust 1.92.0 and a POSIX shell. Compare the output to the [trace](tests/team.expected). Each line prints the shared pool and the selected agent's state.

```sh
./compile.sh
rustc --edition 2024 -C overflow-checks=yes replay.rs -o build/replay
build/replay 1000 < tests/team.txt
```

## Protocol

Start a budget period with the entire cap in the parent pool and zeros for all agent fields. For each authorized command, pass the current pool and one agent's state to the function. Commit the returned pool and agent state together. Keep every other agent unchanged.

```text
step(pool, free, held, spent, last, id, kind, amount)
 -> (pool, free, held, spent, last, accepted)
```

All inputs are u64. The CLI accepts `agent id action units`. IDs are scoped to one agent and period. The first three commands require an idle agent, a positive amount and an ID greater than last.

| Kind | CLI action | Effect |
| --- | --- | --- |
| 1 | allocate | Move units from the shared pool to the agent. |
| 2 | reclaim | Return available units to the shared pool. |
| 3 | reserve | Move available units into a hold. Its ID becomes last. |
| 4 | settle | Use the open ID and an actual cost from zero through the hold. Release the remainder. |
| 5 | cancel | Use the open ID and amount zero. Release the full hold. |

A rejection returns 0 and preserves all state. An accepted command returns 1. Each agent has one open reservation slot. Distinct agents can hold funds simultaneously. A closed ID can never reopen. At the maximum ID, a hold can still close, but no fresh command fits in that agent's sequence.

## What the proof covers

[Native Rattle](.github/workflows/native.yml) builds the total function and checks 12 postconditions with AnTT, including conservation, monotonic spending, atomic rejection and the effects of the five commands. To reproduce on Linux, put Bazelisk on PATH as bazel and run `RATTLE_HOME=/path/to/bootstrapped/rattle ./native.sh`.

[Symbolic checks](.github/workflows/check.yml) cover the full u64 input domain. [Z3](proof/verify.py) checks 18 negated properties, including exact admission against a separate table of balance changes, absence of arithmetic overflow and agreement between the source and checked Rust MIR after contract removal. The workflow uploads the SMT-LIB queries and MIR. It also runs two traces and demands a counterexample for each of [13 deliberate defects](tests/mutations.py).

The global argument uses induction over serialized commands.

- Initially the pool equals the cap and every agent balance is zero. Each step preserves **pool + sum of all agents' free, held and spent units = cap**. The induction query represents all untouched agents by their aggregate balances. Nonnegative balances bound total spending by the cap.
- Initially there are no closed IDs. Closing a reservation clears the hold and keeps its ID as last. For any previously closed ID, the induction query preserves its position at or below last and strictly below any active ID. No accepted command can reuse it.
- In a valid state a matching cancellation or settlement within the hold always succeeds. This checks that the implementation cannot satisfy safety by denying every request.

Run the symbolic checks with Python 3.12 and Rust 1.92.0.

```sh
python3 -m venv build/venv
. build/venv/bin/activate
python3 -m pip install z3-solver==4.15.4.0
./check.sh > build/results.txt
diff -u VERIFICATION.txt build/results.txt
```

## Integration boundary

The proofs cover the accounting transition. The CLI is an offline demonstration. The symbolic checks rely on the restricted source and MIR interpreters, compiler and solver. The host must authenticate agent identities and invoices, authorize transfers, isolate budget periods, prevent rollback and serialize updates to the shared pool. Persist a successful reservation before dispatch. Retain the agent's watermark even when its available balance is zero.

Enforce a real upper bound at the provider. An invoice above the hold is rejected and leaves the hold open for reconciliation. A timeout alone cannot establish that a call was free. Cancel only after confirming there will be no charge. Provider billing, retries, storage and concurrent host code are outside the proof.

[More Rattle projects](https://github.com/asdat/awesome-rattle) · [Apache License 2.0](LICENSE)
