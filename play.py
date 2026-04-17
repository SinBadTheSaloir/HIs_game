"""
La Propagande par le Fait — Interactive Game
Play as Anarchist or Government against the AI.
"""

import random
import os
import sys

# Import everything from v3
from game_v3 import (
    REGIONS, MAX_GARRISON, ANARCHIST_CARDS, GOVERNMENT_CARDS,
    GameState, anarchist_ai_turn, government_ai_turn, render_map
)


# ──────────────────────────────────────────────────────────
# DISPLAY HELPERS
# ──────────────────────────────────────────────────────────

RED = "\033[91m"
BLUE = "\033[94m"
YELLOW = "\033[93m"
GREEN = "\033[92m"
CYAN = "\033[96m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


def clear():
    os.system('clear' if os.name != 'nt' else 'cls')


def banner(text, color=BOLD):
    print(f"\n{color}{'='*55}")
    print(f"  {text}")
    print(f"{'='*55}{RESET}")


def show_board(state: GameState, player_side: str):
    """Display the board state in the terminal."""
    print(f"\n{BOLD}{'─'*55}")
    print(f"  TURN {state.turn}   |   First to {state.winning_score} pts wins")
    print(f"{'─'*55}{RESET}")

    # Scores
    a_color = GREEN if player_side == "anarchist" else RED
    g_color = GREEN if player_side == "govt" else BLUE
    you_a = " (YOU)" if player_side == "anarchist" else " (AI)"
    you_g = " (YOU)" if player_side == "govt" else " (AI)"
    print(f"  {a_color}ANARCHIST{you_a}: {state.anarchist_points} pts / {state.anarchist_food} food{RESET}")
    print(f"  {g_color}GOVERNMENT{you_g}: {state.govt_points} pts / {state.govt_food} food{RESET}")

    if state.commune_active:
        print(f"  {RED}{BOLD}!! PARIS COMMUNE ACTIVE — held {state.commune_turns_held}/3 turns !!{RESET}")

    print()

    # Regions
    for i, (name, data) in enumerate(REGIONS.items()):
        owner = state.region_owner[name]
        garrison = state.garrisons[name]
        hidden = state.hidden_cells[name]
        revealed = state.revealed_cells[name]
        food = state.get_region_food(name)
        unrest = state.unrest[name]

        # Owner color
        if owner == "anarchist":
            tag = f"{RED}[ANARCH]{RESET}"
        else:
            tag = f"{BLUE}[GOVT]{RESET}"

        # Build info string
        parts = [f"F:{food}"]
        if garrison > 0:
            parts.append(f"G:{garrison}")
        if revealed > 0:
            parts.append(f"{RED}A:{revealed}{RESET}")

        # Hidden cells — only show to the anarchist player
        if player_side == "anarchist" and hidden > 0:
            parts.append(f"{YELLOW}[?x{hidden}]{RESET}")
        elif player_side == "govt" and state.face_down_tokens[name]:
            parts.append(f"{YELLOW}[???]{RESET}")

        if unrest > 0:
            u_color = RED if unrest >= 4 else YELLOW
            parts.append(f"{u_color}U:{unrest}{RESET}")

        # Status effects
        effects = []
        if state.paralyzed[name] > 0:
            effects.append(f"{DIM}PARALYZED{RESET}")
        if state.curfew[name] > 0:
            effects.append(f"{YELLOW}CURFEW{RESET}")
        if state.food_halved[name] > 0:
            effects.append(f"{YELLOW}SABOTAGED{RESET}")
        if state.protected_cells[name] > 0 and player_side == "anarchist":
            effects.append(f"{GREEN}PROTECTED{RESET}")
        if state.bread_subsidized[name] > 0:
            effects.append(f"{CYAN}SUBSIDIZED{RESET}")
        if data.get("frontline"):
            effects.append(f"{RED}FRONTLINE{RESET}")

        info = "  ".join(parts)
        effect_str = f"  [{', '.join(effects)}]" if effects else ""

        print(f"  {i+1}. {BOLD}{name:<12}{RESET} {tag}  {info}{effect_str}")

    print()


def show_hand(hand, side, food):
    """Display cards in hand."""
    print(f"\n{BOLD}  YOUR HAND ({len(hand)} cards)  |  Food: {food}{RESET}")
    print(f"  {'─'*50}")
    for i, card in enumerate(hand):
        affordable = "  " if card["cost"] <= food else f"{RED}!${RESET}"
        print(f"  {affordable} {i+1}. [{card['cost']} food] {BOLD}{card['name']}{RESET}")
        print(f"       {DIM}{card['desc']}{RESET}")
        print(f"       Effect: {card['effect']} (value: {card['value']})")
    print()


