# Slay the Spire LLM Human-Teaching FYP

This repository contains a Final Year Project studying whether an LLM agent can improve at **Slay the Spire** through persistent cross-run memory, autonomous self-reflection, and iterative authoritative human teaching.

The project builds on `spirecomm` and ForgottenArbiter's CommunicationMod. A Python controller converts game state into constrained legal actions, sends the relevant state/memory to the LLM, validates the response, and issues the resulting command back to the game.

## Research question

> To what extent can iterative human feedback improve the long-horizon decision-making of an LLM Slay the Spire agent compared with autonomous self-reflection under the same external-memory system?

## Current status

Two research stages are now separated explicitly.

### 1. Controlled B2 vs C2 experiment — complete

The final matched-seed experiment compared:

- **B2 v1.1.1:** autonomous self-reflection control;
- **C2 v1.2.1:** authoritative human-teaching treatment.

Both used the same 15 seeds in the same order, GPT-5.6 Luna, Ironclad at Ascension 0, the same legal-action interface, and the same cumulative-playbook-v2 memory architecture.

| Metric | B2 v1.1.1 | C2 v1.2.1 |
|---|---:|---:|
| Runs | 15 | 15 |
| Wins | 0 | 0 |
| Mean floor | 18.73 | **27.33** |
| Median floor | 16 | **23** |
| Best floor | 29 | **50** |
| Mean score | 144.60 | **251.47** |
| Median score | 112 | **197** |
| Best score | 251 | **629** |
| Act 2+ | 6/15 | **13/15** |
| Act 3 | 0/15 | **2/15** |

Paired across identical seeds:

- C2 reached a higher floor on **11/15** seeds;
- mean paired floor gain: **+8.60**;
- C2 achieved a higher score on **10/15** seeds;
- mean paired score gain: **+106.87**.

Supported conclusion:

> Authoritative human teaching materially improved survival depth and long-horizon progression relative to autonomous self-reflection under the matched cumulative-memory design, although neither condition solved the game.

Canonical controlled-phase documents:

- [`spirecomm/docs/protocols/B2_C2_FINAL_PROTOCOL.md`](spirecomm/docs/protocols/B2_C2_FINAL_PROTOCOL.md)
- [`spirecomm/docs/FINAL_B2_C2_ANALYSIS.md`](spirecomm/docs/FINAL_B2_C2_ANALYSIS.md)

### 2. Historical continual C2 teaching — published through Run 63

- Run 37 achieved the first A0 victory; Run 38 was at A1.
- Fixed Ascension 10 stress testing began at Run 39.
- Runs 58–63 used the optional v1.7.3 structured-card-reward controller. The v1.7.2 and v1.7.3 launchers remain available for historical reproduction.
- All 63 generated reports are available in [trajectories/C2](trajectories/C2/). Run 63 ended at Act 2 Floor 33, score 464, against The Champ.
- Local review and playbook finalization must be verified on the game machine; a trajectory is not proof that the corresponding feedback has been ingested.

The continual phase is exploratory and is separate from the frozen matched-seed comparison.

### 3. C2 v2 — proposed Run 70+ transfer phase

After the local Run 69 review is finalized, the new decision-neutral controller can be activated using the verified local cutover procedure. V2 passes the complete available player-observable CommunicationMod snapshot to the model, supplies all currently executable choices, and executes the LLM's selected legal action unchanged. It retains the accumulated C2 memory as **transferred knowledge** and starts a separately labeled research phase at fixed A10.

The repository does not contain a live Run 69 ledger or a Java CommunicationMod modification; local cutover and live observation completeness must be verified on the game machine. See [the v2 migration and limitations guide](spirecomm/docs/RUN70_DECISION_NEUTRAL_V2.md). Do not pool v2 performance with the v1 controller series as though the controller were constant.

## Architecture

```text
Slay the Spire
      |
      v
CommunicationMod JSON
      |
      v
Python controller
  - complete available observable state
  - legal-command enumeration
  - protocol and schema validation only
  - exact observation / action logging
      |
      v
LLM actor + retrieved C2 memory
      |
      v
validated legal action
      |
      v
CommunicationMod command
      |
      v
Slay the Spire
```

Learning occurs through **external memory**, not model-weight updates.

```text
completed run
 -> trajectory
 -> initial reflection
 -> human review / autonomous finalization
 -> permanent raw memory
 -> indexed playbook
 -> later decision prompts
```

The historical continual v1 architecture included a persistent deck plan, sticky combat plans, expert priors, and tactical verification. V2 deliberately removes those mechanisms from action execution; the model makes a new decision after each command resolves.

## Authoritative human teaching

C2 uses `authoritative-human-teaching-v1`.

A review ends as either:

- `APPROVE_INITIAL` — store the initial reflection lessons unchanged; or
- `HUMAN_TEACHING` — store the human's natural-language strategy verbatim.

For human teaching, an LLM may infer retrieval metadata such as title, primary category, and `applies_to`, but may not rewrite the strategic content.

In the deployed feedback extension, an optional post-run question reviewer suggests up to three trace-linked, **unverified** decisions for human inspection. A human can confirm, dismiss, or supply an exact correction. Only human-confirmed corrections are appended as separate authoritative memories; the run-level feedback above remains available unchanged. The question reviewer is not a real-time uncertainty signal from the acting agent.

## Repository map

- [trajectories/C2/](trajectories/C2/) — all 63 completed C2 trajectory reports.
- [spirecomm/docs/](spirecomm/docs/README.md) — research documentation, protocols and version history.
- [spirecomm/runs/](spirecomm/runs/README.md) — canonical frozen controlled datasets and checkpoint index.
- [reflection/](reflection/README.md) — external-memory and feedback implementation.
- [spirecomm/](spirecomm/README.md) — game bridge, versioned controllers, and offline regression tests.
- [Historical archive](https://github.com/AlasamAkkit/spirecomm/tree/986aba59d500cb18a8908408a2ac2ba42afdab77/spirecomm/runs) — preserved pre-cleanup research tree.

### Day-to-day operation

- Historical v1.7.3 opt-in launcher: `spirecomm/test_connection_v173_optin.py`. See the [guide](spirecomm/docs/OPTIONAL_STRUCTURED_OUTPUT_V173.md).
- Default v2 launcher: `spirecomm/test_connection.py` (requires verified Run 69 cutover; run with `--prepare` offline first).
- Feedback UI: `reflection/feedback_app.py`.
- Offline recovery: `spirecomm/finalize_pending_review.py`.
- Publication: copy completed reports into `trajectories/C2/`; keep live logs, memory, feedback and checkpoints local.

Older controllers remain at their original paths because later controllers import them. Older cumulative checkpoints through Runs 28, 32, 33 and 34 are indexed on the active branch and fully preserved at the archive commit and branch. Controlled datasets and later checkpoints are unchanged.

## Requirements

- Slay the Spire
- ModTheSpire
- BaseMod
- CommunicationMod
- Python with the local `spirecomm` package
- OpenAI Python SDK
- `OPENAI_API_KEY`

## Acknowledgement

The communication layer is based on the open-source `spirecomm` project and ForgottenArbiter's CommunicationMod. This FYP extends that base with an LLM controller, structured experimental logging, post-run reflection, persistent memory, human-teaching workflows, correctness guards, controller-version provenance, and comparative/longitudinal study design.
