"""
La Propagande par le Fait — Flask Web UI
Run with: python3 anarchy_game/app.py
"""

import uuid
import random
import json
from flask import Flask, render_template, request, jsonify, session

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from game_v3 import (
    REGIONS, MAX_GARRISON, MAX_CELLS_PER_REGION, BUY_CELL_COST, BUY_GARRISON_COST,
    ANARCHIST_CARDS, GOVERNMENT_CARDS,
    GameState, anarchist_ai_turn, government_ai_turn
)

app = Flask(__name__)
app.secret_key = "propagande-par-le-fait-1892"

# Server-side game storage keyed by session ID
games = {}


# ──────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────

def get_game():
    """Get the current game state from the session."""
    gid = session.get("game_id")
    if gid and gid in games:
        return games[gid]
    return None


def serialize_state(g):
    """Serialize game state to JSON-safe dict, respecting fog of war."""
    state = g["state"]
    side = g["side"]
    phase = g.get("phase", "play")

    regions = {}
    for name, data in REGIONS.items():
        r = {
            "name": name,
            "x": data["x"],
            "y": data["y"],
            "food": state.get_region_food(name),
            "base_food": data["food"],
            "owner": state.region_owner[name],
            "garrison": state.garrisons[name],
            "revealed_cells": state.revealed_cells[name],
            "unrest": state.unrest[name],
            "neighbors": data["neighbors"],
            "frontline": data.get("frontline", False),
            "paralyzed": state.paralyzed[name] > 0,
            "curfew": state.curfew[name] > 0,
            "food_halved": state.food_halved[name] > 0,
            "bread_subsidized": state.bread_subsidized[name] > 0,
            "face_down_token": state.face_down_tokens[name],
            "martial_law": state.martial_law_region == name,
        }

        # Fog of war: anarchist sees hidden cells, govt does not
        if side == "anarchist":
            r["hidden_cells"] = state.hidden_cells[name]
            r["protected"] = state.protected_cells[name] > 0
        else:
            r["hidden_cells"] = None  # govt cannot see
            r["protected"] = False

        regions[name] = r

    # Hand: only show the human player's hand
    if side == "anarchist":
        hand = [{"name": c["name"], "cost": c["cost"], "effect": c["effect"],
                 "value": c["value"], "desc": c["desc"], "type": c["type"]}
                for c in state.anarchist_hand]
        food = state.anarchist_food
    else:
        hand = [{"name": c["name"], "cost": c["cost"], "effect": c["effect"],
                 "value": c["value"], "desc": c["desc"], "type": c["type"]}
                for c in state.govt_hand]
        food = state.govt_food

    return {
        "turn": state.turn,
        "phase": phase,
        "side": side,
        "anarchist_points": state.anarchist_points,
        "govt_points": state.govt_points,
        "winning_score": state.winning_score,
        "anarchist_food": state.anarchist_food if side == "anarchist" else None,
        "govt_food": state.govt_food if side == "govt" else None,
        "food": food,
        "hand": hand,
        "regions": regions,
        "log": g.get("turn_log", []),
        "ai_actions": g.get("ai_actions", []),  # What the AI did this turn
        "full_log": state.log[-50:],
        "commune_active": state.commune_active,
        "commune_turns_held": state.commune_turns_held,
        "winner": state.get_winner(),
        "cards_played": g.get("cards_played", 0),
        "max_cards": 4,
        "placement_remaining": g.get("placement_remaining", 0),
        "placement_used": g.get("placement_used", []),
        "ww1_active": state.turn >= 5,
        "stats": state.stats,
        "deck_remaining": len(state.anarchist_deck) if side == "anarchist" else len(state.govt_deck),
        "buy_cost": BUY_CELL_COST if side == "anarchist" else BUY_GARRISON_COST,
        "can_buy": (food >= (BUY_CELL_COST if side == "anarchist" else BUY_GARRISON_COST)
                    and g.get("bought_this_turn", 0) < 1),
        "can_move": g.get("moved_this_turn", 0) < 1,
    }


# ──────────────────────────────────────────────────────────
# CARD EXECUTION (server-side, no interactive prompts)
# ──────────────────────────────────────────────────────────

def execute_card(state, side, card, targets):
    """
    Execute a card given pre-selected targets.
    targets is a list of region names (0, 1, or 2 depending on card).
    Returns (success: bool, messages: list[str])
    """
    effect = card["effect"]
    msgs = []
    t0 = targets[0] if len(targets) > 0 else None
    t1 = targets[1] if len(targets) > 1 else None

    if side == "anarchist":
        return _exec_anarchist(state, card, effect, t0, t1, targets, msgs)
    else:
        return _exec_govt(state, card, effect, t0, t1, targets, msgs)


