# spirecomm + Slay the Spire LLM FYP

This directory contains the local `spirecomm` package together with the runtime controllers, logs, checkpoints, and research documentation used by the FYP.

The original `spirecomm` package provides Python-side communication with ForgottenArbiter's CommunicationMod. The FYP extends that base with:

- LLM gameplay control;
- constrained legal-action selection;
- structured experiment logging;
- watchdog and transition recovery;
- post-run reflection;
- persistent cross-run memory;
- cumulative/focused playbook retrieval;
- authoritative human-teaching workflows;
- persistent deck planning;
- sticky within-turn combat planning;
- frozen datasets and longitudinal checkpoints.

## Current operation (through Run 63)

Recent A10 Runs 58–63 used the [v1.7.3 opt-in launcher](docs/OPTIONAL_STRUCTURED_OUTPUT_V173.md). The default `test_connection.py` remains v1.7.2. Do not change the local CommunicationMod command because of repository cleanup. Complete the current review before the next run. See [all C2 trajectories](../trajectories/C2/).

The controller chain, policy modules, tests, seed/progress files and live reflection paths have not changed. The setup descriptions below are historical, not instructions to reactivate older versions.

## Active entry point and stable workflow

**Active Run 57 new attempt+ v1.7.2:** The existing CommunicationMod
entry point `test_connection.py` now imports `test_connection_c2_v172.py`.
After the original Run-57 attempt paused on malformed card-reward JSON and was
backed up and closed, v1.7.2 adds strict card-reward validation, bounded
retry, unambiguous score-word repair, explicit pause markers and new-attempt
logging. **It does not resume the closed game or mark it as completed.** See
[Run-57 interruption and v1.7.2 restart guide](docs/RUN57_INTERRUPTED_V172.md).
The historical [Run-56 v1.7.1 guide](docs/RUN56_CONTROLLER_V171.md) and its
source stay unchanged. The local Run-55 write-once checkpoint is still required.


**Historical Run 55 (v1.7.0):** `test_connection_c2_run55.py` was the
active controller for Run 55, gated on the finalized Run-54 boundary. That
version remains available for exact provenance; it is not the Run 56 launcher.
See [Run-55 v1.7 guide](docs/RUN55_CONTROLLER_V17.md).


CommunicationMod launches `spirecomm/test_connection.py`, intentionally a
**small controller launcher**. For the new Run-57 attempt onward it imports the v1.7.2
controller, inheriting v1.7.1, v1.7.0 then v1.6.1. The v1.6.1 layer was introduced
at Run 49 as `test_connection_c2_run49.py`,
which adds duplicate-card equivalence and X-cost verifier guards to `test_connection_c2_run48.py`,
which adds exact-target sticky-plan binding and feasibility checks to
`test_connection_c2_run43.py`,
which adds a scoped human correction and conservative verifier gates to
`test_connection_c2_a10.py`. The latter extends
the preserved `test_connection_c2_stable.py` v1.4 gameplay controller. That
controller dynamically imports versioned v1.0–v1.3.1 modules; therefore the
historical controller files still belong in the root.

The Run-37 stable activation was completed with the historical
`archive/legacy_tools/activate_c2_stable.py` utility. Run 37 achieved the
first A0 win; Run 38 was an A1 loss, and the user reported its feedback was
ingested into the cumulative playbook through Run 38. Runs 39–42 executed at **Ascension 10**; Run 42 was reported finalized locally.
Runs 43–47 executed with the v1.5 Neow-supersession intervention. Run 48 used v1.6.0 and ended LOSS at Floor 13 (score 134); the reviewer reports feedback finalized. v1.6.1 is prepared for Run 49; its live outcome is not verified.

For normal ongoing use, **do not run historical activators or old freeze tools**. The one-time Run-48 boundary checkpoint is REQUIRED before v1.6.1 activation; the previous Run-47 archive should be preserved.
Use `reflection/feedback_app.py` for authoritative verbatim teaching and
optional evidence-linked corrections, and
`spirecomm/finalize_pending_review.py` only when offline recovery is needed.

See [Run-49 controller cutover](docs/RUN49_CONTROLLER_V161.md),
[Run-48 historical intervention](docs/RUN48_CONTROLLER_V16.md),
[Run-43 controller history](docs/RUN43_ACTIVE_SUPERSESSION.md),
[A10 historical setup](docs/A10_ACTIVE_REVIEW_RUN39.md),
[Repository file guide](docs/REPO_FILE_GUIDE.md) and
[System architecture](docs/SYSTEM_ARCHITECTURE_AND_RETROSPECTIVE.md).
Historical runs must always be attributed using event metadata, not the
present version of `test_connection.py`.

