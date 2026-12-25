# Project Log

This log records the major research, architecture, and integrity milestones of the Slay the Spire LLM FYP. Fine-grained implementation changes are tracked in `CHANGELOG.md` and `CONTINUAL_CHANGELOG.md`; stable behavioral findings are tracked in `OBSERVATIONS.md` and `CONTINUAL_OBSERVATIONS.md`.

## 1. Research objective established

The project studies whether persistent cross-run learning can improve an LLM Slay the Spire agent, with a specific comparison between:

- autonomous self-reflection; and
- iterative human teaching.

Learning is implemented through external memory, not model-weight updates.

Core runtime architecture:

```text
Slay the Spire
 -> CommunicationMod
 -> Python controller
 -> constrained legal-action prompt
 -> GPT-5.6 Luna actor
 -> validated command
 -> game
```

## 2. Baseline controller and instrumentation

The controller was expanded beyond simple combat choices to support the major game surfaces required for full-run experiments:

- Neow;
- map decisions;
- events;
- combat cards and targets;
- potions;
- HAND_SELECT / GRID_SELECT;
- card and combat rewards;
- shops and removal;
- campfires;
- boss relics;
- treasure and keys;
- terminal run states.

Structured runtime logging became the machine-readable source of truth for experiments.

## 3. Condition A — 30-run baseline

A 30-run no-memory Ironclad Ascension-0 baseline established starting capability.

Results:

- wins: 0/30;
- mean floor: 23.37;
- median floor: 24;
- best floor: 50;
- mean score: 200.43;
- Act 2: 20/30;
- Act 3: 1/30.

The main recurring problems were mid-Act-2 attrition, permissive deck growth, and imperfect resource/risk management.

## 4. Reflection-v0.2 and Condition B

A post-run reflection pipeline was validated on completed trajectories and then used online in Condition B.

Condition B:

- 30 valid runs;
- autonomous reflection after each run;
- exact-category newest-first retrieval capped at three lessons;
- 85 stored lessons;
- zero detected future-memory leakage.

Results:

- mean floor: 27.23;
- median floor: 28;
- mean score: 236.63;
- Act 2: 22/30;
- Act 3: 3/30;
- wins: 0.

Behavior became more selective: permanent card Skip increased from 2.8% in A to 14.1% in B.

The phase exposed two structural memory limits:

1. older useful rules can age out of the top-3 window;
2. one primary category can hide advice relevant to another decision type.

## 5. Condition C1 — human-curated reflection

C1 inserted human review before lesson storage while preserving B's retrieval mechanism.

Final retained memory:

- 73 lessons;
- 61 accepted;
- 11 corrected;
- 1 human-added.

Human review corrected wrong-cause attribution, missing context, vague or false strategic conclusions, and long-horizon omissions.

This established that lesson quality can improve through human semantic review, while also showing that a better lesson still cannot help if retrieval does not surface it.

## 6. B2/C2 cumulative-memory redesign

To address B/C1 retrieval limitations, both follow-up conditions adopted `cumulative-playbook-v2`:

- permanent raw memory;
- playbook rules with `source_memory_ids`;
- cross-category `applies_to` scopes;
- complete raw-memory source-coverage validation;
- all applicable rules supplied to the actor during the controlled follow-up.

B2 remained autonomous. C2 added human teaching.

## 7. B2 v1.1.0 invalidated; v1.1.1 finalized

The first B2 official batch was invalidated because skipped permanent card rewards could reopen from the parent reward screen.

Measured impact:

- 92 skip decisions;
- 19 reward instances;
- 9 affected runs;
- worst instance: 29 repeated skips.

A deterministic card-reward skip guard fixed the issue and B2 restarted from empty memory.

Final B2 v1.1.1, 15 matched runs:

- wins: 0;
- mean floor: 18.73;
- median floor: 16;
- best floor: 29;
- mean score: 144.60;
- Act 2+: 6/15;
- Act 3: 0/15;
- raw lessons: 38;
- playbook rules: 14;
- 2,924 retrievals;
- zero detected current/future leakage.

## 8. C2 teaching policy redesigned to preserve human strategy verbatim

An early C2 prototype allowed a second LLM to rewrite human feedback. This was removed because it weakened treatment attribution.

Final policy:

```text
authoritative-human-teaching-v1
```

Two outcomes:

