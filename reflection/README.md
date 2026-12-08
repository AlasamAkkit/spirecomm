# Reflection and Memory Artifacts

This directory contains the external-memory and reflection artifacts used by the Slay the Spire experiments. These files are part of the research state, not model-weight training.

## Current publication and working state

All 63 C2 reports are in [the central trajectory archive](../trajectories/C2/). Keep original working outputs, raw memory, playbook and feedback local and ignored. Recent runs used the [v1.7.3 opt-in controller](../spirecomm/docs/OPTIONAL_STRUCTURED_OUTPUT_V173.md). Historical retrieval and workflow descriptions below are version-specific; review completion must be verified locally.

## Active continual-C2 state

The live continual human-teaching phase uses condition-specific files such as:

```text
condition_c2_raw_memory.jsonl
condition_c2_playbook.json
condition_c2_feedback.jsonl
condition_c2_outputs/
```

Their roles are:

- **raw memory** — permanent source lessons with provenance;
- **playbook** — actor-facing indexed rules derived from raw memory;
- **feedback bank** — one human-review record per completed C2 run;
- **condition outputs** — trajectory, initial reflection, review, and final-reflection artifacts for individual runs.

At version boundaries, verify that `playbook.updated_through_run` equals the latest completed/reflected run before starting the next controller.

## Authoritative human teaching

C2 uses `authoritative-human-teaching-v1`.

For `HUMAN_TEACHING`:

- the human strategic text is stored verbatim;
- metadata may identify title, primary category, and `applies_to`;
- the strategic content must not be paraphrased or rewritten;
- actor-facing authoritative guidance must remain textually identical to the stored teaching.

## Expert Ironclad card priors

```text
ironclad_card_priors.json
```

This is a fixed expert-quality prior used by the continual card-reward evaluator beginning with the Run-29 architecture intervention.

It is **advisory**, not an absolute card-pick table. Current deck structure, human teaching, current Act/boss, duplicates, synergy, energy, draw, defense, scaling, and Skip can override the prior.

## Historical / development artifacts

The repository intentionally retains older reflection code and smoke/development outputs because they document the evolution of the experiment.

Do not combine smoke or invalidated memory artifacts with final controlled datasets.

For final matched B2/C2 analysis, use only the frozen run archives identified in:

```text
spirecomm/docs/protocols/B2_C2_FINAL_PROTOCOL.md
```

For the active continual phase, use:

```text
spirecomm/docs/protocols/C2_CONTINUAL_TEACHING_PROTOCOL.md
spirecomm/docs/CONTINUAL_C2_STATUS.md
```

## Source-of-truth principle

A lesson's raw-memory record is the authoritative provenance record. The playbook is a retrieval/indexing representation and must preserve source coverage.

Runtime decisions and memory-retrieval evidence are recorded in the structured event log under `spirecomm/`.

## Historical Run-36 baseline (snapshot, not current)

> Figures below were captured at the Run-36 boundary. They are **not** current memory counts. The user reports Run 47 finalized; local event/playbook verification is required before Run 48. The current controller source is v1.6 (live Run 48 unverified). See [current status](../spirecomm/docs/CONTINUAL_C2_STATUS.md) and [Run-48 guide](../spirecomm/docs/RUN48_CONTROLLER_V16.md).


The local stable activation reported:

```text
Completed and reflected C2 runs: 36
Raw lessons in condition_c2_raw_memory.jsonl: 50
Rules in condition_c2_playbook.json: 36
Feedback records: 36
Playbook updated through: 36
```

At the historical Run-36 boundary, Run 37 was expected to start under `c2-continual-teaching-v1.4.0-stable-feedback-loop` when this documentation was updated. Run 37 later won; see the current status and A10 ledger. Do not retroactively edit the historical Run-36 snapshot.

### Normal repeatable workflow

1. Allow one run to finish and produce `run_XX_trajectory_v2.txt` and `run_XX_initial_reflection.json`.
2. Review in the feedback app: `python reflection/feedback_app.py --output-dir reflection/condition_c2_outputs`.
3. Choose `APPROVE_INITIAL` or `HUMAN_TEACHING`; authoritative human wording remains verbatim.
4. Finalize and confirm `POST_RUN_REFLECTION_COMPLETE` and `condition_c2_playbook.json.updated_through_run == XX`.
5. Continue the **same** controller for the next run; no copying/changing Python controllers between ordinary feedback rounds.

**Do not manually append memories or rewrite feedback JSONL** to make counts match. If a review or memory update fails, recover it through the controller/feedback process. Preserve original run artifacts and controller-version provenance.

### Cumulative rule availability

For all-combat/permanent-card-reward prompts after Run 34, v1.3+ retrieves **all applicable** rules with `memory_top_k=null` and `omitted_memory_count=0`, while the playbook preserves raw memory source coverage. State-matched human rules may be additionally pinned. This proves exposure to past teaching; whether the chosen action followed that teaching must be tested separately in `spirecomm/run_events_c2.jsonl`.

See [stable workflow](../spirecomm/docs/C2_STABLE_FEEDBACK_WORKFLOW.md), [learning pipeline](../spirecomm/docs/LEARNING_PIPELINE.md), and [full retrospective](../spirecomm/docs/SYSTEM_ARCHITECTURE_AND_RETROSPECTIVE.md).

## Active v1.5/v1.6 memory and reflection provenance

- v1.5 Neow scope suppresses a superseded **active** Run-1 playbook rule when Run-23 correction applies; raw teaching and historical memory remain intact.
- v1.6 preserves this policy and appends a bounded verifier/controller-attribution audit to **new v1.6 C2 compact trajectories only**. The shared reflection-v0.2 prompt stays unchanged.
- A verifier intervention does not prove that the original actor was wrong. Compare issued `ACTION` and subsequent states before approving authoritative feedback.
- Run-47 finalization was reported by the human, but the local archive still requires verification/creation on the playing machine before Run 48.

See [Run 48 guide](../spirecomm/docs/RUN48_CONTROLLER_V16.md) and [logging schema](../spirecomm/docs/LOGGING_SCHEMA.md).

## Offline learning audit (v1.6.1 frozen)

For a read-only analysis of real local playbook scopes, repetition candidates, source
coverage, and shadow-only state-matched attention, use
`python reflection/offline_learning_audit.py --first-run 48 --last-run 53 --preview-run 53 --preview-floor 7 --output reflection/learning_audits/run53_audit.json`.
This does not alter gameplay, retrieval, official reviews, or stored memory.
See [offline learning audit](../spirecomm/docs/CONTINUAL_LEARNING_AUDIT.md).
