"""C2 v2: observable-state adapter + LLM-owned decisions.

This is an explicitly versioned transfer phase starting after finalized Run 69.
The frozen C2 lifecycle, seeds, score, feedback and memory pipeline are reused
directly, NOT via any of the v1.1–v1.7 tactical subclasses.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import uuid
import zipfile
from pathlib import Path

import test_connection_c2_continual_v1 as lifecycle
from decision_neutral_policy import (
    RewardTracker, action_text_format, canonical_json, decision_label,
    legal_actions, missing_wire_fields, observation, parse_action,
)
from run58_structured_output_policy import validate_response_envelope
from run57_reliability_policy import unfinished_attempt

base = lifecycle.base
VARIANT = "c2-v2.0-observation-decision-neutral+a10"
PHASE = "c2-v2-transferred-memory"
BOUNDARY = 69
ASCENSION = 10
RESPONSE_ATTEMPTS = 3
OBSERVATION_DIR = Path(__file__).resolve().parent / "observations_c2_v2"
CHECKPOINT = Path(__file__).resolve().parent / "runs" / "_local_checkpoints" / "C2_through_run69_pre_v2.zip"


def verify_cutover(events_file: Path, playbook_file: Path, review_file: Path) -> tuple[str, int]:
    """Validate the actual local research ledger; never manufacture Run 69."""
    review = json.loads(Path(review_file).read_text(encoding="utf-8"))
    if review.get("source_run") != BOUNDARY or review.get("status") != "FINALIZED":
        raise ValueError("Finalize Run 69 in the existing feedback UI first.")
    if review.get("review_decision") not in {"HUMAN_TEACHING", "APPROVE_INITIAL"}:
        raise ValueError("Run 69 review has no valid teaching decision.")
    if review.get("review_decision") == "HUMAN_TEACHING" and not str(review.get("human_feedback") or "").strip():
        raise ValueError("Run 69 human teaching is empty.")
    run_id = review.get("source_run_id")
    if not run_id:
        raise ValueError("Run 69 review is missing its run identity.")
    end, reflected, latest, boundary_seen = [], [], 0, False
    with Path(events_file).open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            event = json.loads(line)
            number = event.get("completed_run_number")
            if event.get("event_type") == "RUN_END" and type(number) is int:
                latest = max(latest, number)
                if number == BOUNDARY:
                    end.append(event)
                    boundary_seen = True
            if (event.get("event_type") == "POST_RUN_REFLECTION_COMPLETE"
                    and number == BOUNDARY and event.get("reflected_run_id") == run_id):
                reflected.append(event)
            if boundary_seen and event.get("event_type") == "RUN_START" and event.get("controller_variant") != VARIANT:
                raise ValueError("A non-v2 attempt already started after Run 69; establish a new audited boundary.")
    if len(end) != 1 or end[0].get("run_id") != run_id or len(reflected) != 1:
        raise ValueError("Run 69 needs a matching RUN_END and finalized reflection-complete event.")
    playbook = json.loads(Path(playbook_file).read_text(encoding="utf-8"))
    through = int(playbook.get("updated_through_run") or 0)
    if not BOUNDARY <= through <= latest:
        raise ValueError("The live playbook is not aligned with Run 69+.")
    return run_id, latest


def verify_checkpoint(path: Path, run_id: str) -> None:
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("boundary") != BOUNDARY or manifest.get("run_id") != run_id:
            raise ValueError("Checkpoint does not match the current Run 69 boundary.")
        if archive.testzip() is not None:
            raise ValueError("Checkpoint CRC verification failed.")
        for name in ("run_events_c2.jsonl", "condition_c2_raw_memory.jsonl",
                     "condition_c2_playbook.json", "run_69_feedback_review.json"):
            if not any(Path(entry).name == name for entry in archive.namelist()):
                raise ValueError(f"Checkpoint is missing {name}")


def prepare_checkpoint(path: Path = CHECKPOINT) -> Path:
    """Offline, write-once backup. Run only with the game/controller stopped."""
    review = Path(base.REFLECTION_OUTPUT_DIR) / "run_69_feedback_review.json"
    run_id, latest = verify_cutover(base.EVENTS_FILE, base.PLAYBOOK_FILE, review)
    if path.exists():
        verify_checkpoint(path, run_id)
        return path
    if latest != BOUNDARY:
        raise ValueError("Cannot create a historical Run 69 snapshot from later live data.")
    root = Path(base.PROJECT_DIR)
    required = [Path(base.EVENTS_FILE), Path(base.MEMORY_FILE), Path(base.PLAYBOOK_FILE), review]
    optional = [Path(base.LOG_FILE), Path(base.DEBUG_FILE), Path(base.STATE_DUMPS_FILE),
                Path(base.FEEDBACK_BANK_FILE), lifecycle.PROGRESS_FILE, lifecycle.SEED_STATE_FILE,
                root / "reflection" / "c2_active_deck_plan.json"]
    optional.extend(p for p in Path(base.REFLECTION_OUTPUT_DIR).rglob("*") if p.is_file())
    files = sorted(set(required + [p for p in optional if p.is_file()]))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    if tmp.exists():
        raise ValueError(f"Unfinished checkpoint exists: {tmp}. Inspect it before retrying.")
    try:
        with zipfile.ZipFile(tmp, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
            archive.writestr("manifest.json", json.dumps({"boundary": BOUNDARY, "run_id": run_id,
                               "next_controller": VARIANT, "files": [str(p.relative_to(root)) for p in files]}, indent=2))
            for p in files:
                archive.write(p, p.relative_to(root).as_posix())
        verify_checkpoint(tmp, run_id)
        if path.exists():
            raise ValueError("Checkpoint appeared during creation; not replacing it.")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return path


class _StructuredResponses:
    def __init__(self, original):
        self.original = original

    def create(self, **kwargs):
        return validate_response_envelope(self.original.create(
            **kwargs, text={"format": action_text_format()},
        ))


class DecisionNeutralC2Agent(lifecycle.ContinualC2Agent):
    """Only the frozen C2 lifecycle and learner are inherited.

    In-game routing is implemented here, never delegated to the old strategic
    screen router; the single LLM choice is sent unchanged.
    """

    def __init__(self, *args, **kwargs):
        self.reward_tracker = RewardTracker()
        self._audit_sequence = 0
        self._last_issued = None
        self._same_state_count = 0
        self._last_decision = None
        super().__init__(*args, **kwargs)
        self._unfinished_attempt = unfinished_attempt(base.EVENTS_FILE)
        self.log_debug(f"C2_V2_READY: next_run={self.completed_run_count+1}; "
                       "observation=wire-state; gameplay_policy=LLM-only; A10")

    def _rebuild_progress_from_events(self):
        progress = super()._rebuild_progress_from_events()
        progress["current_ascension"] = ASCENSION
        progress["difficulty_policy"] = "fixed-a10"
        return progress

    def log_run_event(self, event_type, game_state=None, **details):
        details.setdefault("controller_variant", VARIANT)
        details.setdefault("continual_controller_version", VARIANT)
        details.setdefault("research_phase", PHASE)
        details.setdefault("difficulty_policy", "fixed-a10")
        return super().log_run_event(event_type, game_state, **details)

    def reset_for_new_run(self):
        self.reward_tracker = RewardTracker()
        self._last_issued = None
        self._same_state_count = 0
        self._last_decision = None
        return super().reset_for_new_run()

    def cache_active_state(self, game_state):
        # If the old inferred-key command returned the unchanged state, it was
        # not demonstrated successful. Do not treat the estimate as acquisition.
        if self.pending_key_acquisition and game_state == self.last_game_state:
            self.pending_key_acquisition = None
        return super().cache_active_state(game_state)

    def _pause(self, reason: str, game_state: dict, detail: str) -> None:
        self.log_run_event("EXPERIMENT_PAUSED", game_state, reason=reason,
                           error_message=detail, no_gameplay_action_issued=True)
        try:
            Path(base.PAUSE_FILE).write_text(f"{VARIANT}\n{reason}\n{detail}\n", encoding="utf-8")
        except OSError:
            pass
        raise base.ExperimentPausedError(reason, error_type="V2ProtocolError", error_message=detail)

    def _audit(self, event: str, **fields) -> None:
        # The exact audit record is mandatory. If recording fails, do not issue
        # an untraceable gameplay action.
        if not self.enable_logging:
            return
        if not self.current_run_id:
            raise ValueError("Cannot record observation without run identity")
        OBSERVATION_DIR.mkdir(parents=True, exist_ok=True)
        path = OBSERVATION_DIR / f"{self.current_run_id}.jsonl"
        with path.open("a", encoding="utf-8") as stream:
            stream.write(canonical_json({"event_type": event, "timestamp": base.utc_now_iso(),
                                         "run_id": self.current_run_id, **fields}) + "\n")
            stream.flush()

    def _request_action(self, label, prompt, game_state):
        # Same bounded API retries, strict JSON format for ALL gameplay decisions.
        # No schema failure is allowed to become a strategic default.
        original = self.client
        if not self.use_llm or original is None:
            raise ValueError("Gameplay requires an LLM response; no controller test fallback")
        from types import SimpleNamespace
        self.client = SimpleNamespace(responses=_StructuredResponses(original.responses))
        try:
            return super().call_llm(label, prompt, game_state=game_state, effort="low")
        finally:
            self.client = original

    def _decision_category(self, label: str, game: dict) -> str:
        # Memory retrieval is part of C2, not the action-space interface.
        if label == "GRID_DECISION":
            return self.grid_memory_category()
        if game.get("screen_type") == "COMBAT_REWARD":
            return "POTION" if "potion" in [str(x).casefold() for x in game.get("choice_list", [])] else "GENERAL"
        if game.get("screen_type") == "CARD_REWARD" and game.get("room_phase") == "COMBAT" and self.reward_tracker.opened is None:
            return "COMBAT"
        return self.default_memory_category(label)

    def _choose(self, state: dict, game: dict, actions: list[dict], decision_id: str) -> tuple[int, str]:
        label = decision_label(game)
        view = observation(state, keys=self.get_effective_keys(game), context={
            "grid_context": self.pending_grid_context,
            "protocol_resolved_reward_ordinals": sorted(self.reward_tracker.resolved_ordinals),
            "opened_permanent_card_reward": self.reward_tracker.opened is not None,
            "previous_issued_action": self._last_decision,
        })
        prompt = (
            "You are playing Slay the Spire 1 as Ironclad. Your objective is to win the run. "
            "Make your own decision using the current observation and applicable learned memory. "
            "Select exactly one listed legal action by its action_index. The game will resolve it "
            "and you will receive a new state. Missing fields are unknown, not zero. "
            "Draw-pile order is not meaningful unless Frozen Eye reveals it. "
            "Return a JSON object with action_index (integer) and reason (brief explanation).\n\n"
            "OBSERVATION\n" + canonical_json(view) + "\n\nLEGAL ACTIONS\n" + canonical_json(actions)
        )
        prompt, category, memory_ids = self.add_memory_to_prompt(
            label, prompt, game_state=game, memory_category=self._decision_category(label, game),
            output_instruction="Return only the JSON object with action_index and reason.",
        )
        digest = hashlib.sha256(canonical_json(view).encode("utf-8")).hexdigest()
        self._audit("OBSERVATION", decision_id=decision_id, raw_wire_state=state,
                    model_observation=view, legal_actions=actions, observation_sha256=digest,
                    missing_wire_fields=missing_wire_fields(state), memory_ids=memory_ids)
        for attempt in range(1, RESPONSE_ATTEMPTS + 1):
            actual = prompt if attempt == 1 else (
                prompt + "\n\nThe previous output was not a valid action object. "
                "Regenerate the JSON using one of the listed action indices."
            )
            self._audit("LLM_REQUEST", decision_id=decision_id, attempt=attempt,
                        prompt=actual, response_format=action_text_format())
            response, latency = self._request_action(label, actual, game)
            answer = str(getattr(response, "output_text", "") or "")
            tokens_in, tokens_out = self.get_usage(response)
            try:
                index, reason = parse_action(answer, actions)
            except (ValueError, TypeError) as exc:
                self._audit("INVALID_RESPONSE", decision_id=decision_id, attempt=attempt,
                            raw_answer=answer, error=str(exc))
                self.log_run_event("V2_INVALID_MODEL_OUTPUT", game, decision_id=decision_id,
                                   decision_type=label, raw_answer=answer, attempt=attempt,
                                   no_gameplay_action_issued=True)
                continue
            self._audit("LLM_RESPONSE", decision_id=decision_id, attempt=attempt,
                        raw_answer=answer, selected_index=index, command=actions[index]["command"])
            self.log_run_event("LLM_CALL", game, decision_id=decision_id, decision_type=label,
                               legal_actions=[a["description"] for a in actions], legal_action_count=len(actions),
                               raw_answer=answer, selected_index=index, fallback_used=False,
                               reasoning_effort="low", input_tokens=tokens_in, output_tokens=tokens_out,
                               latency_ms=latency, memory_category=category, memory_ids=memory_ids,
                               observation_sha256=digest, prompt_characters=len(actual))
            return index, reason
        self._pause("v2_invalid_action_retries_exhausted", game, "No valid LLM action; no fallback executed.")

    def _exact_state_summary(self, state: dict) -> dict:
        # Same compact schema used by the existing reflector, but attached to
        # the precise ACTION, rather than guessed from rate-limited timestamps.
        summary = self.compact_state_summary(state)
        game = state["game_state"]
        combat = game.get("combat_state") or {}
        if summary.get("combat"):
            summary["combat"]["player_powers"] = (combat.get("player") or {}).get("powers")
            visible = [m for m in combat.get("monsters", []) if not m.get("is_gone")]
            for item, raw in zip(summary["combat"]["monsters"], visible):
                item.update({k: raw[k] for k in ("powers",) if k in raw})
                if str(raw.get("intent", "")).upper() not in {"UNKNOWN", "DEBUG", "NONE"}:
                    item.update({k: raw[k] for k in ("move_adjusted_damage", "move_hits") if k in raw})
        summary["deck"] = game.get("deck")
        summary["relics"] = game.get("relics")
        summary["potions"] = game.get("potions")
        if game.get("screen_type") == "MAP":
            summary["map"] = game.get("map")
            summary["map_screen"] = game.get("screen_state")
        return summary

    def handle_state(self, state):
        if not state.get("ready_for_command"):
            return None
        game = state.get("game_state") or {}
        if not state.get("in_game"):
            if self.was_in_game and not self.run_end_logged:
                self._pause("v2_missing_game_over", game, "Run returned to menu without GAME_OVER; do not fabricate a loss.")
            # Explicitly mark an interrupted attempt before starting a new one
            # at the same run slot. Never invent a RUN_END or reattach mid-run.
            if (self._unfinished_attempt and self.current_run_id is None
                    and "start" in (state.get("available_commands") or [])
                    and not self.session_complete and not self.experiment_complete):
                old = self._unfinished_attempt
                self.log_run_event("RUN57_PREVIOUS_ATTEMPT_INTERRUPTED", {},
                                   previous_run_id=old["run_id"],
                                   previous_requested_seed=old.get("requested_seed"),
                                   previous_pause_reason=old.get("reason"),
                                   counts_as_completed_run=False,
                                   next_run_number=self.completed_run_count + 1)
                self._unfinished_attempt = None
            # Legacy lifecycle only: seed allocation, START, reset at menu.
            return super().handle_state(state)
        if self.current_run_id is None:
            self._pause("v2_unattached_live_game", game, "Restart from the main menu; no recoverable run ID.")
        if game.get("screen_type") == "GAME_OVER":
            # Genuine observed result and mandatory post-run human review.
            return super().handle_state(state)
        if not game:
            self._pause("v2_missing_game_state", game, "Ready in-game state is missing game_state.")

        self.was_in_game = True
        self.start_command_sent = False
        self.cache_active_state(game)
        if self.last_screen_type == "GRID" and game.get("screen_type") != "GRID":
            self.pending_grid_context = None
        self.last_screen_type = game.get("screen_type")
        # Smoke Bomb can leave a stale combat snapshot while its asynchronous
        # transition resolves. Wait for the protocol, without choosing a card.
        if self.pending_smoke_bomb_escape:
            if game.get("screen_type") == "NONE" and game.get("room_phase") == "COMBAT":
                self.pending_smoke_bomb_waits += 1
                if self.pending_smoke_bomb_waits > 5:
                    self._pause("v2_smoke_bomb_transition_timeout", game, "Smoke Bomb did not leave combat.")
                command = "WAIT 30" if "wait" in (state.get("available_commands") or []) else "STATE"
                self.log_run_event("V2_PROTOCOL_WAIT", game, reason="smoke_bomb_transition", command=command)
                return command
            self.pending_smoke_bomb_escape = False
            self.pending_smoke_bomb_waits = 0
        try:
            self.reward_tracker.observe(game)
            # Identical ready snapshots may indicate a rejected command or a
            # stale UI. Pause instead of inventing another action after repetition.
            fingerprint = canonical_json({"game_state": game, "available_commands": state.get("available_commands")})
            if self._last_issued == fingerprint:
                self._same_state_count += 1
            else:
                self._same_state_count = 0
            if self._same_state_count >= 3:
                self._pause("v2_no_state_progress", game, "Three unchanged ready snapshots after commands.")
            actions = legal_actions(state, self.reward_tracker.resolved_ordinals)
            if not actions:
                # WAIT/STATE are transport operations, never policy decisions.
                if game.get("screen_type") == "NONE" and not (set(state.get("available_commands") or []) & {"play", "end", "choose", "potion"}):
                    return None
                self._pause("v2_no_legal_actions", game, "Ready decision screen yielded no supported legal command.")
            self._audit_sequence += 1
            decision_id = f"{self.current_run_id}:{self._audit_sequence}:{uuid.uuid4().hex[:8]}"
            index, reason = self._choose(state, game, actions, decision_id)
            if type(index) is not int or not 0 <= index < len(actions):
                raise ValueError("Decision index is not a legal option")
            selected = actions[index]
            # All downstream use the same selected object. No tactical overrides,
            # action-order queues, argmax/tie-breaking, or decision-time filters.
            command = selected["command"]
            self.reward_tracker.selected(game, selected)
            label = decision_label(game, selected)
            if game.get("screen_type") == "EVENT":
                self.pending_grid_context = "Follow-up selection from event: " + selected["description"]
            elif game.get("screen_type") == "REST":
                self.pending_grid_context = "Follow-up selection from campfire: " + selected["description"]
            elif game.get("screen_type") == "SHOP_SCREEN":
                self.pending_grid_context = "Follow-up selection from merchant: " + selected["description"]
            elif game.get("screen_type") == "NONE" and game.get("room_phase") == "COMBAT":
                self.pending_grid_context = "Follow-up selection from combat: " + selected["description"]
            self._audit("ACTION_ISSUED", decision_id=decision_id, selected_index=index, command=command, reason=reason)
            self._last_issued = fingerprint
            self._last_decision = {"action": selected["description"], "reason": reason,
                                   "act": game.get("act"), "floor": game.get("floor")}
            return self.action(command, game, label, "LLM",
                               legal_actions=[a["description"] for a in actions],
                               selected_action=selected["description"], metadata={
                                   "decision_id": decision_id, "selected_index": index,
                                   "llm_reason": reason, "decision_state": self._exact_state_summary(state),
                                   "permanent_card_reward": (
                                       self.reward_tracker.opened is not None or game.get("room_phase") != "COMBAT"
                                   ) if game.get("screen_type") == "CARD_REWARD" else None,
                                   "observation_audit": str(OBSERVATION_DIR / f"{self.current_run_id}.jsonl"),
                               })
        except base.ExperimentPausedError:
            raise
        except (ValueError, TypeError, KeyError, AttributeError, IndexError, OSError) as exc:
            try:
                self._audit("OBSERVATION_OR_PROTOCOL_ERROR", raw_wire_state=state,
                            error=f"{type(exc).__name__}: {exc}")
            except (ValueError, TypeError, OSError):
                pass
            self._pause("v2_observation_or_protocol_error", game, f"{type(exc).__name__}: {exc}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="Verify Run 69 and save a local pre-v2 evidence snapshot; never start the game.")
    args = parser.parse_args()
    if args.prepare:
        path = prepare_checkpoint()
        print(f"Run 69 snapshot verified: {path}")
        return
    review = Path(base.REFLECTION_OUTPUT_DIR) / "run_69_feedback_review.json"
    run_id, _ = verify_cutover(base.EVENTS_FILE, base.PLAYBOOK_FILE, review)
    verify_checkpoint(CHECKPOINT, run_id)
    base.STSAgent = DecisionNeutralC2Agent
    # Preserve original experiment identity for lineage validation, but label
    # every event with the new controller and research phase.
    base.CONTROLLER_HOTFIX = VARIANT
    base.main()


if __name__ == "__main__":
    main()