def pick_region(prompt="Pick a region (1-8): ", filter_fn=None):
    """Let player pick a region by number."""
    region_list = list(REGIONS.keys())
    valid = []
    for i, r in enumerate(region_list):
        if filter_fn is None or filter_fn(r):
            valid.append((i, r))

    if not valid:
        print(f"  {RED}No valid targets!{RESET}")
        return None

    print(f"  {DIM}Valid targets:{RESET}")
    for i, r in valid:
        print(f"    {i+1}. {r}")

    while True:
        try:
            choice = input(f"  {prompt}").strip()
            if choice.lower() in ('b', 'back', 'cancel'):
                return None
            idx = int(choice) - 1
            if 0 <= idx < len(region_list):
                r = region_list[idx]
                if filter_fn is None or filter_fn(r):
                    return r
                else:
                    print(f"  {RED}Invalid target!{RESET}")
            else:
                print(f"  {RED}Enter 1-8{RESET}")
        except (ValueError, IndexError):
            print(f"  {RED}Enter a number 1-8, or 'b' to go back{RESET}")


# ──────────────────────────────────────────────────────────
# CARD EXECUTION
# ──────────────────────────────────────────────────────────

def execute_anarchist_card(state: GameState, card):
    """Execute an anarchist card with player choosing targets."""
    effect = card["effect"]

    if effect == "place_cell":
        placed = 0
        for _ in range(card["value"]):
            r = pick_region("Place cell in: ",
                filter_fn=lambda r: state.curfew[r] <= 0 and state.martial_law_region != r)
            if r:
                state.place_hidden_cell(r)
                placed += 1
        return placed > 0

    elif effect == "steal_food":
        govt_regions = [r for r in REGIONS if state.region_owner[r] == "govt"]
        if not govt_regions:
            print(f"  {RED}No government regions to steal from!{RESET}")
            return False
        r = pick_region("Steal from: ", filter_fn=lambda r: state.region_owner[r] == "govt")
        if r:
            stolen = min(state.get_region_food(r), max(2, state.govt_food // 8))
            state.anarchist_food += stolen
            state.govt_food = max(0, state.govt_food - stolen)
            state.stats["anarchist_food_stolen"] += stolen
            print(f"  {GREEN}Stole {stolen} food from {r}!{RESET}")
            return True
        return False

    elif effect == "attack_bonus":
        r = pick_region("Attack which region: ",
            filter_fn=lambda r: state.revealed_cells[r] > 0 and state.region_owner[r] == "govt")
        if r:
            attack_str = state.revealed_cells[r] + card["value"] + random.randint(1, 6) + random.randint(1, 6)
            defend_str = state.garrisons[r] + random.randint(1, 6) + random.randint(1, 6)
            print(f"  Attack: {attack_str} vs Defense: {defend_str}")
            if attack_str > defend_str:
                state.garrisons[r] = max(0, state.garrisons[r] - 1)
                state.update_region_control(r)
                print(f"  {GREEN}Attack succeeded! Garrison reduced.{RESET}")
            else:
                state.anarchist_food = max(0, state.anarchist_food - 1)
                print(f"  {RED}Attack failed! Lost 1 food.{RESET}")
            return True
        return False

    elif effect == "damage_garrison":
        r = pick_region("Remove garrison from: ",
            filter_fn=lambda r: state.garrisons[r] > 0 and state.region_owner[r] == "govt")
        if r:
            state.garrisons[r] -= 1
            state.update_region_control(r)
            print(f"  {GREEN}Removed garrison from {r}!{RESET}")
            return True
        return False

    elif effect == "halve_food":
        r = pick_region("Sabotage which region: ",
            filter_fn=lambda r: state.region_owner[r] == "govt")
        if r:
            state.food_halved[r] = card["value"]
            print(f"  {GREEN}Sabotaged {r}! Food halved for {card['value']} turns.{RESET}")
            return True
        return False

    elif effect == "paralyze":
        r = pick_region("Paralyze which region: ",
            filter_fn=lambda r: state.region_owner[r] == "govt")
        if r:
            state.paralyzed[r] = 1
            print(f"  {GREEN}General Strike paralyzes {r}!{RESET}")
            return True
        return False

    elif effect == "convert_garrison":
        r = pick_region("Convert garrison in: ",
            filter_fn=lambda r: state.garrisons[r] > 0)
        if r:
            state.garrisons[r] -= 1
            state.revealed_cells[r] += 1
            state.update_region_control(r)
            print(f"  {GREEN}Garrison in {r} defects to the cause!{RESET}")
            return True
        return False

    elif effect == "remove_frontline":
        targets = [r for r in REGIONS if REGIONS[r].get("frontline") and state.garrisons[r] > 0]
        if not targets:
            print(f"  {RED}No frontline garrisons to remove!{RESET}")
            return False
        r = pick_region("Remove from frontline: ",
            filter_fn=lambda r: REGIONS[r].get("frontline") and state.garrisons[r] > 0)
        if r:
            removed = min(card["value"], state.garrisons[r])
            state.garrisons[r] -= removed
            state.update_region_control(r)
            print(f"  {GREEN}Removed {removed} garrisons from {r}!{RESET}")
            return True
        return False

    elif effect == "activate_cell":
        r = pick_region("Activate cell in: ",
            filter_fn=lambda r: state.hidden_cells[r] > 0)
        if r:
            state.reveal_cell(r)
            print(f"  {GREEN}Cell activated in {r}! Now {state.revealed_cells[r]} active.{RESET}")
            return True
        return False

    elif effect == "free_point":
        state.anarchist_points += 1
        print(f"  {GREEN}Propaganda of the Deed! +1 point ({state.anarchist_points} total){RESET}")
        return True

    elif effect == "cell_and_point":
        r = pick_region("Place cell in: ",
            filter_fn=lambda r: state.curfew[r] <= 0)
        if r:
            state.place_hidden_cell(r)
            state.anarchist_points += 1
            print(f"  {GREEN}Cell placed + 1 point!{RESET}")
            return True
        return False

    elif effect == "draw_cards":
        for _ in range(card["value"]):
            state.draw_card("anarchist")
        print(f"  {GREEN}Drew {card['value']} cards!{RESET}")
        return True

    elif effect == "cell_and_food":
        r = pick_region("Place cell in: ",
            filter_fn=lambda r: state.curfew[r] <= 0)
        if r:
            state.place_hidden_cell(r)
            state.anarchist_food += card["value"]
            print(f"  {GREEN}Cell placed + {card['value']} food!{RESET}")
            return True
        return False

    elif effect == "move_food":
        state.anarchist_food += 2
        print(f"  {GREEN}Mutual Aid! +2 food from cooperative networks.{RESET}")
        return True

    elif effect == "food_boost":
        r = pick_region("Boost food in: ",
            filter_fn=lambda r: state.region_owner[r] == "anarchist")
        if r:
            state.region_food_boost[r] = state.region_food_boost.get(r, 0) + card["value"]
            print(f"  {GREEN}Union Hall in {r}! Food boosted.{RESET}")
            return True
        # If no anarchist regions, just give food
        state.anarchist_food += 2
        print(f"  {GREEN}Union Hall gives +2 food (no regions to boost).{RESET}")
        return True

    elif effect == "protect_cells":
        r = pick_region("Protect cells in: ",
            filter_fn=lambda r: state.hidden_cells[r] > 0)
        if r:
            state.protected_cells[r] = card["value"]
            print(f"  {GREEN}Cells in {r} protected for {card['value']} turns!{RESET}")
            return True
        return False

    elif effect == "unrest_boost":
        r = pick_region("Boost unrest in: ",
            filter_fn=lambda r: state.hidden_cells[r] + state.revealed_cells[r] > 0)
        if r:
            state.unrest[r] = min(6, state.unrest[r] + 1)
            print(f"  {GREEN}Unrest in {r} now {state.unrest[r]}!{RESET}")
            return True
        return False

    elif effect == "increase_upkeep":
        total_g = sum(state.garrisons[r] for r in REGIONS)
        state.extra_upkeep = card["value"] * total_g // 3
        print(f"  {GREEN}War Weariness! Govt upkeep increased by {state.extra_upkeep}.{RESET}")
        return True

    elif effect == "increase_skim":
        state.skim_per_cell = min(3, state.skim_per_cell + card["value"])
        print(f"  {GREEN}Worker Sympathy! Skim now {state.skim_per_cell} food/cell.{RESET}")
        return True

    elif effect == "martyrdom":
        state.anarchist_points += card["value"]
        print(f"  {GREEN}Martyrdom inspires! +{card['value']} points.{RESET}")
        return True

    elif effect == "block_movement":
        state.govt_movement_blocked = True
        print(f"  {GREEN}Railway Sabotage! Government can't move garrisons this turn.{RESET}")
        return True

    elif effect == "insurrection":
        r = pick_region("Insurrection in: ",
            filter_fn=lambda r: state.hidden_cells[r] + state.revealed_cells[r] > 0)
        if r:
            # Reveal all hidden cells
            while state.hidden_cells[r] > 0:
                state.reveal_cell(r)
            # Big attack
            attack = state.revealed_cells[r] + card["value"] + random.randint(1, 6) + random.randint(1, 6)
            defend = state.garrisons[r] + random.randint(1, 6) + random.randint(1, 6)
            print(f"  INSURRECTION! Attack: {attack} vs Defense: {defend}")
            if attack > defend:
                state.garrisons[r] = 0
                state.update_region_control(r)
                print(f"  {GREEN}INSURRECTION SUCCEEDS in {r}!{RESET}")
            else:
                state.revealed_cells[r] = max(0, state.revealed_cells[r] - 2)
                print(f"  {RED}Insurrection crushed! Lost 2 cells.{RESET}")
            return True
        return False

    elif effect == "bread_riot":
        r = pick_region("Bread riot in: ",
            filter_fn=lambda r: state.region_owner[r] == "govt")
        if r:
            stolen = min(card["value"], state.get_region_food(r))
            state.anarchist_food += stolen
            state.govt_food = max(0, state.govt_food - stolen)
            state.unrest[r] = min(6, state.unrest[r] + 1)
            print(f"  {GREEN}Bread Riot in {r}! Stole {stolen} food, +1 unrest.{RESET}")
            return True
        return False

    elif effect == "comrade_network":
        print(f"  Move a hidden cell from one region to another.")
        source = pick_region("Move FROM: ",
            filter_fn=lambda r: state.hidden_cells[r] >= 1)
        if source:
            state.hidden_cells[source] -= 1
            if state.hidden_cells[source] == 0:
                state.face_down_tokens[source] = False
            dest = pick_region("Move TO: ",
                filter_fn=lambda r: state.curfew[r] <= 0 and r != source)
            if dest:
                state.place_hidden_cell(dest)
                print(f"  {GREEN}Cell moved from {source} to {dest}!{RESET}")
                return True
            else:
                # Put it back
                state.hidden_cells[source] += 1
                state.face_down_tokens[source] = True
        return False

    elif effect == "paris_commune":
        if state.hidden_cells["Paris"] + state.revealed_cells["Paris"] < 1:
            print(f"  {RED}Need at least 1 cell in Paris to declare the Commune!{RESET}")
            return False
        while state.hidden_cells["Paris"] > 0:
            state.reveal_cell("Paris")
        state.revealed_cells["Paris"] += 2
        state.commune_active = True
        state.commune_turns_held = 0
        state.anarchist_points += 3
        state.stats["commune_declared"] = True
        print(f"  {RED}{BOLD}!! PARIS COMMUNE DECLARED !!{RESET}")
        print(f"  All cells revealed + 2 bonus fighters. +3 pts!")
        print(f"  Hold Paris for 3 turns for +5 bonus points!")
        state.update_region_control("Paris")
        return True

    elif effect == "remove_strongest":
        r = pick_region("Assassinate official in: ",
            filter_fn=lambda r: state.garrisons[r] > 0 and state.region_owner[r] == "govt")
        if r:
            state.garrisons[r] = max(0, state.garrisons[r] - 1)
            state.anarchist_points += 1
            state.update_region_control(r)
            print(f"  {GREEN}Official assassinated in {r}! -1 garrison, +1 pt.{RESET}")
            return True
        return False

    elif effect == "attack_two_regions":
        print(f"  Attack two regions (damage garrison in each):")
        for i in range(2):
            r = pick_region(f"Target {i+1}: ",
                filter_fn=lambda r: state.garrisons[r] > 0 and state.region_owner[r] == "govt")
            if r:
                state.garrisons[r] = max(0, state.garrisons[r] - 1)
                state.update_region_control(r)
                print(f"  {GREEN}Bomb damages {r}!{RESET}")
        return True

    else:
        print(f"  {YELLOW}Card effect '{effect}' played.{RESET}")
        return True


def execute_govt_card(state: GameState, card):
    """Execute a government card with player choosing targets."""
    effect = card["effect"]

    if effect == "raid_region":
        r = pick_region("Raid which region: ")
        if r:
            print(f"  Raiding {r}...")
            if state.hidden_cells[r] > 0:
                if state.remove_cell(r, hidden=True):
                    state.govt_points += 2
                    state.stats["raids_found"] += 1
                    print(f"  {GREEN}FOUND AND REMOVED a cell! +2 pts!{RESET}")
                else:
                    state.stats["raids_empty"] += 1
                    print(f"  {YELLOW}Cell escaped! (forged documents){RESET}")
            else:
                state.stats["raids_empty"] += 1
                print(f"  {RED}Found nothing! Wasted food.{RESET}")
            return True
        return False

    elif effect == "reveal_cells_capped":
        r = pick_region("Deploy Lois Scelerates in: ",
            filter_fn=lambda r: state.hidden_cells[r] > 0)
        if r:
            removed = min(card["value"], state.hidden_cells[r])
            state.hidden_cells[r] -= removed
            if state.hidden_cells[r] == 0:
                state.face_down_tokens[r] = False
            state.govt_points += removed * 2
            state.stats["cells_destroyed"] += removed
            print(f"  {GREEN}Removed {removed} cells in {r}! +{removed*2} pts!{RESET}")
            return True
        return False

    elif effect == "spy_and_remove":
        r = pick_region("Send agent to: ")
        if r:
            if state.hidden_cells[r] > 0:
                state.remove_cell(r, hidden=True)
                state.govt_points += 2
                print(f"  {GREEN}Agent found a cell in {r}! +2 pts!{RESET}")
            else:
                print(f"  {RED}Agent found nothing in {r}.{RESET}")
            return True
        return False

    elif effect == "permanent_remove":
        r = pick_region("Deport from: ",
            filter_fn=lambda r: state.hidden_cells[r] > 0 or state.revealed_cells[r] > 0)
        if r:
            if state.revealed_cells[r] > 0:
                state.revealed_cells[r] -= 1
                state.stats["cells_destroyed"] += 1
                state.update_region_control(r)
                print(f"  {GREEN}Deported revealed anarchist from {r}!{RESET}")
            elif state.hidden_cells[r] > 0:
                state.remove_cell(r, hidden=True)
                print(f"  {GREEN}Deported hidden anarchist from {r}!{RESET}")
            return True
        return False

    elif effect == "add_garrison":
        r = pick_region("Add garrison to: ",
            filter_fn=lambda r: state.region_owner[r] == "govt" and state.garrisons[r] < MAX_GARRISON)
        if r:
            added = min(card["value"], MAX_GARRISON - state.garrisons[r])
            state.garrisons[r] += added
            state.update_region_control(r)
            print(f"  {GREEN}+{added} garrisons in {r}!{RESET}")
            return True
        return False

    elif effect == "defense_and_remove":
        r = pick_region("Clemenceau targets: ",
            filter_fn=lambda r: state.hidden_cells[r] > 0 or state.revealed_cells[r] > 0)
        if r:
            if state.garrisons[r] < MAX_GARRISON:
                state.garrisons[r] = min(MAX_GARRISON, state.garrisons[r] + 2)
            if state.hidden_cells[r] > 0:
                state.remove_cell(r, hidden=True)
            elif state.revealed_cells[r] > 0:
                state.revealed_cells[r] -= 1
                state.stats["cells_destroyed"] += 1
            state.update_region_control(r)
            print(f"  {GREEN}Clemenceau crushes resistance in {r}!{RESET}")
            return True
        return False

    elif effect == "destroy_all_cells":
        r = pick_region("Artillery bombardment in: ",
            filter_fn=lambda r: state.hidden_cells[r] + state.revealed_cells[r] > 0)
        if r:
            total = state.hidden_cells[r] + state.revealed_cells[r]
            state.hidden_cells[r] = 0
            state.revealed_cells[r] = 0
            state.face_down_tokens[r] = False
            state.stats["cells_destroyed"] += total
            state.govt_points += total * 2
            state.update_region_control(r)
            print(f"  {GREEN}Destroyed all {total} cells in {r}! +{total*2} pts!{RESET}")
            return True
        return False

    elif effect == "block_influence":
        state.anarchist_influence_blocked = True
        print(f"  {GREEN}Leaders arrested! Anarchist influence blocked this turn.{RESET}")
        return True

    elif effect == "reduce_draw":
        state.anarchist_draw_penalty += 1
        print(f"  {GREEN}Press suppressed! Anarchist draws fewer cards.{RESET}")
        return True

    elif effect == "recapture":
        r = pick_region("Counterattack: ",
            filter_fn=lambda r: state.region_owner[r] == "anarchist")
        if r:
            attack = state.garrisons.get(r, 0) + card["value"] + random.randint(1, 6) + random.randint(1, 6)
            defend = state.revealed_cells[r] + random.randint(1, 6) + random.randint(1, 6)
            print(f"  Attack: {attack} vs Defense: {defend}")
            if attack > defend:
                state.revealed_cells[r] = max(0, state.revealed_cells[r] - 1)
                state.garrisons[r] = max(state.garrisons[r], 1)
                state.update_region_control(r)
                print(f"  {GREEN}Counterattack succeeds!{RESET}")
            else:
                print(f"  {RED}Counterattack failed!{RESET}")
            return True
        return False

    elif effect == "reduce_unrest":
        r = pick_region("Reduce unrest in: ",
            filter_fn=lambda r: state.unrest[r] > 0)
        if r:
            state.unrest[r] = max(0, state.unrest[r] - card["value"])
            print(f"  {GREEN}Unrest in {r} reduced to {state.unrest[r]}!{RESET}")
            return True
        return False

    elif effect == "gain_food":
        state.govt_food += card["value"]
        print(f"  {GREEN}War Bonds! +{card['value']} food.{RESET}")
        return True

    elif effect == "rural_defense":
        r = pick_region("Church support in: ",
            filter_fn=lambda r: state.region_owner[r] == "govt")
        if r:
            state.unrest[r] = max(0, state.unrest[r] - 1)
            if state.garrisons[r] < MAX_GARRISON:
                state.garrisons[r] += 1
            print(f"  {GREEN}Church rallies support in {r}!{RESET}")
            return True
        return False

    elif effect == "paris_points":
        if state.region_owner["Paris"] == "govt":
            state.govt_points += card["value"]
            print(f"  {GREEN}Patriotic Rally! +{card['value']} pts!{RESET}")
            return True
        print(f"  {RED}Paris must be under government control!{RESET}")
        return False

    elif effect == "see_hand":
        print(f"  {GREEN}Censorship Bureau reveals anarchist hand:{RESET}")
        for c in state.anarchist_hand:
            print(f"    - {c['name']} ({c['cost']} food) [{c['effect']}]")
        return True

    elif effect == "move_garrisons":
        print(f"  Move garrisons between connected regions:")
        source = pick_region("Move FROM: ",
            filter_fn=lambda r: state.garrisons[r] > 1)
        if source:
            dest = pick_region("Move TO: ",
                filter_fn=lambda r: r in REGIONS[source]["neighbors"] and
                                    state.garrisons[r] < MAX_GARRISON)
            if dest:
                moved = min(card["value"], state.garrisons[source] - 1,
                           MAX_GARRISON - state.garrisons[dest])
                state.garrisons[source] -= moved
                state.garrisons[dest] += moved
                print(f"  {GREEN}Moved {moved} garrisons from {source} to {dest}!{RESET}")
                return True
        return False

    elif effect == "food_and_garrison":
        state.govt_food += card["value"]
        r = pick_region("Add garrison to: ",
            filter_fn=lambda r: state.region_owner[r] == "govt" and state.garrisons[r] < MAX_GARRISON)
        if r:
            state.garrisons[r] += 1
        print(f"  {GREEN}Entente Support! +{card['value']} food + garrison.{RESET}")
        return True

    elif effect == "reveal_next_cell":
        # Reveal if any face-down token
        for r in REGIONS:
            if state.face_down_tokens[r] and state.hidden_cells[r] > 0:
                print(f"  {GREEN}Reward Poster reveals: cell in {r}!{RESET}")
                return True
        print(f"  {YELLOW}No hidden cells found by informers.{RESET}")
        return True

    elif effect == "block_placement":
        r = pick_region("Place curfew in: ")
        if r:
            state.curfew[r] = card["value"]
            print(f"  {GREEN}Curfew in {r} for {card['value']} turns!{RESET}")
            return True
        return False

    elif effect == "block_solidarity":
        state.anarchist_influence_blocked = True
        print(f"  {GREEN}Borders closed! Foreign support blocked.{RESET}")
        return True

    elif effect == "execute":
        r = pick_region("Execute prisoner in: ",
            filter_fn=lambda r: state.revealed_cells[r] > 0)
        if r:
            state.revealed_cells[r] -= 1
            state.govt_points += 2
            state.anarchist_points += 1  # Martyrdom
            state.update_region_control(r)
            print(f"  {GREEN}Executed! +2 govt pts.{RESET} {RED}But +1 anarchist (martyrdom).{RESET}")
            return True
        return False

    elif effect == "garrison_all":
        count = 0
        for r in REGIONS:
            if state.region_owner[r] == "govt" and state.garrisons[r] < MAX_GARRISON:
                state.garrisons[r] += 1
                count += 1
        print(f"  {GREEN}Conscription! +1 garrison in {count} regions.{RESET}")
        return True

    elif effect == "clear_unrest_wide":
        print(f"  Clear unrest in 2 regions:")
        for i in range(2):
            r = pick_region(f"Region {i+1}: ",
                filter_fn=lambda r: state.unrest[r] > 0)
            if r:
                state.unrest[r] = max(0, state.unrest[r] - 3)
                print(f"  {GREEN}Unrest in {r} reduced to {state.unrest[r]}!{RESET}")
        return True

    elif effect == "bread_subsidies":
        r = pick_region("Subsidize bread in: ",
            filter_fn=lambda r: state.unrest[r] > 0 or True)
        if r:
            state.bread_subsidized[r] = card["value"]
            state.unrest[r] = max(0, state.unrest[r] - 1)
            print(f"  {GREEN}Bread subsidized in {r}! Unrest blocked for {card['value']} turns.{RESET}")
            return True
        return False

    elif effect == "informant":
        r = pick_region("Send informant to: ")
        if r:
            if state.hidden_cells[r] > 0:
                if state.remove_cell(r, hidden=True):
                    state.govt_points += 1
                    state.stats["raids_found"] += 1
                    print(f"  {GREEN}Informant found cell in {r}! +1 pt!{RESET}")
                else:
                    print(f"  {YELLOW}Cell escaped the informant!{RESET}")
            else:
                print(f"  {RED}Informant found nothing in {r}.{RESET}")
            return True
        return False

    elif effect == "martial_law":
        r = pick_region("Declare martial law in: ")
        if r:
            state.martial_law_region = r
            state.unrest[r] = max(0, state.unrest[r] - 3)
            if state.hidden_cells[r] > 0:
                state.remove_cell(r, hidden=True)
                state.govt_points += 1
            print(f"  {GREEN}Martial law in {r}! Unrest cleared, cells removed.{RESET}")
            return True
        return False

    elif effect == "block_attacks":
        print(f"  {GREEN}State of Emergency! Anarchist attacks blocked this turn.{RESET}")
        return True

    else:
        print(f"  {YELLOW}Card effect '{effect}' played.{RESET}")
        return True


# ──────────────────────────────────────────────────────────
# HUMAN PLAYER TURN
# ──────────────────────────────────────────────────────────

def human_turn(state: GameState, side: str):
    """Handle a human player's turn."""
    if side == "anarchist":
        income = state.collect_food_anarchist()
        banner(f"YOUR TURN (Anarchist) — Turn {state.turn}", GREEN)
        print(f"  Food income: +{income} (total: {state.anarchist_food})")
        drawn = state.draw_card("anarchist")
        if drawn:
            print(f"  Drew: {BOLD}{drawn['name']}{RESET}")
        hand = state.anarchist_hand
        food = state.anarchist_food
    else:
        gross, upkeep, corruption = state.collect_food_govt()
        banner(f"YOUR TURN (Government) — Turn {state.turn}", BLUE)
        print(f"  Food: +{gross} gross, -{upkeep} upkeep, -{corruption} corruption = {state.govt_food}")

        # Free patrol
        state.free_patrol()
        for line in state.log[-3:]:
            if "PATROL" in line or "Patrol" in line:
                print(f"  {line.strip()}")

        state.collect_unrest_effects()
        for line in state.log[-5:]:
            if "Unrest" in line or "REVOLUTION" in line:
                print(f"  {line.strip()}")

        state.update_commune()

        drawn = state.draw_card("govt")
        if drawn:
            print(f"  Drew: {BOLD}{drawn['name']}{RESET}")
        hand = state.govt_hand
        food = state.govt_food

    cards_played = 0
    max_cards = 4

    while cards_played < max_cards:
        show_board(state, side)
        show_hand(hand, side, state.anarchist_food if side == "anarchist" else state.govt_food)

        current_food = state.anarchist_food if side == "anarchist" else state.govt_food
        print(f"  Cards played: {cards_played}/{max_cards}  |  Food: {current_food}")
        print(f"  {DIM}Enter card # to play, 'd' to done, 'q' to quit{RESET}")

        choice = input(f"  > ").strip().lower()

        if choice in ('d', 'done', ''):
            break
        if choice in ('q', 'quit'):
            print("Thanks for playing!")
            sys.exit(0)

        try:
            idx = int(choice) - 1
            if 0 <= idx < len(hand):
                card = hand[idx]
                current_food = state.anarchist_food if side == "anarchist" else state.govt_food
                cost = card["cost"] + (state.govt_cost_increase if side == "govt" else 0)

                if cost > current_food:
                    print(f"  {RED}Not enough food! Need {cost}, have {current_food}.{RESET}")
                    continue

                print(f"\n  Playing: {BOLD}{card['name']}{RESET} (cost: {cost})")

                if side == "anarchist":
                    success = execute_anarchist_card(state, card)
                else:
                    success = execute_govt_card(state, card)

                if success:
                    if side == "anarchist":
                        state.anarchist_food -= card["cost"]
                    else:
                        state.govt_food -= cost
                    hand.remove(card)
                    cards_played += 1
                else:
                    print(f"  {YELLOW}Card not played — action cancelled.{RESET}")
            else:
                print(f"  {RED}Invalid card number.{RESET}")
        except ValueError:
            print(f"  {RED}Enter a number, 'd' for done, or 'q' to quit.{RESET}")

    # Trim hand
    while len(hand) > 7:
        print(f"\n  {YELLOW}Hand limit is 7 — discard a card:{RESET}")
        show_hand(hand, side, 0)
        try:
            idx = int(input("  Discard #: ").strip()) - 1
            if 0 <= idx < len(hand):
                discarded = hand.pop(idx)
                print(f"  Discarded: {discarded['name']}")
        except (ValueError, IndexError):
            hand.sort(key=lambda c: c["cost"], reverse=True)
            discarded = hand.pop(0)
            print(f"  Auto-discarded: {discarded['name']}")


# ──────────────────────────────────────────────────────────
# MAIN GAME LOOP
# ──────────────────────────────────────────────────────────

def play():
    clear()
    banner("LA PROPAGANDE PAR LE FAIT", RED)
    print(f"""
  An asymmetric board game of French anarchism vs the state.
  First to {BOLD}20 points{RESET} wins.

  {RED}ANARCHIST{RESET}: Hidden cells, sabotage, propaganda, revolution.
  {BLUE}GOVERNMENT{RESET}: Garrisons, raids, order, suppression.
    """)

    # Pick side
    while True:
        choice = input(f"  Play as ({RED}a{RESET})narchist or ({BLUE}g{RESET})overnment? ").strip().lower()
        if choice in ('a', 'anarchist'):
            player_side = "anarchist"
            break
        elif choice in ('g', 'govt', 'government'):
            player_side = "govt"
            break
        print(f"  Enter 'a' or 'g'")

    print(f"\n  You are the {BOLD}{'ANARCHIST' if player_side == 'anarchist' else 'GOVERNMENT'}{RESET}!")

    state = GameState()

    # Initial cell placement
    if player_side == "anarchist":
        print(f"\n  Place 3 hidden cells to start:")
        show_board(state, player_side)
        placed = 0
        while placed < 3:
            r = pick_region(f"  Cell {placed+1}/3 — place in: ")
            if r and state.hidden_cells[r] == 0:
                state.place_hidden_cell(r)
                placed += 1
            elif r:
                print(f"  {RED}Already placed a cell there! Pick another region.{RESET}")
    else:
        # AI places starting cells
        non_paris = [r for r in REGIONS if r != "Paris"]
        starting = random.sample(non_paris, 3)
        for r in starting:
            state.place_hidden_cell(r)
        print(f"\n  {RED}Anarchist AI has placed 3 hidden cells...{RESET}")
        print(f"  {DIM}(You don't know where they are){RESET}")

    render_map(state)

    # Game loop
    for turn in range(1, 26):
        state.turn = turn
        state.tick_timers()

        # Anarchist turn
        if player_side == "anarchist":
            human_turn(state, "anarchist")
        else:
            print(f"\n{DIM}  Anarchist AI is playing...{RESET}")
            anarchist_ai_turn(state)
            # Show relevant log entries
            for line in state.log[-10:]:
                if any(kw in line for kw in ["Played", ">>", "Placed", "Drew", "income", "Stole", "COMMUNE"]):
                    print(f"  {RED}{line.strip()}{RESET}")

        winner = state.get_winner()
        if winner:
            break

        # Government turn
        if player_side == "govt":
            human_turn(state, "govt")
        else:
            print(f"\n{DIM}  Government AI is playing...{RESET}")
            government_ai_turn(state)
            state.ww1_drain()
            for line in state.log[-10:]:
                if any(kw in line for kw in ["Played", ">>", "PATROL", "Patrol", "WWI", "Drew",
                                              "Stability", "Unrest", "REVOLUTION"]):
                    print(f"  {BLUE}{line.strip()}{RESET}")

        render_map(state)

        winner = state.get_winner()
        if winner:
            break

        input(f"\n  {DIM}Press Enter for next turn...{RESET}")

    # Game over
    if not winner:
        winner = "anarchist" if state.anarchist_points > state.govt_points else "govt"

    clear()
    show_board(state, player_side)

    if winner == player_side:
        banner("YOU WIN!", GREEN)
    else:
        banner("YOU LOSE!", RED)

    print(f"\n  Final: Anarchist {state.anarchist_points} pts vs Government {state.govt_points} pts")
    print(f"\n  STATS:")
    print(f"  Cells placed: {state.stats['cells_placed']}")
    print(f"  Cells destroyed: {state.stats['cells_destroyed']}")
    print(f"  Food stolen: {state.stats['anarchist_food_stolen']}")
    print(f"  Raids found: {state.stats['raids_found']}")
    print(f"  Paris Commune: {'Yes!' if state.stats['commune_declared'] else 'No'}")
    print(f"\n  Maps saved to anarchy_game/v3_turn_XX.png\n")


if __name__ == "__main__":
    play()
