# C2 v2: full available observation and independent action selection

## Motivation and experimental boundary

The previous continual controllers progressively introduced tactical logic to
repair model mistakes. This confounds human-guided continual learning with
controller improvement. V2 instead separates the environment interface from the
acting model. The new condition is **C2 v2 transferred memory**, beginning only
after Run 69 is genuinely completed and reflected, at fixed Ironclad A10.
It is not a retrospective change to the B2/C2 comparison or Runs 1–69.

The existing accumulated C2 playbook and raw memories are intentionally retained
for this transfer experiment. New decisions append to the existing research
ledger with `controller_variant=c2-v2.0-observation-decision-neutral+a10` and
`research_phase=c2-v2-transferred-memory`. Do not pool its scores with v1 runs
as if they shared a constant controller. A clean matched-seed comparison
(no memory, autonomous reflection, human-guided learning) would require
separate ledgers/memory and a new pre-registered protocol; it is not silently
started by this migration.

## Observation contract

For every command-ready in-game decision, the model receives a single JSON
representation of all available CommunicationMod state, including unknown
extension fields, plus the legal-action index/command mapping.

- Full card instances and all piles, player/monster states and powers, relics
  and counters, potion slots, deck, map topology, current screen and choices.
- Preserve unknown/missing data; do not fill in missing combat values as zero.
  The prompt includes an explicitly named wire-gap diagnostic. The exact raw
  state is preserved separately in an audit even if an upstream field is absent.
- Exclude known RNG/seed metadata from the model prompt. Treat draw-pile
  contents as unordered unless Frozen Eye reveals their order. Do not reveal
  internal pending move/damage fields for unknown enemy intents. This is an
  observation of the player-visible game, not a cheat-state interface.
- The existing key mirror is clearly marked an **estimate** when the mod does
  not supply key ownership. A failed/unchanged command does not demonstrate
  a key acquisition.

**Important limit:** the Python adapter cannot export fields absent from the
installed CommunicationMod Java mod. This is full available wire observation,
not a claim of perfect STS1 observation or verified AlphaDefect parity. In
particular, the wire may lack localized card/relic/potion effect descriptions,
dynamic card damage/Block/magic values, or key ownership. The audit makes
these gaps visible; an upstream mod extension is a separate task if needed.
No made-up game mechanics or fixed card-quality database is used.

## Decision contract

- The only output is a strict JSON object containing an integer
  `action_index` and a brief `reason`. The selected action is the exact
  command bound to that index in the current snapshot.
- Every gameplay choice goes to the LLM (even a one-option choice). Bad but
  legal decisions, including fatal End turn, are not changed.
- No tactical verifier, deterministic damage/Block projection, survival or
  End-turn override, fixed expert card priors, human-prohibition filters,
  sticky sequences, score argmax/tie-break policy, or forced rewards/chest/
  shop decisions. Memory is advisory/authoritative natural language in the
  LLM input, never an executable restriction on legal actions.
- Technical checks remain: command availability, playable cards and live
  target indices, actual potion slots, exact action-index validation, known
  stale reward bookkeeping, asynchronous Smoke Bomb wait, state readiness,
  API/schema retry, and failure logging. These do not rank legal moves.
  Invalid model output is regenerated up to three times; persistent failure
  pauses rather than substituting a move. Unknown or stuck protocol states
  must be inspected, not "fixed" by choosing a different move.
- Menu START (experiment-assigned seed/A10) and game-over Proceed remain
  lifecycle operations. A missing GAME_OVER never fabricates a loss.
- New observation after every action; no queued multi-action plan.

## Audit and reflection

`spirecomm/observations_c2_v2/<run_id>.jsonl` is append-only local evidence.
Each decision_id links:

1. exact raw wire state, model observation, legal command list, missing fields;
2. exact prompt and strict response schema for each response attempt;
3. raw model output and selected index;
4. issued command (the game outcome is observed in the next state).

The `ACTION` event retains its usual structure, plus decision_id, reason, and
an exact pre-action summary. The reflector prefers this summary over the old
timestamp-based matching when available. Raw audit evidence is more complete
than the compact generated trajectory. No previous logs or reflection files
are rewritten. Full observations increase disk usage and input tokens; review
these measurements during the pilot. Keep the audit local by default.

## Offline preflight and activation (Windows PowerShell)

From the repository root, with Slay the Spire and the external agent stopped:

1. Finalize Run 69 in the existing feedback UI if necessary, then run the
   existing no-game finalizer (do not rerun an already finalized lesson):

   ```powershell
   & .\spirecomm\venv\Scripts\python.exe .\spirecomm\finalize_pending_review.py --run 69
   ```

2. Verify test behavior and create a write-once local backup. Neither starts
   the game:

   ```powershell
   & .\spirecomm\venv\Scripts\python.exe .\spirecomm\test_c2_v2_preflight.py
   & .\spirecomm\venv\Scripts\python.exe .\spirecomm\test_connection.py --prepare
   ```

   The second command checks the matching finalized Run 69 review and
   RUN_END/reflection-complete entries, then writes and verifies
   `spirecomm/runs/_local_checkpoints/C2_through_run69_pre_v2.zip`. It will
   refuse to recreate the snapshot from later data, and will refuse a legacy
   Run 70 attempt. On restart a matching existing checkpoint is reused.
   The checkpoint is excluded from Git. No local Run 69 validation is
   implied by the synthetic tests.

3. Check `%LOCALAPPDATA%\ModTheSpire\CommunicationMod\config.properties`:
   the command should target `spirecomm\test_connection.py`, not the old
   `test_connection_v173_optin.py`. Keep the same Python venv. Start the
   feedback app as before, then launch the game from its main menu. The
   active launcher refuses to start without the run boundary and checkpoint.

4. **Pilot only:** check `agent_debug_c2.log` for `C2_V2_READY`, inspect the
   first observation audit and real command transitions, and verify that
   LLM_CALL/ ACTION indices and commands match. Pay attention to missing
   wire fields, potion/full-belt reward screens, grid selection, and unusual
   event transitions. A live game or API was not available for offline
   verification. Do not begin a long batch before the pilot is reviewed.

The historical v1.7.2 and v1.7.3 modules remain available for reproduction in
a separate preserved checkout/data folder; do not run them against the same
live ledger after the v2 boundary. Use the current feedback UI/finalizer for
normal C2 learning; the memory and seed scheduling implementation is unchanged.

## Future controlled experiment

To estimate the effect of human feedback without controller confounding,
run the control and treatment conditions with the same fixed v2 observation
and action interface, model, difficulty, seed sequence, and logging. Start
their memory independently, keep the interface fixed, and report the v2
transferred-memory experiment as an additional condition rather than as a
clean baseline. Gameplay performance is not an offline preflight criterion.
