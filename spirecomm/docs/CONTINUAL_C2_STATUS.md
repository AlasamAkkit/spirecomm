# Continual C2 Status

## Current operational state through Run 80

- **Gameplay** — [Run 80](../../trajectories/C2/run_80_trajectory_v2.txt) ended on Floor 16 against The Guardian, score 183. [All 80 reports](../../trajectories/C2/) are archived.
- **Controller** — [test_connection.py](../test_connection.py) runs decision-neutral v2 at fixed Ironclad A10. See the [operating guide](RUN70_DECISION_NEUTRAL_V2.md).
- **Learning state** — Run 80 retrieved a playbook updated through Run 79. Verify Run 80 finalization on the game machine before Run 81. No new local checkpoint is implied by this publication.
- **Evidence** — [Runs 70–80 evaluation](RUNS_70_80_A10_EVALUATION.md) covers observed outcomes, action matching and unresolved questions.

## Fixed matched B2/C2 study (unchanged)

15 matched seeds each, Ascension 0. B2 autonomous: mean floor 18.73, mean score 144.60, 0/15 wins. C2 human-taught: mean floor 27.33, mean score 251.47, 0/15 wins. C2 was higher on 11/15 seeds by floor. Later continual A10 runs are not part of this controlled comparison.

## Longitudinal controller boundaries

| Runs | Version | Evidence |
|---|---|---|
| 16–36 | v1.0–v1.3.1 | Exploratory controller/memory interventions |
| 37–38 | v1.4 | A0 win then A1 loss |
| 39–42 | v1.4 + A10 | Four A10 loss trajectories |
| 43–47 | v1.5 + A10 | Neow human supersession + conservative verifier; Run 45 reached Floor 37 |
| 48 | v1.6.0 + A10 | First live run; 12 false duplicate-card invalidations; zero-energy Whirlwind verifier error |
| 49–69 | Historical v1 series | See [controller history](CONTROLLER_HISTORY.md) for version changes and restarts. Run 69 used v1.7.3. |
| 70–80 | Decision-neutral v2 | Transferred memory at A10, 11 completed games |

## Historical Run-49 startup repair

The original Run-48 freezer script incorrectly expected playbook through Run 47 while requesting a Run-48 archive. A tested fix now requires Run 48. **If the agent refuses to start, run `python .\spirecomm\diagnose_run49_startup.py` after pulling master; do not cycle the game repeatedly.** The read-only script reveals missing checkpoints, unfinalized reviews and playbook/event gaps.

## Historical Run 49 cutover

Stop game/controller, preserve local changes and pull updated master only after protecting uncommitted work. Verify Run 48 FINALIZED, playbook updated_through_run >= 48 and POST_RUN_REFLECTION_COMPLETE. Run python .\spirecomm\freeze_c2_run48_checkpoint.py once, then stable/A10/Run43/Run48/Run49/reflection preflights. Start Run 49 and check RUN_START controller_variant, active_ascension: 10 and new RUN49 audit events.

Human review still controls authoritative teaching. Do not blame the acting agent for verifier replacements or target-match invalidation. Neither an offline test pass nor isolated seed-to-seed floor difference proves improved win rate.

See [Run-49 guide](RUN49_CONTROLLER_V161.md), [historical Run-48 guide](RUN48_CONTROLLER_V16.md), [A10 ledger](RUNS_39_48_A10_EVALUATION.md), [controller history](CONTROLLER_HISTORY.md), and [logging schema](LOGGING_SCHEMA.md).