- `APPROVE_INITIAL` — store initial lessons unchanged;
- `HUMAN_TEACHING` — store human strategy verbatim; allow metadata-only indexing.

The strategic human text is not paraphrased or consolidated by an LLM.

## 9. C2 v1.2.0 invalidated; v1.2.1 finalized

The first authoritative-teaching attempt was invalidated after Run-1 Neow teaching was stored correctly but its retrieval metadata omitted `GENERAL`, so Run 2 could not retrieve it at Neow.

v1.2.1 added explicit category mappings and a deterministic Neow/start-relic scope safeguard. A dedicated scope smoke passed.

Final C2 v1.2.1, 15 matched runs:

- wins: 0;
- mean floor: 27.33;
- median floor: 23;
- best floor: 50;
- mean score: 251.47;
- Act 2+: 13/15;
- Act 3: 2/15;
- raw lessons: 25;
- playbook rules: 17;
- `HUMAN_TEACHING`: 10;
- `APPROVE_INITIAL`: 5;
- 3,705 retrievals;
- zero detected current/future leakage.

## 10. Controlled B2/C2 result

Matched comparison:

- C2 higher floor on 11/15 seeds;
- mean paired floor gain: +8.60;
- C2 higher score on 10/15 seeds;
- mean paired score gain: +106.87.

Conclusion:

> Authoritative human teaching substantially improved survival and long-horizon progression relative to autonomous self-reflection under the same cumulative-memory design, although neither condition achieved a win.

The controlled analysis is frozen at this point.

## 11. Research direction changed from fixed held-out Phase III to open-ended continual teaching

The first post-B2/C2 plan proposed a fixed extra C2 training block followed by frozen held-out evaluation.

This was superseded by an open-ended longitudinal design:

- continue one C2 agent indefinitely on fresh random seeds;
- preserve the same human-taught memory across runs;
- remain at Ascension 0 until first win, then increase Ascension;
- treat first clear at each Ascension as a milestone;
- allow explicit architecture interventions when accumulated evidence exposes an execution bottleneck;
- document every intervention boundary.

This separates the project into:

1. a completed matched causal comparison; and
2. an exploratory continual-teaching study.

## 12. Continual Runs 16–28 — original architecture

`test_connection_c2_continual_v1.py` wrapped the frozen final C2 controller and added:

- persistent fresh random seed schedule;
- restart-safe seed reuse;
- Ascension progress state;
- same cross-run C2 memory across future Ascensions.

Checkpoint:

```text
spirecomm/runs/C2_continual_v1_0_through_run28/
```

By Run 28, human teaching repeatedly identified poor card selection, weak deck coherence, and bad combat ordering. The fact that these failures persisted despite increasingly explicit teaching suggested the bottleneck had shifted from missing advice to execution architecture.

## 13. Runs 29–32 — expert card prior + first turn planner

The first intervention added:

- fixed expert Ironclad card priors;
- explicit permanent reward scoring including Skip;
- whole-turn combat reasoning.

A v1.1 activation bug was discovered: the inherited main loop could still instantiate the old class. `test_connection_c2_continual_v1_1_1.py` fixed the construction path.

Runs 29–32 therefore use:

```text
c2-continual-teaching-v1.1.1-card-prior-turn-planner
```

Run 29 verified the architecture was genuinely active.

Run 32 exposed the main weakness: the model could plan a setup→defense sequence, execute the first action, then fresh replanning could abandon the planned defense and take avoidable damage.

Run-32 checkpoint:

```text
spirecomm/runs/C2_continual_through_run32_pre_v1_2/
```

Validated values:

- completed/reflected: 32;
- raw lessons: 46;
- playbook rules: 32;
- feedback rows: 32.

## 14. Run 33 — persistent planning intervention

Run 33 begins:

```text
c2-continual-teaching-v1.2.0-persistent-planning
persistent-deck-plan+sticky-turn-plan+focused-memory-v1
```

Changes:

- persistent deck plan across permanent rewards;
- explicit deck weaknesses/priorities/avoid-list;
- deterministic argmax card selection, Skip wins ties;
- sticky within-turn action sequences;
- focused tactical memory: combat 8 rules, card rewards 10.

Run 33 result:

- LOSS;
- Act 2 Floor 33;
- score 292;
- Collector.

Observed improvements:

- planned action ordering was actually followed;
- draw effects triggered deliberate replanning rather than stale execution;
- card skipping became more selective later in the run;
- tactical prompts became smaller.