def _exec_anarchist(state, card, effect, t0, t1, targets, msgs):
    if effect == "place_cell":
        placed = 0
        for t in targets[:card["value"]]:
            if state.curfew[t] <= 0 and state.martial_law_region != t:
                state.place_hidden_cell(t)
                msgs.append(f"Placed hidden cell in {t}")
                placed += 1
        return placed > 0, msgs

    elif effect == "steal_food":
        if not t0 or state.region_owner[t0] != "govt":
            return False, ["No valid target"]
        stolen = min(state.get_region_food(t0), max(2, state.govt_food // 8))
        state.anarchist_food += stolen
        state.govt_food = max(0, state.govt_food - stolen)
        state.stats["anarchist_food_stolen"] += stolen
        msgs.append(f"Stole {stolen} food from {t0}")
        return True, msgs

    elif effect == "attack_bonus":
        if not t0 or state.revealed_cells[t0] <= 0 or state.region_owner[t0] != "govt":
            return False, ["No valid target"]
        attack_str = state.revealed_cells[t0] + card["value"] + random.randint(1, 6) + random.randint(1, 6)
        defend_str = state.garrisons[t0] + random.randint(1, 6) + random.randint(1, 6)
        msgs.append(f"Attack: {attack_str} vs Defense: {defend_str}")
        if attack_str > defend_str:
            state.garrisons[t0] = max(0, state.garrisons[t0] - 1)
            state.update_region_control(t0)
            msgs.append(f"Attack succeeded! Garrison in {t0} reduced.")
        else:
            state.anarchist_food = max(0, state.anarchist_food - 1)
            msgs.append(f"Attack failed! Lost 1 food.")
        return True, msgs

    elif effect == "damage_garrison":
        if not t0 or state.garrisons[t0] <= 0 or state.region_owner[t0] != "govt":
            return False, ["No valid target"]
        state.garrisons[t0] -= 1
        state.update_region_control(t0)
        msgs.append(f"Removed garrison from {t0}")
        return True, msgs

    elif effect == "halve_food":
        if not t0 or state.region_owner[t0] != "govt":
            return False, ["No valid target"]
        state.food_halved[t0] = card["value"]
        msgs.append(f"Sabotaged {t0}! Food halved for {card['value']} turns.")
        return True, msgs

    elif effect == "paralyze":
        if not t0 or state.region_owner[t0] != "govt":
            return False, ["No valid target"]
        state.paralyzed[t0] = 1
        msgs.append(f"General Strike paralyzes {t0}!")
        return True, msgs

    elif effect == "convert_garrison":
        if not t0 or state.garrisons[t0] <= 0:
            return False, ["No valid target"]
        state.garrisons[t0] -= 1
        state.revealed_cells[t0] += 1
        state.update_region_control(t0)
        msgs.append(f"Garrison in {t0} defects to the cause!")
        return True, msgs

    elif effect == "remove_frontline":
        if not t0 or not REGIONS[t0].get("frontline") or state.garrisons[t0] <= 0:
            return False, ["No valid frontline target"]
        removed = min(card["value"], state.garrisons[t0])
        state.garrisons[t0] -= removed
        state.update_region_control(t0)
        msgs.append(f"Removed {removed} garrisons from {t0}")
        return True, msgs

    elif effect == "activate_cell":
        if not t0 or state.hidden_cells[t0] <= 0:
            return False, ["No hidden cells there"]
        state.reveal_cell(t0)
        msgs.append(f"Cell activated in {t0}! Now {state.revealed_cells[t0]} active.")
        return True, msgs

    elif effect == "free_point":
        state.anarchist_points += 1
        msgs.append(f"Propaganda of the Deed! +1 point ({state.anarchist_points} total)")
        return True, msgs

    elif effect == "cell_and_point":
        if not t0 or state.curfew[t0] > 0:
            return False, ["No valid target"]
        state.place_hidden_cell(t0)
        state.anarchist_points += 1
        msgs.append(f"Cell placed in {t0} + 1 point!")
        return True, msgs

    elif effect == "draw_cards":
        for _ in range(card["value"]):
            state.draw_card("anarchist")
        msgs.append(f"Drew {card['value']} cards!")
        return True, msgs

    elif effect == "cell_and_food":
        if not t0 or state.curfew[t0] > 0:
            return False, ["No valid target"]
        state.place_hidden_cell(t0)
        state.anarchist_food += card["value"]
        msgs.append(f"Cell placed in {t0} + {card['value']} food!")
        return True, msgs

    elif effect == "move_food":
        state.anarchist_food += 2
        msgs.append(f"Mutual Aid! +2 food from cooperative networks.")
        return True, msgs

    elif effect == "food_boost":
        if t0 and state.region_owner[t0] == "anarchist":
            state.region_food_boost[t0] = state.region_food_boost.get(t0, 0) + card["value"]
            msgs.append(f"Union Hall in {t0}! Food boosted.")
        else:
            state.anarchist_food += 2
            msgs.append(f"Union Hall gives +2 food (no regions to boost).")
        return True, msgs

    elif effect == "protect_cells":
        if not t0 or state.hidden_cells[t0] <= 0:
            return False, ["No hidden cells there"]
        state.protected_cells[t0] = card["value"]
        msgs.append(f"Cells in {t0} protected for {card['value']} turns!")
        return True, msgs

    elif effect == "unrest_boost":
        if not t0 or (state.hidden_cells[t0] + state.revealed_cells[t0]) <= 0:
            return False, ["Need cells in target region"]
        state.unrest[t0] = min(6, state.unrest[t0] + 1)
        msgs.append(f"Unrest in {t0} now {state.unrest[t0]}!")
        return True, msgs

    elif effect == "increase_upkeep":
        total_g = sum(state.garrisons[r] for r in REGIONS)
        state.extra_upkeep = card["value"] * total_g // 3
        msgs.append(f"War Weariness! Govt upkeep increased by {state.extra_upkeep}.")
        return True, msgs

    elif effect == "increase_skim":
        state.skim_per_cell = min(3, state.skim_per_cell + card["value"])
        msgs.append(f"Worker Sympathy! Skim now {state.skim_per_cell} food/cell.")
        return True, msgs

    elif effect == "martyrdom":
        state.anarchist_points += card["value"]
        msgs.append(f"Martyrdom inspires! +{card['value']} points.")
        return True, msgs

    elif effect == "block_movement":
        state.govt_movement_blocked = True
        msgs.append(f"Railway Sabotage! Government can't move garrisons this turn.")
        return True, msgs

    elif effect == "insurrection":
        if not t0 or (state.hidden_cells[t0] + state.revealed_cells[t0]) <= 0:
            return False, ["Need cells in target region"]
        while state.hidden_cells[t0] > 0:
            state.reveal_cell(t0)
        attack = state.revealed_cells[t0] + card["value"] + random.randint(1, 6) + random.randint(1, 6)
        defend = state.garrisons[t0] + random.randint(1, 6) + random.randint(1, 6)
        msgs.append(f"INSURRECTION! Attack: {attack} vs Defense: {defend}")
        if attack > defend:
            state.garrisons[t0] = 0
            state.update_region_control(t0)
            msgs.append(f"INSURRECTION SUCCEEDS in {t0}!")
        else:
            state.revealed_cells[t0] = max(0, state.revealed_cells[t0] - 2)
            msgs.append(f"Insurrection crushed! Lost 2 cells.")
        return True, msgs

    elif effect == "bread_riot":
        if not t0 or state.region_owner[t0] != "govt":
            return False, ["No valid target"]
        stolen = min(card["value"], state.get_region_food(t0))
        state.anarchist_food += stolen
        state.govt_food = max(0, state.govt_food - stolen)
        state.unrest[t0] = min(6, state.unrest[t0] + 1)
        msgs.append(f"Bread Riot in {t0}! Stole {stolen} food, +1 unrest.")
        return True, msgs

    elif effect == "comrade_network":
        if not t0 or not t1:
            return False, ["Need source and destination"]
        if state.hidden_cells[t0] < 1:
            return False, ["No hidden cells in source"]
        if state.curfew[t1] > 0 or t0 == t1:
            return False, ["Invalid destination"]
        state.hidden_cells[t0] -= 1
        if state.hidden_cells[t0] == 0:
            state.face_down_tokens[t0] = False
        state.place_hidden_cell(t1)
        msgs.append(f"Cell moved from {t0} to {t1}!")
        return True, msgs

    elif effect == "paris_commune":
        if state.hidden_cells["Paris"] + state.revealed_cells["Paris"] < 1:
            return False, ["Need at least 1 cell in Paris"]
        while state.hidden_cells["Paris"] > 0:
            state.reveal_cell("Paris")
        state.revealed_cells["Paris"] += 2
        state.commune_active = True
        state.commune_turns_held = 0
        state.anarchist_points += 3
        state.stats["commune_declared"] = True
        state.update_region_control("Paris")
        msgs.append("PARIS COMMUNE DECLARED! All cells revealed + 2 bonus fighters. +3 pts!")
        msgs.append("Hold Paris for 3 turns for +5 bonus points!")
        return True, msgs

    elif effect == "remove_strongest":
        if not t0 or state.garrisons[t0] <= 0 or state.region_owner[t0] != "govt":
            return False, ["No valid target"]
        state.garrisons[t0] = max(0, state.garrisons[t0] - 1)
        state.anarchist_points += 1
        state.update_region_control(t0)
        msgs.append(f"Official assassinated in {t0}! -1 garrison, +1 pt.")
        return True, msgs

    elif effect == "attack_two_regions":
        hit = 0
        for t in targets[:2]:
            if t and state.garrisons[t] > 0 and state.region_owner[t] == "govt":
                state.garrisons[t] = max(0, state.garrisons[t] - 1)
                state.update_region_control(t)
                msgs.append(f"Bomb damages {t}!")
                hit += 1
        return hit > 0, msgs

    else:
        msgs.append(f"Card effect '{effect}' played.")
        return True, msgs


def _exec_govt(state, card, effect, t0, t1, targets, msgs):
    if effect == "raid_region":
        if not t0:
            return False, ["Pick a region to raid"]
        if state.hidden_cells[t0] > 0:
            if state.remove_cell(t0, hidden=True):
                state.govt_points += 2
                state.stats["raids_found"] += 1
                msgs.append(f"FOUND AND REMOVED a cell in {t0}! +2 pts!")
            else:
                state.stats["raids_empty"] += 1
                msgs.append(f"Cell in {t0} escaped! (forged documents)")
        else:
            state.stats["raids_empty"] += 1
            msgs.append(f"Found nothing in {t0}! Wasted food.")
        return True, msgs

    elif effect == "reveal_cells_capped":
        if not t0 or state.hidden_cells[t0] <= 0:
            return False, ["No hidden cells there"]
        removed = min(card["value"], state.hidden_cells[t0])
        state.hidden_cells[t0] -= removed
        if state.hidden_cells[t0] == 0:
            state.face_down_tokens[t0] = False
        state.govt_points += removed * 2
        state.stats["cells_destroyed"] += removed
        msgs.append(f"Removed {removed} cells in {t0}! +{removed*2} pts!")
        return True, msgs

    elif effect == "spy_and_remove":
        if not t0:
            return False, ["Pick a region"]
        if state.hidden_cells[t0] > 0:
            state.remove_cell(t0, hidden=True)
            state.govt_points += 2
            msgs.append(f"Agent found a cell in {t0}! +2 pts!")
        else:
            msgs.append(f"Agent found nothing in {t0}.")
        return True, msgs

    elif effect == "permanent_remove":
        if not t0 or (state.hidden_cells[t0] <= 0 and state.revealed_cells[t0] <= 0):
            return False, ["No cells there"]
        if state.revealed_cells[t0] > 0:
            state.revealed_cells[t0] -= 1
            state.stats["cells_destroyed"] += 1
            state.update_region_control(t0)
            msgs.append(f"Deported revealed anarchist from {t0}!")
        elif state.hidden_cells[t0] > 0:
            state.remove_cell(t0, hidden=True)
            msgs.append(f"Deported hidden anarchist from {t0}!")
        return True, msgs

    elif effect == "add_garrison":
        if not t0 or state.region_owner[t0] != "govt" or state.garrisons[t0] >= MAX_GARRISON:
            return False, ["Invalid target"]
        added = min(card["value"], MAX_GARRISON - state.garrisons[t0])
        state.garrisons[t0] += added
        state.update_region_control(t0)
        msgs.append(f"+{added} garrisons in {t0}!")
        return True, msgs

    elif effect == "defense_and_remove":
        if not t0 or (state.hidden_cells[t0] <= 0 and state.revealed_cells[t0] <= 0):
            return False, ["No cells there"]
        if state.garrisons[t0] < MAX_GARRISON:
            state.garrisons[t0] = min(MAX_GARRISON, state.garrisons[t0] + 2)
        if state.hidden_cells[t0] > 0:
            state.remove_cell(t0, hidden=True)
        elif state.revealed_cells[t0] > 0:
            state.revealed_cells[t0] -= 1
            state.stats["cells_destroyed"] += 1
        state.update_region_control(t0)
        msgs.append(f"Clemenceau crushes resistance in {t0}!")
        return True, msgs

    elif effect == "destroy_all_cells":
        if not t0 or (state.hidden_cells[t0] + state.revealed_cells[t0]) <= 0:
            return False, ["No cells there"]
        total = state.hidden_cells[t0] + state.revealed_cells[t0]
        state.hidden_cells[t0] = 0
        state.revealed_cells[t0] = 0
        state.face_down_tokens[t0] = False
        state.stats["cells_destroyed"] += total
        state.govt_points += total * 2
        state.update_region_control(t0)
        msgs.append(f"Destroyed all {total} cells in {t0}! +{total*2} pts!")
        return True, msgs

    elif effect == "block_influence":
        state.anarchist_influence_blocked = True
        msgs.append("Leaders arrested! Anarchist influence blocked this turn.")
        return True, msgs

    elif effect == "reduce_draw":
        state.anarchist_draw_penalty += 1
        msgs.append("Press suppressed! Anarchist draws fewer cards.")
        return True, msgs

    elif effect == "recapture":
        if not t0 or state.region_owner[t0] != "anarchist":
            return False, ["Target must be anarchist-held"]
        attack = state.garrisons.get(t0, 0) + card["value"] + random.randint(1, 6) + random.randint(1, 6)
        defend = state.revealed_cells[t0] + random.randint(1, 6) + random.randint(1, 6)
        msgs.append(f"Counterattack! Attack: {attack} vs Defense: {defend}")
        if attack > defend:
            state.revealed_cells[t0] = max(0, state.revealed_cells[t0] - 1)
            state.garrisons[t0] = max(state.garrisons[t0], 1)
            state.update_region_control(t0)
            msgs.append(f"Counterattack succeeds in {t0}!")
        else:
            msgs.append("Counterattack failed!")
        return True, msgs

    elif effect == "reduce_unrest":
        if not t0 or state.unrest[t0] <= 0:
            return False, ["No unrest there"]
        state.unrest[t0] = max(0, state.unrest[t0] - card["value"])
        msgs.append(f"Unrest in {t0} reduced to {state.unrest[t0]}!")
        return True, msgs

    elif effect == "gain_food":
        state.govt_food += card["value"]
        msgs.append(f"War Bonds! +{card['value']} food.")
        return True, msgs

    elif effect == "rural_defense":
        if not t0 or state.region_owner[t0] != "govt":
            return False, ["Invalid target"]
        state.unrest[t0] = max(0, state.unrest[t0] - 1)
        if state.garrisons[t0] < MAX_GARRISON:
            state.garrisons[t0] += 1
        msgs.append(f"Church rallies support in {t0}!")
        return True, msgs

    elif effect == "paris_points":
        if state.region_owner["Paris"] != "govt":
            return False, ["Paris must be under government control"]
        state.govt_points += card["value"]
        msgs.append(f"Patriotic Rally! +{card['value']} pts!")
        return True, msgs

    elif effect == "see_hand":
        hand_info = [f"{c['name']} ({c['cost']})" for c in state.anarchist_hand]
        msgs.append(f"Censorship Bureau reveals anarchist hand: {', '.join(hand_info)}")
        return True, msgs

    elif effect == "move_garrisons":
        if not t0 or not t1:
            return False, ["Need source and destination"]
        if state.garrisons[t0] <= 1:
            return False, ["Not enough garrisons in source"]
        if t1 not in REGIONS[t0]["neighbors"]:
            return False, ["Destination must be adjacent"]
        if state.garrisons[t1] >= MAX_GARRISON:
            return False, ["Destination at max garrison"]
        moved = min(card["value"], state.garrisons[t0] - 1, MAX_GARRISON - state.garrisons[t1])
        state.garrisons[t0] -= moved
        state.garrisons[t1] += moved
        msgs.append(f"Moved {moved} garrisons from {t0} to {t1}!")
        return True, msgs

    elif effect == "food_and_garrison":
        state.govt_food += card["value"]
        if t0 and state.region_owner[t0] == "govt" and state.garrisons[t0] < MAX_GARRISON:
            state.garrisons[t0] += 1
        msgs.append(f"Entente Support! +{card['value']} food + garrison.")
        return True, msgs

    elif effect == "reveal_next_cell":
        for r in REGIONS:
            if state.face_down_tokens[r] and state.hidden_cells[r] > 0:
                msgs.append(f"Reward Poster reveals: cell activity in {r}!")
                return True, msgs
        msgs.append("No hidden cells found by informers.")
        return True, msgs

    elif effect == "block_placement":
        if not t0:
            return False, ["Pick a region"]
        state.curfew[t0] = card["value"]
        msgs.append(f"Curfew in {t0} for {card['value']} turns!")
        return True, msgs

    elif effect == "block_solidarity":
        state.anarchist_influence_blocked = True
        msgs.append("Borders closed! Foreign support blocked.")
        return True, msgs

    elif effect == "execute":
        if not t0 or state.revealed_cells[t0] <= 0:
            return False, ["No revealed cells there"]
        state.revealed_cells[t0] -= 1
        state.govt_points += 2
        state.anarchist_points += 1
        state.update_region_control(t0)
        msgs.append(f"Executed! +2 govt pts. But +1 anarchist (martyrdom).")
        return True, msgs

    elif effect == "garrison_all":
        count = 0
        for r in REGIONS:
            if state.region_owner[r] == "govt" and state.garrisons[r] < MAX_GARRISON:
                state.garrisons[r] += 1
                count += 1
        msgs.append(f"Conscription! +1 garrison in {count} regions.")
        return True, msgs

    elif effect == "clear_unrest_wide":
        cleared = 0
        for t in targets[:2]:
            if t and state.unrest[t] > 0:
                state.unrest[t] = max(0, state.unrest[t] - 3)
                msgs.append(f"Unrest in {t} reduced to {state.unrest[t]}!")
                cleared += 1
        return cleared > 0, msgs

    elif effect == "bread_subsidies":
        if not t0:
            return False, ["Pick a region"]
        state.bread_subsidized[t0] = card["value"]
        state.unrest[t0] = max(0, state.unrest[t0] - 1)
        msgs.append(f"Bread subsidized in {t0}! Unrest blocked for {card['value']} turns.")
        return True, msgs

    elif effect == "informant":
        if not t0:
            return False, ["Pick a region"]
        if state.hidden_cells[t0] > 0:
            if state.remove_cell(t0, hidden=True):
                state.govt_points += 1
                state.stats["raids_found"] += 1
                msgs.append(f"Informant found cell in {t0}! +1 pt!")
            else:
                msgs.append(f"Cell escaped the informant in {t0}!")
        else:
            msgs.append(f"Informant found nothing in {t0}.")
        return True, msgs

    elif effect == "martial_law":
        if not t0:
            return False, ["Pick a region"]
        state.martial_law_region = t0
        state.unrest[t0] = max(0, state.unrest[t0] - 3)
        if state.hidden_cells[t0] > 0:
            state.remove_cell(t0, hidden=True)
            state.govt_points += 1
        msgs.append(f"Martial law in {t0}! Unrest cleared, cells removed.")
        return True, msgs

    elif effect == "block_attacks":
        msgs.append("State of Emergency! Anarchist attacks blocked this turn.")
        return True, msgs

    else:
        msgs.append(f"Card effect '{effect}' played.")
        return True, msgs


def get_card_target_info(card, side, state):
    """Return info about what targets a card needs."""
    effect = card["effect"]

    # No target needed
    no_target = [
        "free_point", "draw_cards", "move_food", "martyrdom", "block_movement",
        "increase_upkeep", "increase_skim", "gain_food", "block_influence",
        "reduce_draw", "block_solidarity", "garrison_all", "block_attacks",
        "paris_points", "see_hand", "reveal_next_cell", "paris_commune",
    ]
    if effect in no_target:
        return {"targets_needed": 0, "valid_regions": [], "prompt": ""}

    # Two targets needed
    if effect == "attack_two_regions":
        valid = [r for r in REGIONS if state.garrisons[r] > 0 and state.region_owner[r] == "govt"]
        return {"targets_needed": 2, "valid_regions": valid,
                "prompt": "Pick 2 regions to bomb", "prompt2": "Pick second region"}

    if effect == "comrade_network":
        valid_from = [r for r in REGIONS if state.hidden_cells[r] >= 1]
        return {"targets_needed": 2, "valid_regions": valid_from,
                "prompt": "Move cell FROM", "prompt2": "Move cell TO",
                "two_phase": True}

    if effect == "move_garrisons":
        valid_from = [r for r in REGIONS if state.garrisons[r] > 1]
        return {"targets_needed": 2, "valid_regions": valid_from,
                "prompt": "Move garrisons FROM", "prompt2": "Move garrisons TO",
                "two_phase": True}

    if effect == "clear_unrest_wide":
        valid = [r for r in REGIONS if state.unrest[r] > 0]
        return {"targets_needed": 2, "valid_regions": valid,
                "prompt": "Clear unrest in region 1", "prompt2": "Clear unrest in region 2"}

    # Single target
    prompt = "Pick a target region"
    valid = list(REGIONS.keys())

    if effect == "place_cell":
        valid = [r for r in REGIONS if state.curfew[r] <= 0 and state.martial_law_region != r]
        prompt = f"Place cell{'s' if card['value'] > 1 else ''} in"
        if card["value"] > 1:
            return {"targets_needed": card["value"], "valid_regions": valid, "prompt": prompt}

    elif effect == "steal_food":
        valid = [r for r in REGIONS if state.region_owner[r] == "govt"]
        prompt = "Steal from which region"

    elif effect == "attack_bonus":
        valid = [r for r in REGIONS if state.revealed_cells[r] > 0 and state.region_owner[r] == "govt"]
        prompt = "Attack which region"

    elif effect == "damage_garrison":
        valid = [r for r in REGIONS if state.garrisons[r] > 0 and state.region_owner[r] == "govt"]
        prompt = "Remove garrison from"

    elif effect == "halve_food":
        valid = [r for r in REGIONS if state.region_owner[r] == "govt"]
        prompt = "Sabotage which region"

    elif effect == "paralyze":
        valid = [r for r in REGIONS if state.region_owner[r] == "govt"]
        prompt = "Paralyze which region"

    elif effect == "convert_garrison":
        valid = [r for r in REGIONS if state.garrisons[r] > 0]
        prompt = "Convert garrison in"

    elif effect == "remove_frontline":
        valid = [r for r in REGIONS if REGIONS[r].get("frontline") and state.garrisons[r] > 0]
        prompt = "Remove from frontline"

    elif effect == "activate_cell":
        valid = [r for r in REGIONS if state.hidden_cells[r] > 0]
        prompt = "Activate cell in"

    elif effect == "cell_and_point":
        valid = [r for r in REGIONS if state.curfew[r] <= 0]
        prompt = "Place cell in"

    elif effect == "cell_and_food":
        valid = [r for r in REGIONS if state.curfew[r] <= 0]
        prompt = "Place cell in"

    elif effect == "food_boost":
        valid = [r for r in REGIONS if state.region_owner[r] == "anarchist"]
        if not valid:
            return {"targets_needed": 0, "valid_regions": [], "prompt": ""}
        prompt = "Boost food in"

    elif effect == "protect_cells":
        valid = [r for r in REGIONS if state.hidden_cells[r] > 0]
        prompt = "Protect cells in"

    elif effect == "unrest_boost":
        valid = [r for r in REGIONS if state.hidden_cells[r] + state.revealed_cells[r] > 0]
        prompt = "Boost unrest in"

    elif effect == "insurrection":
        valid = [r for r in REGIONS if state.hidden_cells[r] + state.revealed_cells[r] > 0]
        prompt = "Insurrection in"

    elif effect == "bread_riot":
        valid = [r for r in REGIONS if state.region_owner[r] == "govt"]
        prompt = "Bread riot in"

    elif effect == "remove_strongest":
        valid = [r for r in REGIONS if state.garrisons[r] > 0 and state.region_owner[r] == "govt"]
        prompt = "Assassinate official in"

    # Government cards
    elif effect == "raid_region":
        valid = list(REGIONS.keys())
        prompt = "Raid which region"

    elif effect == "reveal_cells_capped":
        valid = [r for r in REGIONS if state.hidden_cells[r] > 0] if side == "govt" else [r for r in REGIONS if state.face_down_tokens[r]]
        prompt = "Deploy Lois Scelerates in"

    elif effect == "spy_and_remove":
        valid = list(REGIONS.keys())
        prompt = "Send agent to"

    elif effect == "permanent_remove":
        valid = [r for r in REGIONS if state.hidden_cells[r] > 0 or state.revealed_cells[r] > 0]
        prompt = "Deport from"

    elif effect == "add_garrison":
        valid = [r for r in REGIONS if state.region_owner[r] == "govt" and state.garrisons[r] < MAX_GARRISON]
        prompt = "Add garrison to"

    elif effect == "defense_and_remove":
        valid = [r for r in REGIONS if state.hidden_cells[r] > 0 or state.revealed_cells[r] > 0]
        prompt = "Clemenceau targets"

    elif effect == "destroy_all_cells":
        valid = [r for r in REGIONS if state.hidden_cells[r] + state.revealed_cells[r] > 0]
        prompt = "Artillery bombardment in"

    elif effect == "recapture":
        valid = [r for r in REGIONS if state.region_owner[r] == "anarchist"]
        prompt = "Counterattack"

    elif effect == "reduce_unrest":
        valid = [r for r in REGIONS if state.unrest[r] > 0]
        prompt = "Reduce unrest in"

    elif effect == "rural_defense":
        valid = [r for r in REGIONS if state.region_owner[r] == "govt"]
        prompt = "Church support in"

    elif effect == "food_and_garrison":
        valid = [r for r in REGIONS if state.region_owner[r] == "govt" and state.garrisons[r] < MAX_GARRISON]
        prompt = "Add garrison to"

    elif effect == "block_placement":
        valid = list(REGIONS.keys())
        prompt = "Place curfew in"

    elif effect == "execute":
        valid = [r for r in REGIONS if state.revealed_cells[r] > 0]
        prompt = "Execute prisoner in"

    elif effect == "bread_subsidies":
        valid = list(REGIONS.keys())
        prompt = "Subsidize bread in"

    elif effect == "informant":
        valid = list(REGIONS.keys())
        prompt = "Send informant to"

    elif effect == "martial_law":
        valid = list(REGIONS.keys())
        prompt = "Declare martial law in"

    return {"targets_needed": 1, "valid_regions": valid, "prompt": prompt}


# ──────────────────────────────────────────────────────────
# ROUTES
# ──────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("game.html")


@app.route("/api/new_game", methods=["POST"])
def new_game():
    data = request.get_json()
    side = data.get("side", "anarchist")

    state = GameState()
    gid = str(uuid.uuid4())
    session["game_id"] = gid

    g = {
        "state": state,
        "side": side,
        "phase": "placement" if side == "anarchist" else "play",
        "cards_played": 0,
        "bought_this_turn": 0,
        "moved_this_turn": 0,
        "turn_log": [],
        "placement_remaining": 3 if side == "anarchist" else 0,
        "placement_used": [],
    }

    if side == "govt":
        # AI places 3 starting cells
        non_paris = [r for r in REGIONS if r != "Paris"]
        starting = random.sample(non_paris, 3)
        for r in starting:
            state.place_hidden_cell(r)
        g["turn_log"].append("Anarchist AI has placed 3 hidden cells...")
        g["turn_log"].append("(You don't know where they are)")
        # Start the first turn
        g["phase"] = "play"
        state.turn = 1
        state.tick_timers()
        # Govt turn start: collect food, free patrol, unrest, commune, draw
        gross, upkeep, corruption = state.collect_food_govt()
        g["turn_log"].append(f"Food: +{gross} gross, -{upkeep} upkeep, -{corruption} corruption = {state.govt_food}")
        state.free_patrol()
        for line in state.log[-3:]:
            if "PATROL" in line or "Patrol" in line:
                g["turn_log"].append(line.strip())
        state.collect_unrest_effects()
        state.update_commune()
        drawn = state.draw_card("govt")
        if drawn:
            g["turn_log"].append(f"Drew: {drawn['name']}")

    games[gid] = g
    return jsonify(serialize_state(g))


@app.route("/api/place_cell", methods=["POST"])
def place_cell():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400
    if g["phase"] != "placement":
        return jsonify({"error": "Not in placement phase"}), 400

    data = request.get_json()
    region = data.get("region")
    if region not in REGIONS:
        return jsonify({"error": "Invalid region"}), 400
    if region in g["placement_used"]:
        return jsonify({"error": "Already placed a cell there"}), 400

    state = g["state"]
    state.place_hidden_cell(region)
    g["placement_remaining"] -= 1
    g["placement_used"].append(region)
    g["turn_log"].append(f"Placed starting cell in {region}")

    if g["placement_remaining"] <= 0:
        g["phase"] = "play"
        state.turn = 1
        state.tick_timers()
        # Anarchist turn start
        income = state.collect_food_anarchist()
        g["turn_log"].append(f"Turn 1 begins! Food income: +{income} (total: {state.anarchist_food})")
        drawn = state.draw_card("anarchist")
        if drawn:
            g["turn_log"].append(f"Drew: {drawn['name']}")

    return jsonify(serialize_state(g))


@app.route("/api/card_info", methods=["POST"])
def card_info():
    """Get targeting info for a card before playing it."""
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400

    data = request.get_json()
    card_idx = data.get("card_index")
    state = g["state"]
    side = g["side"]

    hand = state.anarchist_hand if side == "anarchist" else state.govt_hand
    if card_idx < 0 or card_idx >= len(hand):
        return jsonify({"error": "Invalid card index"}), 400

    card = hand[card_idx]
    info = get_card_target_info(card, side, state)
    return jsonify(info)


@app.route("/api/play_card", methods=["POST"])
def play_card():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400
    if g["phase"] != "play":
        return jsonify({"error": "Not in play phase"}), 400
    if g["cards_played"] >= 4:
        return jsonify({"error": "Max cards played this turn"}), 400

    data = request.get_json()
    card_idx = data.get("card_index")
    targets = data.get("targets", [])

    state = g["state"]
    side = g["side"]
    hand = state.anarchist_hand if side == "anarchist" else state.govt_hand

    if card_idx < 0 or card_idx >= len(hand):
        return jsonify({"error": "Invalid card index"}), 400

    card = hand[card_idx]
    food = state.anarchist_food if side == "anarchist" else state.govt_food
    cost = card["cost"] + (state.govt_cost_increase if side == "govt" else 0)

    if cost > food:
        return jsonify({"error": f"Not enough food! Need {cost}, have {food}"}), 400

    # Validate targets
    for t in targets:
        if t not in REGIONS:
            return jsonify({"error": f"Invalid region: {t}"}), 400

    success, msgs = execute_card(state, side, card, targets)

    if success:
        if side == "anarchist":
            state.anarchist_food -= card["cost"]
        else:
            state.govt_food -= cost
        hand.remove(card)
        g["cards_played"] += 1
        for m in msgs:
            g["turn_log"].append(m)
            state.log.append(f"  {m}")
    else:
        return jsonify({"error": msgs[0] if msgs else "Card failed"}), 400

    # Check winner
    winner = state.get_winner()

    return jsonify(serialize_state(g))


@app.route("/api/end_turn", methods=["POST"])
def end_turn():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400

    state = g["state"]
    side = g["side"]

    # Trim hand if over 7
    hand = state.anarchist_hand if side == "anarchist" else state.govt_hand
    while len(hand) > 7:
        hand.sort(key=lambda c: c["cost"], reverse=True)
        discarded = hand.pop(0)
        g["turn_log"].append(f"Hand limit: discarded {discarded['name']}")

    g["turn_log"].append("--- End of your turn ---")

    # Run AI opponent's turn — capture every action for the feed
    ai_actions = []
    opponent = "Government" if side == "anarchist" else "Anarchist"

    if side == "anarchist":
        g["turn_log"].append("")
        g["turn_log"].append(f"=== GOVERNMENT AI TURN {state.turn} ===")
        log_before = len(state.log)
        government_ai_turn(state)
        state.ww1_drain()
    else:
        g["turn_log"].append("")
        g["turn_log"].append(f"=== ANARCHIST AI TURN {state.turn} ===")
        log_before = len(state.log)
        anarchist_ai_turn(state)

    # Parse all AI log entries into structured actions
    for line in state.log[log_before:]:
        stripped = line.strip()
        if not stripped:
            continue

        # Classify the action for styling
        action_type = "info"
        if "Played" in stripped:
            action_type = "card"
        elif ">>" in stripped:
            if "captures" in stripped.lower() or "REVOLUTION" in stripped:
                action_type = "capture"
            elif "FOUND" in stripped or "REMOVED" in stripped:
                action_type = "raid_success"
            else:
                action_type = "major"
        elif "PATROL" in stripped or "Patrol" in stripped:
            action_type = "patrol"
        elif "WWI" in stripped:
            action_type = "ww1"
        elif "Drew" in stripped:
            action_type = "draw"
        elif "Food" in stripped or "income" in stripped:
            action_type = "economy"
        elif "Placed" in stripped or "cell" in stripped.lower():
            action_type = "cell"
        elif "COMMUNE" in stripped or "Commune" in stripped:
            action_type = "commune"
        elif "nothing" in stripped.lower() or "escaped" in stripped.lower():
            action_type = "miss"
        elif "skim" in stripped.lower() or "Stole" in stripped:
            action_type = "steal"
        elif "Unrest" in stripped or "unrest" in stripped:
            action_type = "unrest"

        ai_actions.append({"text": stripped, "type": action_type})
        g["turn_log"].append(stripped)

    g["ai_actions"] = ai_actions

    # Check winner after AI turn
    winner = state.get_winner()
    if winner:
        g["phase"] = "game_over"
        return jsonify(serialize_state(g))

    # Start next turn
    state.turn += 1
    state.tick_timers()
    g["cards_played"] = 0
    g["bought_this_turn"] = 0
    g["moved_this_turn"] = 0

    g["turn_log"].append("")
    g["turn_log"].append(f"=== YOUR TURN {state.turn} ===")

    if side == "anarchist":
        income = state.collect_food_anarchist()
        g["turn_log"].append(f"Food income: +{income} (total: {state.anarchist_food})")
        drawn = state.draw_card("anarchist")
        if drawn:
            g["turn_log"].append(f"Drew: {drawn['name']}")
    else:
        gross, upkeep, corruption = state.collect_food_govt()
        g["turn_log"].append(f"Food: +{gross} gross, -{upkeep} upkeep, -{corruption} corruption = {state.govt_food}")
        state.free_patrol()
        for line in state.log[-3:]:
            if "PATROL" in line or "Patrol" in line:
                g["turn_log"].append(line.strip())
        state.collect_unrest_effects()
        for line in state.log[-5:]:
            if "Unrest" in line or "REVOLUTION" in line:
                g["turn_log"].append(line.strip())
        state.update_commune()
        drawn = state.draw_card("govt")
        if drawn:
            g["turn_log"].append(f"Drew: {drawn['name']}")

    if state.turn >= 5:
        g["turn_log"].append("WWI DRAIN active: garrisons sent to the front each turn")

    return jsonify(serialize_state(g))


@app.route("/api/buy_unit", methods=["POST"])
def buy_unit():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400
    if g["phase"] != "play":
        return jsonify({"error": "Not in play phase"}), 400
    if g.get("bought_this_turn", 0) >= 1:
        return jsonify({"error": "Already bought a unit this turn (max 1/turn)"}), 400

    data = request.get_json()
    region = data.get("region")
    if region not in REGIONS:
        return jsonify({"error": "Invalid region"}), 400

    state = g["state"]
    side = g["side"]

    if side == "anarchist":
        ok, msg = state.buy_cell(region)
    else:
        ok, msg = state.buy_garrison(region)

    if not ok:
        return jsonify({"error": msg}), 400

    g["bought_this_turn"] = g.get("bought_this_turn", 0) + 1
    g["turn_log"].append(msg)
    return jsonify(serialize_state(g))


@app.route("/api/move_unit", methods=["POST"])
def move_unit():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400
    if g["phase"] != "play":
        return jsonify({"error": "Not in play phase"}), 400
    if g.get("moved_this_turn", 0) >= 1:
        return jsonify({"error": "Already moved this turn (1 per turn)"}), 400

    data = request.get_json()
    from_r = data.get("from_region")
    to_r = data.get("to_region")
    if from_r not in REGIONS or to_r not in REGIONS:
        return jsonify({"error": "Invalid region"}), 400
    if to_r not in REGIONS[from_r]["neighbors"]:
        return jsonify({"error": "Regions must be adjacent"}), 400

    state = g["state"]
    side = g["side"]

    if side == "anarchist":
        if state.hidden_cells[from_r] < 1:
            return jsonify({"error": "No hidden cells to move"}), 400
        if state.curfew[to_r] > 0 or state.martial_law_region == to_r:
            return jsonify({"error": "Cannot move to that region"}), 400
        total_cells = state.hidden_cells[to_r] + state.revealed_cells[to_r]
        if total_cells >= MAX_CELLS_PER_REGION:
            return jsonify({"error": f"Max {MAX_CELLS_PER_REGION} cells per region"}), 400
        state.hidden_cells[from_r] -= 1
        if state.hidden_cells[from_r] == 0:
            state.face_down_tokens[from_r] = False
        state.place_hidden_cell(to_r)
        msg = f"Moved cell from {from_r} to {to_r}"
    else:
        if state.garrisons[from_r] < 2:
            return jsonify({"error": "Must leave at least 1 garrison behind"}), 400
        if state.garrisons[to_r] >= MAX_GARRISON:
            return jsonify({"error": f"Max {MAX_GARRISON} garrisons"}), 400
        state.garrisons[from_r] -= 1
        state.garrisons[to_r] += 1
        state.update_region_control(from_r)
        state.update_region_control(to_r)
        msg = f"Moved garrison from {from_r} to {to_r}"

    g["moved_this_turn"] = 1
    g["turn_log"].append(msg)
    return jsonify(serialize_state(g))


@app.route("/api/state", methods=["GET"])
def get_state():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400
    return jsonify(serialize_state(g))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