## Controller history

Important continual controller files remain in this directory because later versions dynamically import earlier ones.

```text
test_connection_c2_continual_v1.py
test_connection_c2_continual_v1_1.py
test_connection_c2_continual_v1_1_1.py
test_connection_c2_continual_v1_1_2.py
test_connection_c2_continual_v1_2.py
test_connection_c2_continual_v1_2_1.py
test_connection_c2_continual_v1_3.py
test_connection_c2_continual_v1_3_1.py
test_connection_c2_stable.py
test_connection_c2_a10.py
test_connection_c2_run43.py
test_connection_c2_run48.py
test_connection_c2_run49.py
test_connection_c2_run55.py
```

They are intentionally **not moved into a cosmetic subdirectory**, because doing so would break historical import paths and reduce reproducibility.

`test_connection_c2_continual_v1_1_2.py` was developed but not used as a completed-run experimental phase.

## Final matched experiment

The controlled B2/C2 experiment is complete and frozen.

Final controllers:

- `test_connection_b2_v1_1_1.py` — autonomous B2 control;
- `test_connection_c2_v1_2_1.py` — authoritative human-taught C2 treatment.

Headline result:

| Metric | B2 | C2 |
|---|---:|---:|
| Mean floor | 18.73 | **27.33** |
| Median floor | 16 | **23** |
| Mean score | 144.60 | **251.47** |
| Act 2+ | 6/15 | **13/15** |
| Act 3 | 0/15 | **2/15** |
| Wins | 0 | 0 |

Canonical controlled protocol:

```text
docs/protocols/B2_C2_FINAL_PROTOCOL.md
```

Final analysis:

```text
docs/FINAL_B2_C2_ANALYSIS.md
```

## Logs and checkpoints

Active continual structured log:

```text
run_events_c2.jsonl
```

Supporting logs can include:

```text
agent_debug_c2.log
sts_messages_c2.log
state_dumps_c2.jsonl
```

Important continual checkpoints:

```text
runs/C2_continual_v1_0_through_run28/
runs/C2_continual_through_run32_pre_v1_2/
```

See `runs/README.md` for the complete archive guide.

## Run 48 activation

For local setup and the required one-time checkpoint, use [Run-48 v1.6 guide](docs/RUN48_CONTROLLER_V16.md). Preserve existing local event logs, playbook and raw teaching. Run 48 has **not** been verified live; the code and offline tests are ready.

## Safe controller transitions

A `RUN_END` can exist before the run's feedback/reflection pipeline is complete.

At a controller-version boundary, verify:

```text
POST_RUN_REFLECTION_COMPLETE == latest completed run
playbook updated_through_run == latest completed run
```

Historical finalize-only wrappers have moved into `archive/legacy_tools/`.
Use `finalize_pending_review.py` for the current offline recovery workflow.

## CommunicationMod

CommunicationMod allows an external process to exchange commands and game-state JSON with Slay the Spire.

Original project:

```text
https://github.com/ForgottenArbiter/CommunicationMod
```

## Package installation

The legacy package can still be installed from this directory with:

```bash
python setup.py install
```

The FYP controller additionally requires the OpenAI Python SDK and an `OPENAI_API_KEY`.

## Documentation

Start at:

```text
docs/README.md
```

Key references:

- `docs/EXPERIMENTS.md`
- `docs/PROJECT_LOG.md`
- `docs/CONTINUAL_C2_STATUS.md`
- `docs/CONTROLLER_HISTORY.md`
- `docs/LEARNING_PIPELINE.md`
- `docs/HUMAN_FEEDBACK_MECHANISM.md`
- `docs/LOGGING_SCHEMA.md`
- `docs/REPO_FILE_GUIDE.md`


## Archived one-time scripts

The completed experiment phases generated many `freeze_c2_runXX` and
`test_connection_c2_finalize_runXX` scripts. They have been grouped under
[`archive/legacy_tools/`](archive/legacy_tools/README.md), alongside the
old Run-36 activation and Run-15 preparation scripts. Their historical
controller dependencies were **not** moved, because the active v1.4
controller imports that versioned chain.

The ~10-line `test_connection.py` is only the launcher; the gameplay and
memory code still exists in the imported modules.

Run-48+ C2 reflection records also append controller-verifier attribution
to new compact trajectories; see docs/RUN48_CONTROLLER_V16.md.