Remaining strategic issue:

- the deck plan identified long-term scaling as a dominant weakness but still chose Sword Boomerang over Spot Weakness, showing that representing a plan does not guarantee that the evaluator obeys its own bottleneck.

## 15. Run-33 focused-memory audit and Run-34 hotfix

Run-32 authoritative teaching was correctly stored as:

```text
category = CARD_REWARD
applies_to = [CARD_REWARD, COMBAT]
```

v1.2.0 still omitted it from combat's top-8 focused window because primary-category match ranked ahead of recency.

Prepared for Run 34 onward:

```text
c2-continual-teaching-v1.2.1-applicability-recency-hotfix
```

New focused-memory ordering:

```text
applicability filter
 -> authoritative status
 -> source-run recency
 -> primary-category tie-break
 -> GENERAL tie-break
```

Run 33 was finalized with a capped finalize-only wrapper so Run 34 could not start under the old v1.2.0 controller.

## 16. Run 34 — ranking hotfix proved insufficient

- Actual controller: `c2-continual-teaching-v1.2.1-applicability-recency-hotfix`.
- Result: LOSS, Act 2 Floor 22, score 194.
- Checkpoint: **48 raw lessons / 34 playbook rules** after final feedback.
- The rank-ordering bug was fixed, but the top-k window still excluded old authoritative encounter teaching, including Run-13 Centurion/Mystic targeting. This changed the diagnosis from a sort bug to a retrieval architecture limitation.

## 17. Run 35 — cumulative memory and independent verification

- v1.3.0 restored all-applicable policy with contextual human-rule pinning and a second-pass combat verifier.
- 146 verifications and 55 initial-plan replacements were observed; old target-specific teaching was included and successfully applied in a relevant fight.
- Result: LOSS, Act 2 Floor 33, score 273.
- The Collector fight demonstrated a Block arithmetic failure: 49 *printed* Block was not 49 *effective* Block under Frail; the modeled cards provided 36. The initial reflection's suggestion to play Impervious earlier did not address that root cause.
- After human review: **49 raw lessons / 35 rules**.

## 18. Run 36 — power-aware arithmetic plus sticky-plan leak

- v1.3.1 added deterministic known-Block projections for Frail/Dexterity, with explicit limitations and `BLOCK_PROJECTION_V131` events; 108 such events were recorded.
- Result: LOSS, Act 2 Floor 23, score 193, Gremlin Leader.
- Strategic weaknesses persisted in prolonged combat and spending at low HP; the agent lost substantial HP to Spheric Guardian.
- New *controller defect*: queued End-turn remained from a previous combat and could be executed when a new encounter happened to have the same run/turn identifiers. This is not something a human teaching rule should be expected to repair.
- Finalized baseline after feedback: **36 completed/reflected runs, 50 raw lessons, 36 playbook rules, 36 feedback records**.

## 19. Stable v1.4.0 intervention and fixed-controller learning phase

- `test_connection_c2_stable.py` invalidates sticky plans across room/encounter transitions, rechecks queued End-turn against current state and guards some known avoidable incoming damage. The bounded guard considers Orichalcum.
- `test_c2_stable_preflight.py` includes 10 deterministic regression tests covering the identified execution defects and cumulative memory coverage.
- The local `activate_c2_stable.py` run reported **10/10 tests passed**, verified Run 36 finalization, generated a compressed local Run-36 checkpoint and installed `test_connection.py` as the stable controller.
- **Run 37 was reported running**; its outcome is not yet verified and must not appear as a completed datapoint.
- Research boundary: code-changing exploratory runs **16–36** versus implementation-frozen feedback evaluation **37+**. Feedback is now the intended learning intervention rather than another code version every run.

## 20. Current state — updated 2026-11-02

Run 37 achieved the first A0 win (Floor 51), and Run 38 was an A1 loss. Runs 39–42 used fixed v1.4 gameplay at Ascension 10; Runs 43–47 used v1.5 with Neow human-teaching supersession. Run-47 feedback is user-reported finalized; authoritative finalization data is on the local game machine.

v1.6 source and offline regression checks were committed for Run 48. It binds original enemy targets, detects some impossible card/energy sequences, narrows unknown-intent verifier rejection and adds bounded controller/verifier attribution to new C2 post-run trajectories. **No live Run-48 outcome has been verified.** Earlier controller files and historical events are preserved.

