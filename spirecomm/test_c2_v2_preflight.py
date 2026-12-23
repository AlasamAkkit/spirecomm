"""Offline tests for v2. No game, network, real API, or research data writes."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import decision_neutral_policy as policy
import test_connection_c2_v2 as v2
from prepare_reflection import find_nearest_state_before, is_combat_generated_card_choice


def card(name="Strike", uuid="c1", **kw):
    return {"name": name, "uuid": uuid, "id": name, "cost": 1, "type": "ATTACK",
            "has_target": True, "is_playable": True, **kw}


def monster(name="Jaw Worm", **kw):
    return {"name": name, "current_hp": 25, "max_hp": 40, "block": 4, "intent": "ATTACK",
            "move_adjusted_damage": 12, "move_hits": 1, "powers": [], **kw}


def state(screen="NONE", commands=None, choices=None, **kw):
    game = {"seed": 123, "act": 1, "floor": 6, "current_hp": 1, "max_hp": 80, "gold": 100,
            "screen_type": screen, "screen_state": {}, "choice_list": choices or [],
            "room_phase": "COMBAT" if screen == "NONE" else "EVENT", "act_boss": "Guardian",
            "deck": [card()], "relics": [{"name": "Orichalcum", "counter": -1}],
            "potions": [{"id": "Potion Slot"}, {"id": "Potion Slot"}],
            "map": [{"x": 0, "y": 0, "symbol": "M", "children": [{"x": 1, "y": 1}]}],
            "keys": {"ruby": False, "emerald": False, "sapphire": False},
            "combat_state": {"turn": 2, "hand": [card(), card("Defend", "c2", has_target=False)],
                              "draw_pile": [card("Pommel Strike", "d2"), card("Bash", "d1")],
                              "discard_pile": [], "exhaust_pile": [],
                              "player": {"current_hp": 1, "block": 0, "energy": 1,
                                         "powers": [{"name": "Frail", "amount": 2}]},
                              "monsters": [monster()]},
            **kw}
    return {"ready_for_command": True, "in_game": True, "available_commands": commands or ["play", "end"],
            "game_state": game}


def mock_response(text):
    return SimpleNamespace(output_text=text, status="completed", output=[], incomplete_details=None,
                           usage=SimpleNamespace(input_tokens=10, output_tokens=5))


class ObservationTests(unittest.TestCase):
    def test_complete_wire_fields_and_unknown_extensions_retained(self):
        s = state()
        game = s["game_state"]
        game["future_extension"] = {"mod_provided_effects": [1, 2]}
        game["combat_state"]["hand"][0]["description"] = "effect supplied by mod"
        before = copy.deepcopy(s)
        view = policy.observation(s)["state"]
        self.assertEqual(s, before)
        self.assertNotIn("seed", view["game_state"])
        self.assertEqual(view["available_commands"], s["available_commands"])
        for k in ("deck", "relics", "potions", "map", "keys", "screen_state", "future_extension"):
            self.assertEqual(view["game_state"][k], game[k])
        self.assertEqual(view["game_state"]["combat_state"]["hand"], game["combat_state"]["hand"])
        self.assertCountEqual(view["game_state"]["combat_state"]["draw_pile"], game["combat_state"]["draw_pile"])

    def test_hidden_order_and_unknown_intent(self):
        s = state()
        game = s["game_state"]
        pile = game["combat_state"]["draw_pile"]
        game["combat_state"]["monsters"][0]["intent"] = "UNKNOWN"
        view = policy.observation(s)["state"]["game_state"]["combat_state"]
        self.assertNotIn("move_adjusted_damage", view["monsters"][0])
        self.assertEqual(view["draw_pile"], sorted(pile, key=policy.canonical_json))
        game["relics"].append({"name": "Frozen Eye"})
        self.assertEqual(policy.observation(s)["state"]["game_state"]["combat_state"]["draw_pile"], pile)

    def test_missing_wire_information_is_not_fabricated(self):
        s = state()
        del s["game_state"]["keys"]
        result = policy.observation(s, keys={"ruby": True})
        self.assertNotIn("keys", result["state"]["game_state"])
        self.assertEqual(result["supplemental_protocol_context"]["tracked_keys_estimate"], {"ruby": True})
        self.assertIn("game_state.keys", policy.missing_wire_fields(s))
        self.assertTrue(any("effect_text" in x for x in policy.missing_wire_fields(s)))


class LegalActionsTests(unittest.TestCase):
    def commands(self, s, resolved=()):
        return [a["command"] for a in policy.legal_actions(s, resolved)]

    def test_combat_bad_moves_are_legal_and_not_removed(self):
        s = state()
        self.assertEqual(self.commands(s), ["PLAY 1 0", "PLAY 2", "END"])

    def test_card_and_target_identity_duplicate_names(self):
        s = state()
        c = s["game_state"]["combat_state"]
        c["hand"] = [card(uuid="c1"), card(uuid="c2"), card("Unplayable", "c3", is_playable=False)]
        c["monsters"] = [monster("Louse"), monster("Louse"), monster("Dead", is_gone=True)]
        actions = policy.legal_actions(s)
        self.assertEqual([a["command"] for a in actions], ["PLAY 1 0", "PLAY 1 1", "PLAY 2 0", "PLAY 2 1", "END"])
        self.assertEqual(actions[2]["card"]["uuid"], "c2")

    def test_all_potions_and_end_even_when_unwise(self):
        s = state(commands=["play", "end", "potion"], potions=[
            {"id": "p1", "name": "Target Potion", "can_use": True, "can_discard": True, "requires_target": True},
            {"id": "p2", "name": "Block Potion", "can_use": True, "can_discard": True, "requires_target": False},
        ])
        self.assertIn("POTION use 0 0", self.commands(s))
        self.assertIn("POTION discard 1", self.commands(s))
        self.assertIn("END", self.commands(s))

    def test_card_reward_all_choices_and_skip(self):
        s = state("CARD_REWARD", ["choose", "skip"], ["Clash", "Bash", "bowl"],
                  screen_state={"cards": [card("Clash"), card("Bash")], "bowl_available": True})
        self.assertEqual(self.commands(s), ["CHOOSE 0", "CHOOSE 1", "CHOOSE 2", "SKIP"])

    def test_chest_shop_rest_map_event_and_reward_choices(self):
        for screen, commands, choices, expected in (
            ("CHEST", ["choose", "proceed"], ["open"], ["CHOOSE 0", "PROCEED"]),
            ("SHOP_ROOM", ["choose", "proceed"], ["shop"], ["CHOOSE 0", "PROCEED"]),
            ("REST", ["choose"], ["rest", "smith"], ["CHOOSE 0", "CHOOSE 1"]),
            ("MAP", ["choose"], ["x=1", "x=3"], ["CHOOSE x=1", "CHOOSE x=3"]),
            ("EVENT", ["choose"], ["talk", "leave"], ["CHOOSE 0", "CHOOSE 1"]),
            ("COMBAT_REWARD", ["choose", "proceed"], ["gold", "relic", "card"], ["CHOOSE 0", "CHOOSE 1", "CHOOSE 2", "PROCEED"]),
            ("BOSS_REWARD", ["choose", "skip"], ["Relic A", "Relic B"], ["CHOOSE 0", "CHOOSE 1", "SKIP"]),
            ("HAND_SELECT", ["choose", "confirm"], ["Strike", "Defend"], ["CHOOSE 0", "CHOOSE 1", "CONFIRM"]),
            ("GRID", ["choose", "confirm"], ["Strike", "Defend"], ["CHOOSE 0", "CHOOSE 1", "CONFIRM"]),
        ):
            with self.subTest(screen=screen):
                self.assertEqual(self.commands(state(screen, commands, choices)), expected)

    def test_full_belt_only_blocks_unexecutable_pickup(self):
        p = {"id": "p1", "name": "Energy Potion", "can_use": True, "can_discard": True, "requires_target": False}
        s = state("COMBAT_REWARD", ["choose", "proceed", "potion"], ["potion", "card"], potions=[p])
        self.assertNotIn("CHOOSE 0", self.commands(s))
        self.assertIn("POTION discard 0", self.commands(s))
        self.assertIn("PROCEED", self.commands(s))

    def test_sapphire_tradeoff_and_optional_gold(self):
        s = state("COMBAT_REWARD", ["choose", "proceed"], ["gold", "relic", "sapphire_key"],
                  screen_state={"rewards": [{"reward_type":"GOLD","gold":15},
                                            {"reward_type":"RELIC","relic":{"name":"Anchor"}},
                                            {"reward_type":"SAPPHIRE_KEY","link":{"name":"Anchor"}}]})
        self.assertEqual(self.commands(s), ["CHOOSE 0", "CHOOSE 1", "CHOOSE 2", "PROCEED"])
        self.assertIn("Sapphire Key", policy.legal_actions(s)[2]["description"])

    def test_stale_card_reward_tracker_only_resolved_ordinal(self):
        tracker = policy.RewardTracker()
        s = state("COMBAT_REWARD", ["choose", "proceed"], ["gold", "card", "card"])
        game = s["game_state"]
        tracker.observe(game)
        actions = policy.legal_actions(s)
        tracker.selected(game, actions[2])
        cr = state("CARD_REWARD", ["choose", "skip"], ["Bash"])
        tracker.observe(cr["game_state"])
        tracker.selected(cr["game_state"], policy.legal_actions(cr)[1])
        tracker.observe(game)
        self.assertEqual(tracker.resolved_ordinals, {1})
        self.assertEqual(self.commands(s, tracker.resolved_ordinals), ["CHOOSE 0", "CHOOSE 1", "PROCEED"])

    def test_missing_action_space_fields_pause_instead_of_hiding_choices(self):
        s = state()
        del s["game_state"]["combat_state"]["hand"]
        with self.assertRaisesRegex(ValueError, "hand/monster/player"):
            policy.legal_actions(s)
        s = state("EVENT", ["choose"], ["one"])
        del s["game_state"]["choice_list"]
        with self.assertRaisesRegex(ValueError, "choice_list"):
            policy.legal_actions(s)

    def test_not_ready_cannot_generate_commands(self):
        s = state()
        s["ready_for_command"] = False
        self.assertEqual(self.commands(s), [])


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(patch.stopall)
        patch.object(v2, "OBSERVATION_DIR", self.dir / "audit").start()
        patch.object(v2.base, "PAUSE_FILE", self.dir / "pause.txt").start()
        patch.object(v2.base, "EVENTS_FILE", self.dir / "events.jsonl").start()

    def agent(self, answers):
        a = object.__new__(v2.DecisionNeutralC2Agent)
        v2.lifecycle.BaseSTSAgent.__init__(a, use_llm=False, enable_logging=False)
        a.enable_logging = True
        a.current_run_id = "test-70"
        a.completed_run_count = 69
        a.use_llm = True
        a.reward_tracker = policy.RewardTracker()
        a._audit_sequence = 0
        a._last_issued = None
        a._same_state_count = 0
        a._last_decision = None
        a._unfinished_attempt = None
        a.events = []
        a.requests = []
        a.log_debug = lambda *args, **kwargs: None
        a.log_run_event = lambda typ, game=None, **kw: a.events.append({"event_type": typ, **kw})
        a.playbook = {"updated_through_run":69, "categories":{"CARD_REWARD":[
            {"rule_id":"lesson1","category":"CARD_REWARD","applies_to":["CARD_REWARD"],
             "authoritative":True,"guidance":"Never take Clash.","source_memory_ids":["m1"]}]}}
        def create(**kw):
            a.requests.append(kw)
            return mock_response(answers.pop(0))
        a.client = SimpleNamespace(responses=SimpleNamespace(create=create))
        return a

    def test_fatal_end_turn_executed_without_override(self):
        a = self.agent(['{"action_index":2,"reason":"I choose to end."}'])
        command = a.handle_state(state())
        self.assertEqual(command, "END")
        self.assertEqual(len(a.requests), 1)
        self.assertEqual(a.requests[0]["text"]["format"], policy.action_text_format())
        issued = next(e for e in a.events if e["event_type"] == "ACTION")
        self.assertEqual(issued["command"], "END")
        self.assertEqual(issued["decision_source"], "LLM")
        self.assertEqual(issued["metadata"]["decision_state"]["combat"]["energy"], 1)

    def test_human_prohibition_is_memory_not_action_filter(self):
        a = self.agent(['{"action_index":0,"reason":"I choose Clash."}'])
        s = state("CARD_REWARD", ["choose", "skip"], ["Clash"], screen_state={"cards":[card("Clash")]})
        self.assertEqual(a.handle_state(s), "CHOOSE 0")
        self.assertIn("Never take Clash.", a.requests[0]["input"])
        self.assertIn("Take Clash", a.requests[0]["input"])
        self.assertNotIn("expert prior=", a.requests[0]["input"])

    def test_fresh_request_for_each_action_after_updated_state(self):
        a = self.agent(['{"action_index":0,"reason":"Play card."}', '{"action_index":0,"reason":"End."}'])
        s = state()
        self.assertEqual(a.handle_state(s), "PLAY 1 0")
        s = state(commands=["end"])
        s["game_state"]["combat_state"]["hand"] = []
        s["game_state"]["combat_state"]["player"]["energy"] = 0
        self.assertEqual(a.handle_state(s), "END")
        self.assertEqual(len(a.requests), 2)
        self.assertIn('"energy":0', a.requests[1]["input"])
        records = [json.loads(l) for l in (v2.OBSERVATION_DIR / "test-70.jsonl").read_text().splitlines()]
        observations = [r for r in records if r["event_type"] == "OBSERVATION"]
        self.assertEqual(len(observations), 2)
        self.assertNotEqual(observations[0]["decision_id"], observations[1]["decision_id"])
        self.assertEqual(observations[0]["raw_wire_state"]["game_state"]["seed"], 123)
        self.assertNotIn("seed", observations[0]["model_observation"]["state"]["game_state"])

    def test_invalid_output_reprompt_no_fallback(self):
        a = self.agent(['{"action_index":99,"reason":"invalid"}', '{"action_index":true,"reason":"invalid"}',
                        '{"action_index":1,"reason":"Play Defend."}'])
        self.assertEqual(a.handle_state(state()), "PLAY 2")
        self.assertEqual(len(a.requests), 3)
        self.assertEqual(sum(e["event_type"] == "ACTION" for e in a.events), 1)

    def test_invalid_three_times_pauses_without_action(self):
        a = self.agent(["bad", "bad", "bad"])
        with self.assertRaises(v2.base.ExperimentPausedError):
            a.handle_state(state())
        self.assertFalse(any(e["event_type"] == "ACTION" for e in a.events))

    def test_optional_reward_leaving_is_not_autocollected(self):
        a = self.agent(['{"action_index":2,"reason":"Leave all rewards."}'])
        s = state("COMBAT_REWARD", ["choose", "proceed"], ["gold", "card"])
        self.assertEqual(a.handle_state(s), "PROCEED")
        self.assertEqual(len(a.requests), 1)

    def test_permanent_reward_remains_permanent_with_stale_combat_phase(self):
        a = self.agent(['{"action_index":0,"reason":"Open."}', '{"action_index":0,"reason":"Take."}'])
        self.assertEqual(a.handle_state(state("COMBAT_REWARD", ["choose", "proceed"], ["card"])), "CHOOSE 0")
        cr = state("CARD_REWARD", ["choose", "skip"], ["Bash"],
                   screen_state={"cards":[card("Bash")]}, room_phase="COMBAT")
        self.assertEqual(a.handle_state(cr), "CHOOSE 0")
        event = [e for e in a.events if e["event_type"] == "ACTION"][-1]
        event["room_phase"] = "COMBAT"
        self.assertTrue(event["metadata"]["permanent_card_reward"])
        self.assertFalse(is_combat_generated_card_choice(event))

    def test_exact_reflection_state_wins_over_old_compact_summary(self):
        a = self.agent(['{"action_index":2,"reason":"End."}'])
        a.handle_state(state())
        action = next(e for e in a.events if e["event_type"] == "ACTION")
        exact = find_nearest_state_before(action, [{"combat":{"energy":9}}], require_combat=True)
        self.assertEqual(exact["combat"]["energy"], 1)
        self.assertEqual(exact["combat"]["player_powers"][0]["name"], "Frail")

    def test_unattached_live_state_fails_closed(self):
        a = self.agent([])
        a.current_run_id = None
        with self.assertRaises(v2.base.ExperimentPausedError):
            a.handle_state(state())
        self.assertFalse(a.requests)

    def test_no_missing_game_over_fabricated_loss(self):
        a = self.agent([])
        a.was_in_game = True
        a.run_end_logged = False
        with self.assertRaises(v2.base.ExperimentPausedError):
            a.handle_state({"ready_for_command":True,"in_game":False,"available_commands":["start"]})
        self.assertFalse(any(e["event_type"] == "RUN_END" for e in a.events))


class BoundaryTests(unittest.TestCase):
    def test_cutover_requires_exact_reflected_run_and_no_legacy_run70(self):
        with tempfile.TemporaryDirectory() as d:
            e, p, r = (Path(d)/name for name in ["events", "playbook", "review"])
            r.write_text(json.dumps({"source_run":69,"source_run_id":"r69","status":"FINALIZED",
                                     "review_decision":"HUMAN_TEACHING","human_feedback":"Teach!"}))
            p.write_text(json.dumps({"updated_through_run":69}))
            rows = [{"event_type":"RUN_END","completed_run_number":69,"run_id":"r69"},
                    {"event_type":"POST_RUN_REFLECTION_COMPLETE","completed_run_number":69,"reflected_run_id":"r69"}]
            e.write_text("\n".join(map(json.dumps,rows)))
            self.assertEqual(v2.verify_cutover(e,p,r), ("r69",69))
            rows.append({"event_type":"RUN_START","run_id":"old70","controller_variant":"old"})
            e.write_text("\n".join(map(json.dumps,rows)))
            with self.assertRaises(ValueError):
                v2.verify_cutover(e,p,r)

    def test_prepare_checkpoint_is_verified_write_once(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output = root / "reflection"
            output.mkdir()
            events = root / "run_events_c2.jsonl"
            review = output / "run_69_feedback_review.json"
            memory = root / "condition_c2_raw_memory.jsonl"
            playbook = root / "condition_c2_playbook.json"
            events.write_text("\n".join(map(json.dumps, [
                {"event_type":"RUN_END","completed_run_number":69,"run_id":"r69"},
                {"event_type":"POST_RUN_REFLECTION_COMPLETE","completed_run_number":69,"reflected_run_id":"r69"},
            ])))
            review.write_text(json.dumps({"source_run":69,"source_run_id":"r69",
                                          "status":"FINALIZED","review_decision":"APPROVE_INITIAL"}))
            memory.write_text("test memory")
            playbook.write_text(json.dumps({"updated_through_run":69}))
            path = root / "checkpoint.zip"
            with patch.multiple(v2.base, PROJECT_DIR=root, EVENTS_FILE=events, MEMORY_FILE=memory,
                                PLAYBOOK_FILE=playbook, REFLECTION_OUTPUT_DIR=output,
                                LOG_FILE=root/"log", DEBUG_FILE=root/"debug", STATE_DUMPS_FILE=root/"dump",
                                FEEDBACK_BANK_FILE=root/"feedback"), patch.multiple(v2.lifecycle,
                                PROGRESS_FILE=root/"progress", SEED_STATE_FILE=root/"seeds"):
                self.assertEqual(v2.prepare_checkpoint(path), path)
                v2.verify_checkpoint(path, "r69")
                before = path.read_bytes()
                self.assertEqual(v2.prepare_checkpoint(path), path)
                self.assertEqual(before, path.read_bytes())

    def test_strict_index_must_be_unique_and_valid(self):
        actions = [{"command":"END"}]
        for raw in ['{"action_index":true,"reason":"x"}','{"action_index":1,"reason":"x"}',
                    '{"action_index":0,"action_index":0,"reason":"x"}','{"action_index":0,"reason":""}']:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                policy.parse_action(raw,actions)


if __name__ == "__main__":
    unittest.main()
