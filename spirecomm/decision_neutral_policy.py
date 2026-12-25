"""Pure observation/action adapter for the C2 v2 experiment.

No policy, card rankings, combat simulation, learned-rule enforcement, or
fallback selection belongs here. Commands are mapped to the current snapshot.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from typing import Any


OBSERVATION_VERSION = "communicationmod-observable-state-v2"


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def display_card(card: dict) -> str:
    name = str(card.get("name") or card.get("id") or "Unknown card")
    upgrades = card.get("upgrades") or 0
    return f"{name}+{upgrades}" if upgrades and "+" not in name else name


def _rows(value):
    return value if isinstance(value, list) else []


def _card_count(game: dict) -> int:
    return sum(str(c).lower() == "card" for c in _rows(game.get("choice_list")))


@dataclass
class RewardTracker:
    """Protocol bookkeeping for CommunicationMod's stale reward entries.

    A reward already resolved by the LLM can remain in choice_list after the
    CARD_REWARD screen closes. Track its original ordinal, not its name and
    not a strategic preference. Never discard a different unresolved reward.
    """
    scope: tuple | None = None
    resolved_ordinals: set[int] = field(default_factory=set)
    opened: tuple[int, int] | None = None
    closed: bool = False

    def observe(self, game: dict) -> None:
        scope = (game.get("act"), game.get("floor"))
        screen = game.get("screen_type")
        if scope != self.scope or screen not in {"COMBAT_REWARD", "CARD_REWARD"}:
            self.scope = scope
            self.resolved_ordinals.clear()
            self.opened = None
            self.closed = False
            return
        if screen != "COMBAT_REWARD" or self.opened is None:
            return
        ordinal, before = self.opened
        after = _card_count(game)
        if not self.closed:
            raise ValueError("Card reward returned without a recorded selection")
        if after == before:
            self.resolved_ordinals.add(ordinal)
        elif after == before - 1:
            self.resolved_ordinals = {
                i - (i > ordinal) for i in self.resolved_ordinals if i != ordinal
            }
        elif after == 0:
            self.resolved_ordinals.clear()
        else:
            raise ValueError("Ambiguous change in combat reward list; refusing to hide choices")
        self.opened = None
        self.closed = False

    def selected(self, game: dict, action: dict) -> None:
        if game.get("screen_type") == "COMBAT_REWARD" and "card_reward_ordinal" in action:
            self.opened = (action["card_reward_ordinal"], _card_count(game))
            self.closed = False
        elif game.get("screen_type") == "CARD_REWARD" and self.opened is not None:
            if action["command"].split()[0] in {"CHOOSE", "SKIP", "RETURN", "CANCEL", "LEAVE", "PROCEED", "CONFIRM"}:
                self.closed = True


def observation(state: dict, *, keys: dict | None = None, context: dict | None = None) -> dict:
    """Preserve the wire state, including unknown/extension fields.

    Seed/RNG identifiers and hidden draw-pile order are not player observations.
    Keep all pile *contents*, and preserve order when Frozen Eye reveals it.
    Record the exact raw wire message separately for auditing, not in the prompt.
    Missing upstream fields remain missing (not zero or inferred card effects).
    """
    view = copy.deepcopy(state)
    game = view.get("game_state")
    if not isinstance(game, dict):
        raise ValueError("Missing game_state")
    for obj in (view, game):
        for key in ("seed", "rng", "rng_state", "random_seed", "seed_state"):
            obj.pop(key, None)
    combat = game.get("combat_state")
    if isinstance(combat, dict):
        frozen_eye = any(
            str(r.get("name", "")).casefold() == "frozen eye" or
            str(r.get("id", "")).casefold() == "frozen eye"
            for r in _rows(game.get("relics")) if isinstance(r, dict)
        )
        if isinstance(combat.get("draw_pile"), list) and not frozen_eye:
            combat["draw_pile"].sort(key=canonical_json)
        # UNKNOWN/DEBUG intent does not disclose an upcoming move. Some mod
        # builds still attach internal move data. Preserve visible enemy state.
        for monster in _rows(combat.get("monsters")):
            if isinstance(monster, dict) and str(monster.get("intent", "")).upper() in {"UNKNOWN", "DEBUG", "NONE"}:
                for name in ("move_id", "move_base_damage", "move_adjusted_damage", "move_hits"):
                    monster.pop(name, None)
    result = {
        "observation_version": OBSERVATION_VERSION,
        "state": view,
        "supplemental_protocol_context": copy.deepcopy(context or {}),
        "wire_observation_gaps": missing_wire_fields(state),
    }
    if keys is not None and (not isinstance(game.get("keys"), dict) or not {"ruby", "emerald", "sapphire"} <= set(game["keys"])):
        result["supplemental_protocol_context"]["tracked_keys_estimate"] = copy.deepcopy(keys)
    return result


def missing_wire_fields(state: dict) -> list[str]:
    """Diagnostics only. Does not guess values or veto legal moves."""
    game = state.get("game_state") or {}
    missing = [f"game_state.{k}" for k in (
        "current_hp", "max_hp", "gold", "act", "floor", "deck", "relics",
        "potions", "map", "screen_type", "screen_state", "act_boss", "keys"
    ) if k not in game]
    if isinstance(game.get("keys"), dict):
        missing.extend(f"game_state.keys.{k}" for k in ("ruby", "emerald", "sapphire") if k not in game["keys"])
    combat = game.get("combat_state")
    if game.get("room_phase") == "COMBAT" and game.get("screen_type") == "NONE":
        if not isinstance(combat, dict):
            missing.append("game_state.combat_state")
        else:
            missing.extend(f"combat_state.{k}" for k in (
                "player", "monsters", "hand", "draw_pile", "discard_pile", "exhaust_pile", "turn"
            ) if k not in combat)
    combat = combat if isinstance(combat, dict) else {}
    screen = game.get("screen_state") or {}
    for zone, items in (
        ("deck", game.get("deck")), ("hand", combat.get("hand")),
        ("draw_pile", combat.get("draw_pile")), ("discard_pile", combat.get("discard_pile")),
        ("exhaust_pile", combat.get("exhaust_pile")), ("screen.cards", screen.get("cards")),
        ("relics", game.get("relics")), ("potions", game.get("potions")),
        ("screen.relics", screen.get("relics")), ("screen.potions", screen.get("potions")),
    ):
        if any(isinstance(item, dict) and item.get("id") != "Potion Slot" and
               not any(item.get(k) for k in ("description", "raw_description", "text", "effect"))
               for item in _rows(items)):
            missing.append(f"{zone}.effect_text (not supplied for every item)")
    hand = _rows(combat.get("hand"))
    if hand and not any(isinstance(card, dict) and any(k in card for k in
                        ("damage", "block", "magic_number", "magicNumber", "base_damage", "base_block"))
                        for card in hand):
        missing.append("hand.dynamic_card_values (not supplied by wire)")
    return missing


def _action(command: str, description: str, **details) -> dict:
    return {"command": command, "description": description, **details}


def _live_monsters(game: dict):
    return [(i, m) for i, m in enumerate(_rows((game.get("combat_state") or {}).get("monsters")))
            if not m.get("is_gone", False) and not m.get("half_dead", False)]


def _full_potions(game: dict) -> bool:
    slots = game.get("potions")
    # A missing inventory is an upstream observation gap, not proof of a full belt.
    return isinstance(slots, list) and bool(slots) and all(p.get("id") != "Potion Slot" for p in slots)


def _reward_description(choice, reward):
    kind = str(reward.get("reward_type") or choice).upper()
    if kind in {"GOLD", "STOLEN_GOLD"}:
        return f"Collect {reward.get('gold', 'available')} gold ({kind.lower()})"
    if kind == "RELIC":
        return "Take relic " + str((reward.get("relic") or {}).get("name", choice))
    if kind == "POTION":
        return "Take potion " + str((reward.get("potion") or {}).get("name", choice))
    if kind == "CARD":
        return "Open card reward"
    if kind == "SAPPHIRE_KEY":
        return "Take Sapphire Key instead of linked relic " + str((reward.get("link") or {}).get("name", ""))
    if "KEY" in kind:
        return "Collect " + kind.replace("_", " ").title()
    return f"Collect reward {choice}"


def validate_decision_snapshot(state: dict) -> None:
    """Do not silently omit actions because command-critical state is missing."""
    game = state.get("game_state")
    commands = state.get("available_commands")
    if not isinstance(game, dict) or not isinstance(commands, list) or "screen_type" not in game:
        raise ValueError("Missing game state, screen type or available_commands")
    available = {str(c).lower() for c in commands}
    if "choose" in available and not isinstance(game.get("choice_list"), list):
        raise ValueError("CHOOSE advertised without a choice_list")
    active_combat = game.get("screen_type") == "NONE" and game.get("room_phase") == "COMBAT"
    combat = game.get("combat_state")
    if active_combat and ("play" in available or "end" in available):
        if not isinstance(combat, dict) or not all(isinstance(combat.get(k), expected)
                for k, expected in (("hand", list), ("monsters", list), ("player", dict))):
            raise ValueError("Combat advertised without complete hand/monster/player command state")
        if "play" in available and any(
            not isinstance(card, dict) or "is_playable" not in card or "has_target" not in card
            for card in combat["hand"]
        ):
            raise ValueError("Hand missing card playability/target flags")
    if "potion" in available:
        if not isinstance(game.get("potions"), list):
            raise ValueError("POTION advertised without potion slots")
        for potion in game["potions"]:
            if not isinstance(potion, dict) or (potion.get("id") != "Potion Slot" and
                    not all(key in potion for key in ("can_use", "can_discard", "requires_target"))):
                raise ValueError("Potion slot missing command flags")


def legal_actions(state: dict, resolved_rewards=()) -> list[dict]:
    """Enumerate commands from the mod's ready snapshot; never rank them.

    CHOOSE indices are the wire choice-list positions, except MAP where the
    mod's established name/coordinate command is used. A full potion belt
    cannot accept a potion, so discarding is exposed as its own separate action.
    Unknown screen types still expose their listed CHOOSE and navigation options.
    """
    if not state.get("ready_for_command") or not state.get("in_game"):
        return []
    validate_decision_snapshot(state)
    game = state["game_state"]
    available = {str(c).lower() for c in _rows(state.get("available_commands"))}
    screen = game.get("screen_type")
    screen_state = game.get("screen_state") or {}
    combat = game.get("combat_state") or {}
    choices = _rows(game.get("choice_list"))
    monsters = _live_monsters(game)
    actions = []
    if "play" in available and screen == "NONE" and game.get("room_phase") == "COMBAT":
        for hand_index, card in enumerate(_rows(combat.get("hand")), 1):
            if not card.get("is_playable"):
                continue
            description = "Play " + display_card(card)
            if card.get("has_target"):
                for slot, monster in monsters:
                    actions.append(_action(f"PLAY {hand_index} {slot}", f"{description} on {monster.get('name')} ({monster.get('current_hp')} HP)",
                                           hand_index=hand_index, card=card, target_index=slot))
            else:
                actions.append(_action(f"PLAY {hand_index}", description, hand_index=hand_index, card=card))

    if "choose" in available:
        option_text = {o.get("choice_index"): o for o in _rows(screen_state.get("options"))
                       if isinstance(o, dict) and not o.get("disabled")}
        card_ordinal = -1
        selected_ids = {c.get("uuid") for c in _rows(screen_state.get("selected_cards")) if c.get("uuid")}
        for i, choice in enumerate(choices):
            name = str(choice)
            lower = name.casefold()
            command = f"CHOOSE {i}"
            details = {"choice_index": i, "choice": choice}
            description = name
            if screen == "MAP":
                if not name or "\n" in name or "\r" in name:
                    raise ValueError("Invalid map choice label")
                command = "CHOOSE " + name
                description = "Move to " + name
            elif screen == "EVENT":
                opt = option_text.get(i, {})
                description = str(opt.get("text") or opt.get("label") or choice)
                details["event_option"] = opt
            elif screen in {"CARD_REWARD", "GRID", "HAND_SELECT", "BOSS_REWARD"}:
                prop = {"CARD_REWARD": "cards", "GRID": "cards", "HAND_SELECT": "hand", "BOSS_REWARD": "relics"}[screen]
                items = _rows(screen_state.get(prop))
                item = items[i] if i < len(items) else None
                if screen == "GRID":
                    # A selected item can be listed for deselection. Preserve the
                    # offered command rather than inferring that it is illegal.
                    details["already_selected"] = bool(item and item.get("uuid") in selected_ids)
                if screen == "BOSS_REWARD":
                    description = "Take boss relic " + str(item.get("name") if item else name)
                    details["relic"] = item
                elif screen == "CARD_REWARD" and lower == "bowl":
                    description = "Use Singing Bowl instead of taking a card"
                else:
                    description = ("Take " if screen == "CARD_REWARD" else "Select ") + (display_card(item) if item else name)
                    details["card"] = item
            elif screen == "SHOP_SCREEN":
                # Match for display only; do not drop choices based on value, price
                # heuristics, deck quality, or relic synergies.
                for prop, kind in (("cards", "card"), ("relics", "relic"), ("potions", "potion")):
                    matches = [x for x in _rows(screen_state.get(prop))
                               if lower in {str(x.get("name", "")).casefold(),
                                            str(x.get("id", "")).casefold(), display_card(x).casefold()}]
                    if matches:
                        if kind == "potion" and _full_potions(game):
                            description = None
                            break
                        if len(matches) == 1:
                            description = f"Buy {kind} {name} for {matches[0].get('price', 'listed')} gold"
                            details[kind] = matches[0]
                        else:
                            description = f"Buy {kind} {name} (wire choice {i}; see inventory)"
                            details["matching_inventory_entries"] = matches
                        break
                if description is None:
                    continue
                if lower == "purge":
                    description = f"Buy card removal for {screen_state.get('purge_cost', 'listed')} gold"
                elif description == name:
                    description = "Choose merchant option " + name
            elif screen == "COMBAT_REWARD":
                rewards = _rows(screen_state.get("rewards"))
                reward = rewards[i] if i < len(rewards) else {}
                kind = str(reward.get("reward_type") or choice).upper()
                if kind == "CARD":
                    card_ordinal += 1
                    if card_ordinal in resolved_rewards:
                        continue
                    details["card_reward_ordinal"] = card_ordinal
                if kind == "POTION" and _full_potions(game):
                    continue
                description = _reward_description(choice, reward)
                details["reward"] = reward
            elif screen == "REST":
                description = f"{name}: choose campfire option"
            elif screen == "CHEST":
                description = "Open chest" if lower == "open" else name
            elif screen == "SHOP_ROOM":
                description = "Enter merchant" if lower == "shop" else name
            actions.append(_action(command, description, **details))

    if "potion" in available:
        for slot, potion in enumerate(_rows(game.get("potions"))):
            if potion.get("id") == "Potion Slot":
                continue
            name = str(potion.get("name") or potion.get("id") or slot)
            if potion.get("can_use"):
                if potion.get("requires_target"):
                    if screen == "NONE" and game.get("room_phase") == "COMBAT":
                        for index, monster in monsters:
                            actions.append(_action(f"POTION use {slot} {index}", f"Use {name} on {monster.get('name')}",
                                                   potion_slot=slot, potion=potion, target_index=index))
                else:
                    actions.append(_action(f"POTION use {slot}", f"Use {name}", potion_slot=slot, potion=potion))
            if potion.get("can_discard"):
                actions.append(_action(f"POTION discard {slot}", f"Discard {name} from potion slot {slot}",
                                       potion_slot=slot, potion=potion))
    for verb, description in (
        ("end", "End turn"), ("proceed", "Proceed"), ("confirm", "Confirm selection"),
        ("skip", "Skip this card reward" if screen == "CARD_REWARD" else "Skip"),
        ("leave", "Leave"), ("return", "Return"), ("cancel", "Cancel"),
    ):
        if verb in available and (verb != "end" or (screen == "NONE" and game.get("room_phase") == "COMBAT")):
            # The mod advertises the exact verb; do not silently substitute a
            # strategic action. Alias deduplication is unnecessary.
            actions.append(_action(verb.upper(), description))
    return [{"action_index": i, **action} for i, action in enumerate(actions)]


def action_text_format() -> dict:
    return {
        "type": "json_schema", "name": "c2_v2_action_choice", "strict": True,
        "schema": {"type": "object", "properties": {
            "action_index": {"type": "integer"}, "reason": {"type": "string"},
        }, "required": ["action_index", "reason"], "additionalProperties": False},
    }


def parse_action(text: str, actions: list[dict]) -> tuple[int, str]:
    """Exact index validation, not tactical validation."""
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate response property")
            result[key] = value
        return result

    value = json.loads(text, object_pairs_hook=unique_pairs)
    if not isinstance(value, dict) or set(value) != {"action_index", "reason"}:
        raise ValueError("Expected action_index and reason only")
    index = value["action_index"]
    if type(index) is not int or not 0 <= index < len(actions):
        raise ValueError("action_index must identify a currently listed legal action")
    if not isinstance(value["reason"], str) or not value["reason"].strip():
        raise ValueError("Missing reason")
    return index, value["reason"]


def decision_label(game: dict, action: dict | None = None) -> str:
    screen = game.get("screen_type")
    if screen == "EVENT":
        return "NEOW_BLESSING" if (game.get("screen_state") or {}).get("event_name") == "Neow" else "EVENT_DECISION"
    if screen == "COMBAT_REWARD" and action:
        reward_type = str((action.get("reward") or {}).get("reward_type") or action.get("choice") or "").upper()
        if reward_type == "SAPPHIRE_KEY" or (reward_type == "RELIC" and
                "sapphire_key" in [str(c).casefold() for c in _rows(game.get("choice_list"))]):
            return "SAPPHIRE_KEY_DECISION"
        if "KEY" in reward_type:
            return "REWARD_KEY"
    return {
        "NONE": "COMBAT_DECISION" if game.get("room_phase") == "COMBAT" else "SCREEN_DECISION",
        "REST": "REST_DECISION", "CARD_REWARD": "CARD_REWARD_DECISION",
        "BOSS_REWARD": "BOSS_REWARD_DECISION", "MAP": "MAP_DECISION",
        "SHOP_SCREEN": "SHOP_DECISION", "SHOP_ROOM": "SHOP_ROOM_DECISION",
        "GRID": "GRID_DECISION", "HAND_SELECT": "HAND_SELECT_DECISION",
        "CHEST": "CHEST_DECISION", "COMBAT_REWARD": "GENERIC_REWARD_DECISION",
    }.get(screen, "SCREEN_DECISION")