The proposed fixed v1.4-through-Run-50 window was shortened because verified software issues required new versioned interventions. Compare v1.4 (37–42), v1.5 (43–47) and v1.6 (48+) as separate descriptive subphases, not causal effects of teaching alone.

See [current status](CONTINUAL_C2_STATUS.md), [A10 run ledger](RUNS_39_48_A10_EVALUATION.md), [controller history](CONTROLLER_HISTORY.md), and [Run-48 procedure](RUN48_CONTROLLER_V16.md).

## 21. Run-55 v1.7.0 live evaluation — 2026-11-23

- A10 Ironclad; Act 1 Floor 7 loss to Lagavulin, score 62. Evidence came from
  the user's uploaded Run-55 event/state/trajectory/reflection artifacts.
- Context-selected cumulative rules were used, preserving human-authoritative
  pins and reducing non-pinned prompt memory, though card-reward retrieval
  still occasionally underrepresented same-category teaching.
- The verifier incorrectly certified Bash+ then Strike as lethal at 10 HP
  despite damage-reducing Lagavulin debuffs. Later state observations showed
  the enemy survived at 9 HP. This requires damage-aware verification rather
  than an unconditional extra-Defend human preference.
- The initial reflector's advice to use Defend on a turn with STRONG_DEBUFF
  intent was not supported: ordinary Block expires before the next turn.
- The user finalized HUMAN_TEACHING and independently executed a read-only
  write-once snapshot script, reporting RUN55_CHECKPOINT_OK, 30 preserved
  files and a SHA-256 manifest in a local-only ZIP. That archive is not
  included in GitHub.

## 22. Run-56 v1.7.1 correction candidate — 2026-11-23

- Preserved all v1.7.0 and earlier controller source, logs and history.
- Added a conservative, auditable lower-claim / optimistic-upper-damage
  check for simple attacks under negative Strength and verifier hints about
  Strength, Vulnerable and non-attacking intents.
- Preserved authoritative memory pins but ensured primary-decision-category
  lessons can be included in retrieved context.
- Added a Run-55 frozen/finalized cutover and isolated regression tests;
  updated CommunicationMod's unchanged launcher path to import Run 56 code.
- Live Run 56 has **not** yet occurred. Treat this as a separate versioned
  intervention, not demonstrated gameplay improvement.

## 23. Run 56 live evaluation — 2026-11-23

- Version v1.7.1 achieved A10 Act 2 Floor 33, score 422, with all three
  keys and 80/80 HP entering the Collector boss. It lost to the Collector.
- The inherited verifier and retrieval mechanisms operated and recorded
  auditable interventions; remaining weaknesses included poor relic/deck
  compatibility and some unsupported multi-enemy lethal estimates.
- The user's Run-57 ledger confirms that the v1.7.1 playbook was updated
  through Run 56 before the next attempt.
- This is not a matched-seed causal test of v1.7.1 effectiveness.

## 24. First Run 57 interrupted on model output — 2026-11-23

- At Act 2 Floor 21, permanent-card scores had malformed JSON containing
  bare word "fifty" instead of 50.
- Historical v1.7.1 guard logged RUN55_CARD_REWARD_PARSE_PAUSED and
  deliberately exited before issuing a choice. A logged fallback-to-Skip
  was NOT actually executed.
- Local evidence was backed up and the game closed. The interrupted
  attempt lacks RUN_END and is not counted toward the completed-run total.
- The new versioned v1.7.2 controller validates the response before any
  irreversible evaluator side effect, repairs unambiguous numeric words,
  retries invalid responses with full audit and preserves safe pauses.
- Starting from the menu with an incomplete prior attempt creates a
  separately annotated new attempt in the still-uncompleted Run 57 slot.
  Run identity is never silently transferred to an already-running game.
- See RUN57_INTERRUPTED_V172.md. Keep local checkpoints/logs out of Git.

## 2026-12-25 — C2 decision-neutral series through Run 80

Run 69 closed the historical v1 series. Runs 70–80 used transferred C2 memory at A10 with decision-neutral v2, merged into `master` in [PR #10](https://github.com/AlasamAkkit/spirecomm/pull/10). The [evaluation](RUNS_70_80_A10_EVALUATION.md) records outcomes and action checks. The [trajectory archive](../../trajectories/C2/) now includes Runs 64–80. No frozen dataset or live learning state changed in this publication.
