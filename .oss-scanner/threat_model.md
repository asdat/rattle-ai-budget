# Threat model: Rattle AI Budget

A budget kernel for AI agents (`budget/src/lib.rt`): a shared parent pool and per-agent free, held and spent units. Agents allocate, reclaim, reserve, settle an actual cost and cancel a reservation. It has no I/O, storage or network code. It is a research prototype.

## In-scope code

- `budget/src/lib.rt`: the Rattle kernel and its contracts. Main target.
- `proof/verify.py`, `proof/source.py`, `proof/mir.py`: the independent specification and the two symbolic interpreters. A soundness gap here is a finding.
- `check.sh`, `compile.sh` (if present), `tests/mutations.py`, `tests/*.txt` and `tests/*.expected`: the pipeline that strips contracts, compiles checked MIR and compares outputs.
- `replay.rs`: the example host. In scope only for parsing and for keeping exactly the state the kernel returns.
- `budget/proofs/Lib.antt`, `budget/BUILD.bazel`, `native.sh`: the native AnTT proof wiring.

## Adversarial inputs

- Every command field of `step`: `id`, `kind`, `amount`, any u64. Agents and their callers choose these.
- Any reachable state of the pool and one agent, plus arbitrary u64 states for the rejection and overflow properties.
- Command lines and the cap argument of the example host `replay.rs`.

The host is trusted to pass back the state the kernel returned and to serialize calls. Within that model, an attacker controls every command field.

## Properties that must hold

- Conservation: `pool + free + held + spent` is constant per step; summed over agents this bounds total spend by the cap.
- Spend is monotone and grows only by a settled amount that is at most the hold.
- Replay: a fresh command needs an ID above `last`; a hold closes only with its own ID; a closed ID never reopens.
- Atomic rejection; no overflow on any u64 input; a matching settle or cancel within the hold always succeeds.

## Out of scope

- Authentication and authorization of callers, roles and agents. Every README makes the host responsible for this; the kernel trusts the values it is given.
- Storage, crash recovery, concurrency and serialization of transitions. The host must serialize calls and commit every returned field atomically; two workers reading stale state can break the global invariants by design.
- Bugs in the upstream Rattle compiler, AnTT, rustc or Z3. Report those upstream (https://github.com/anthropics/rattle). A bug in this repository's own checkers (`proof/*.py`, `check.sh`, `compile.sh`, `tests/mutations.py`) that lets a wrong kernel pass *is* in scope.
- The GitHub workflows that bootstrap the compiler (hours of CPU on hosted runners) and their runtime cost.
- Behaviour the README documents as a limitation, unless the code does something different from the documentation.
- Provider invoices and token counts: the caller reports the actual cost and the kernel trusts it.

## Severity rubric

- **Critical:** An accepted command that creates units (total spend above the cap) or lets an agent spend more than it holds.
- **High:** Settling or cancelling with the wrong ID, settling twice, or a replayed ID accepted. A rejected command that changes state, or a reachable overflow or panic. A checker bug that lets such a kernel pass `./check.sh`.
- **Medium:** A valid reservation, settlement or cancellation rejected (an agent's funds stuck in a hold). The example host committing a state the kernel rejected.
- **Low:** Documentation mismatches; crashes of the example host on malformed input.

## Useful proof-of-concept types

- A Rust test that includes the contract-stripped kernel (`include!("build/budget.rs")`, produced by `./compile.sh` or `./check.sh`) and asserts on a concrete input tuple.
- A stdin transcript for the example host (`build/replay CAP < commands`) and the output line that violates the README.
- A Z3 model: a satisfying assignment for the negation of a property in `proof/verify.py`, or a property that is missing and the model that breaks it.
- A deliberately broken kernel that `./check.sh` still accepts (a missing case in `tests/mutations.py`). This demonstrates a checker soundness gap.

Run the suite offline with `docker build -f .oss-scanner/Dockerfile -t oss-rattle-ai-budget . && docker run --rm --network none oss-rattle-ai-budget`.
