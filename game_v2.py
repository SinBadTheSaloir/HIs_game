"""
La Propagande par le Fait — Board Game Simulator v2
BALANCE CHANGES:
  1. Percentage-based food stealing (anarchist skims from govt regions)
  2. Government garrison upkeep (costs food to maintain troops)
  3. Unrest mechanic (hidden cells generate unrest, drains govt food)
  4. Lois Scelerates nerfed (max 3 cells removed)
  5. Anarchist gets food from EVERY region with a cell (skimming workers)
  6. Smarter AI for both sides
  7. Propaganda momentum — consecutive anarchist actions snowball
  8. Government corruption — the bigger the treasury, the more waste
"""

import random
import os
import math

# ──────────────────────────────────────────────────────────
# REGIONS
# ──────────────────────────────────────────────────────────

REGIONS = {
    "Paris":      {"food": 5, "x": 0.48, "y": 0.62, "neighbors": ["Lille", "Nantes", "Lyon", "Bordeaux"]},
    "Lyon":       {"food": 4, "x": 0.55, "y": 0.38, "neighbors": ["Paris", "Marseille", "Strasbourg", "Toulouse"]},
    "Marseille":  {"food": 3, "x": 0.55, "y": 0.18, "neighbors": ["Lyon", "Toulouse"]},
    "Bordeaux":   {"food": 3, "x": 0.25, "y": 0.30, "neighbors": ["Paris", "Nantes", "Toulouse"]},
    "Lille":      {"food": 4, "x": 0.50, "y": 0.82, "neighbors": ["Paris", "Strasbourg"], "frontline": True},
    "Toulouse":   {"food": 2, "x": 0.38, "y": 0.18, "neighbors": ["Bordeaux", "Marseille", "Lyon"]},
    "Nantes":     {"food": 2, "x": 0.18, "y": 0.55, "neighbors": ["Paris", "Bordeaux"]},
    "Strasbourg": {"food": 3, "x": 0.78, "y": 0.65, "neighbors": ["Lille", "Lyon"], "frontline": True},
}

# ──────────────────────────────────────────────────────────
# CARDS
# ──────────────────────────────────────────────────────────

ANARCHIST_CARDS = [
    # Attack cards
    {"name": "Ravachol's Dynamite",       "type": "attack",    "cost": 2, "effect": "attack_bonus",       "value": 3, "desc": "Bombed judges' homes, 1892"},
    {"name": "Vaillant's Nail Bomb",      "type": "attack",    "cost": 2, "effect": "damage_garrison",    "value": 1, "desc": "Bomb in Chamber of Deputies, 1893"},
    {"name": "Assassinate an Official",   "type": "attack",    "cost": 3, "effect": "remove_strongest",   "value": 1, "desc": "Caserio killed President Carnot, 1894"},
    {"name": "Emile Henry's Cafe Bomb",   "type": "attack",    "cost": 2, "effect": "attack_two_regions", "value": 1, "desc": "Targeted bourgeois civilians, 1894"},
    {"name": "Bonnot Gang Raid",          "type": "attack",    "cost": 1, "effect": "steal_percent",      "value": 20, "desc": "First motorized bank robbery, 1911"},
    {"name": "Factory Sabotage",          "type": "attack",    "cost": 2, "effect": "halve_food",         "value": 2, "desc": "Syndicalist slowdowns, Pouget's doctrine"},
    {"name": "General Strike",            "type": "attack",    "cost": 4, "effect": "paralyze",           "value": 1, "desc": "CGT shut down cities, 1906"},
    {"name": "Trench Mutiny",             "type": "attack",    "cost": 4, "effect": "convert_garrison",   "value": 1, "desc": "40,000 soldiers refused orders, 1917"},
    {"name": "Desertion Pamphlets",       "type": "attack",    "cost": 2, "effect": "remove_frontline",   "value": 2, "desc": "'Why die for the bosses?'"},
    {"name": "Railway Sabotage",          "type": "attack",    "cost": 3, "effect": "block_movement",     "value": 1, "desc": "Cut supply lines during strikes"},
    {"name": "Place a Cell",              "type": "attack",    "cost": 1, "effect": "place_cell",         "value": 1, "desc": "Autonomous affinity groups spread"},
    {"name": "Place Two Cells",           "type": "attack",    "cost": 3, "effect": "place_cell",         "value": 2, "desc": "Network expansion across France"},
    {"name": "Activate Sleeper Cell",     "type": "attack",    "cost": 2, "effect": "activate_cell",      "value": 2, "desc": "Hidden cells strike when ready"},
    {"name": "Insurrection",             "type": "attack",    "cost": 5, "effect": "insurrection",       "value": 4, "desc": "All or nothing — echoes the Commune"},
    {"name": "Propaganda of the Deed",    "type": "attack",    "cost": 1, "effect": "free_point",         "value": 1, "desc": "The act itself is the message"},
    {"name": "Tax the Rich",             "type": "attack",    "cost": 2, "effect": "steal_percent",      "value": 15, "desc": "Expropriation of bourgeois wealth"},
    {"name": "Forge Documents",          "type": "attack",    "cost": 1, "effect": "protect_cells",      "value": 2, "desc": "False papers — cells harder to find"},
    # Influence cards
    {"name": "Mutual Aid",                "type": "influence", "cost": 1, "effect": "move_food",          "value": 0, "desc": "Kropotkin's cooperative networks"},
    {"name": "Union Hall",                "type": "influence", "cost": 2, "effect": "food_boost",         "value": 1, "desc": "Bourses du Travail, worker exchanges"},
    {"name": "Underground Press",         "type": "influence", "cost": 1, "effect": "draw_cards",         "value": 2, "desc": "Le Pere Peinard, Le Libertaire"},
    {"name": "Louise Michel Speaks",      "type": "influence", "cost": 2, "effect": "cell_and_point",     "value": 1, "desc": "The Red Virgin rallied thousands"},
    {"name": "Free School",               "type": "influence", "cost": 2, "effect": "unrest_boost",       "value": 1, "desc": "Ferrer's Escuela Moderna model"},
    {"name": "International Solidarity",  "type": "influence", "cost": 3, "effect": "cell_and_food",      "value": 3, "desc": "Global anarchist networks"},
    {"name": "Illegalism",                "type": "influence", "cost": 0, "effect": "steal_percent",      "value": 10, "desc": "Theft as political reclamation"},
    {"name": "War Weariness",             "type": "influence", "cost": 2, "effect": "increase_upkeep",    "value": 2, "desc": "By 1917 France was exhausted"},
    {"name": "Martyrdom",                 "type": "influence", "cost": 0, "effect": "martyrdom",          "value": 2, "desc": "Every execution inspired the next"},
    {"name": "Worker Sympathy",           "type": "influence", "cost": 1, "effect": "increase_skim",      "value": 5, "desc": "Workers secretly divert resources"},
]

GOVERNMENT_CARDS = [
    # Attack cards
    {"name": "Police Raid",               "type": "attack",    "cost": 2, "effect": "raid_region",        "value": 1, "desc": "Surete rounded up suspects"},
    {"name": "Lois Scelerates",           "type": "attack",    "cost": 4, "effect": "reveal_cells_capped","value": 3, "desc": "Villainous Laws, 1893 (max 3 cells)"},
    {"name": "Agent Provocateur",         "type": "attack",    "cost": 3, "effect": "spy_and_remove",     "value": 1, "desc": "Surete infiltrated anarchist groups"},
    {"name": "Deportation",               "type": "attack",    "cost": 3, "effect": "permanent_remove",   "value": 1, "desc": "Devil's Island penal colony"},
    {"name": "Military Garrison",         "type": "attack",    "cost": 3, "effect": "add_garrison",       "value": 2, "desc": "Army deployed to break strikes"},
    {"name": "Clemenceau's Iron Fist",    "type": "attack",    "cost": 5, "effect": "defense_and_remove", "value": 4, "desc": "France's top cop crushed strikes"},
    {"name": "Artillery Bombardment",     "type": "attack",    "cost": 5, "effect": "destroy_all_cells",  "value": 1, "desc": "Bloody Week killed 20,000, 1871"},
    {"name": "Arrest the Leaders",        "type": "attack",    "cost": 3, "effect": "block_influence",    "value": 1, "desc": "Trial of the Thirty, 1894"},
    {"name": "Suppress the Press",        "type": "attack",    "cost": 2, "effect": "reduce_draw",        "value": 1, "desc": "Seized printing presses"},
    {"name": "Counterattack",             "type": "attack",    "cost": 4, "effect": "recapture",          "value": 2, "desc": "Versailles retook Paris, 1871"},
    {"name": "Show of Force",             "type": "attack",    "cost": 2, "effect": "defense_all",        "value": 2, "desc": "Military parades, Bastille Day"},
    {"name": "Execute a Prisoner",        "type": "attack",    "cost": 2, "effect": "execute",            "value": 2, "desc": "Guillotine — order and martyrs"},
    {"name": "Conscription Drive",        "type": "attack",    "cost": 4, "effect": "garrison_all",       "value": 1, "desc": "Mobilisation generale, 1914"},
    {"name": "Curfew",                    "type": "attack",    "cost": 2, "effect": "block_placement",    "value": 2, "desc": "State of siege, military curfew"},
    {"name": "Border Closure",            "type": "attack",    "cost": 2, "effect": "block_solidarity",   "value": 2, "desc": "Expelled foreign anarchists"},
    # Influence cards
    {"name": "War Bonds",                 "type": "influence", "cost": 1, "effect": "gain_food",          "value": 4, "desc": "Citizens funded the war effort"},
    {"name": "Church Support",            "type": "influence", "cost": 1, "effect": "rural_defense",      "value": 1, "desc": "Priests preached obedience"},
    {"name": "Patriotic Rally",           "type": "influence", "cost": 2, "effect": "paris_points",       "value": 2, "desc": "Union Sacree united France, 1914"},
    {"name": "Colonial Troops",           "type": "influence", "cost": 4, "effect": "add_garrison",       "value": 3, "desc": "600,000 colonial soldiers in WWI"},
    {"name": "Censorship Bureau",         "type": "influence", "cost": 2, "effect": "see_hand",           "value": 1, "desc": "Anastasie controlled all press"},
    {"name": "Prefect System",            "type": "influence", "cost": 2, "effect": "reduce_unrest",      "value": 2, "desc": "Napoleon's centralized control"},
    {"name": "Railroad Network",          "type": "influence", "cost": 2, "effect": "move_garrisons",     "value": 3, "desc": "Best rail network in Europe"},
    {"name": "Entente Support",           "type": "influence", "cost": 3, "effect": "food_and_garrison",  "value": 3, "desc": "British and Russian allied aid"},
    {"name": "Reward Poster",             "type": "influence", "cost": 1, "effect": "reveal_next_cell",   "value": 1, "desc": "Bounties — Ravachol caught by a waiter"},
    {"name": "State of Emergency",        "type": "influence", "cost": 3, "effect": "block_attacks",      "value": 2, "desc": "Suspend civil liberties"},
]


# ──────────────────────────────────────────────────────────
# GAME STATE
# ──────────────────────────────────────────────────────────

class GameState:
    def __init__(self):
        self.turn = 0
        self.anarchist_points = 0
        self.govt_points = 0
        self.winning_score = 20

        # Region state
        self.region_owner = {}
        self.garrisons = {}
        self.hidden_cells = {}
        self.revealed_cells = {}
        self.food_production = {}
        self.paralyzed = {}
        self.curfew = {}
        self.food_halved = {}
        self.region_food_boost = {}
        self.unrest = {}           # NEW: unrest level per region (0-5)
        self.protected_cells = {}  # NEW: turns of cell protection (forged docs)

        for name, data in REGIONS.items():
            self.region_owner[name] = "govt"
            self.garrisons[name] = 1
            self.hidden_cells[name] = 0
            self.revealed_cells[name] = 0
            self.food_production[name] = data["food"]
            self.paralyzed[name] = 0
            self.curfew[name] = 0
            self.food_halved[name] = 0
            self.region_food_boost[name] = 0
            self.unrest[name] = 0
            self.protected_cells[name] = 0

        # Player state
        self.anarchist_food = 5
        self.govt_food = 10   # Government starts with some treasury
        self.anarchist_base_income = 2
        self.skim_rate = 10   # NEW: % of govt region food that anarchist skims per cell

        # Upkeep
        self.garrison_upkeep = 1  # NEW: food cost per 2 garrisons per turn
        self.extra_upkeep = 0     # NEW: temporary extra upkeep from War Weariness

        # Card decks and hands
        self.anarchist_deck = list(ANARCHIST_CARDS) * 2
        self.govt_deck = list(GOVERNMENT_CARDS) * 2
        random.shuffle(self.anarchist_deck)
        random.shuffle(self.govt_deck)
        self.anarchist_hand = [self.anarchist_deck.pop() for _ in range(5)]
        self.govt_hand = [self.govt_deck.pop() for _ in range(5)]

        # Temporary effects
        self.govt_cost_increase = 0
        self.anarchist_draw_penalty = 0
        self.anarchist_influence_blocked = False
        self.govt_movement_blocked = False

        # Tokens on the board
        self.face_down_tokens = {}
        for name in REGIONS:
            self.face_down_tokens[name] = False

        # Momentum tracker
        self.anarchist_actions_this_turn = 0
        self.consecutive_anarchist_captures = 0

        # History
        self.log = []
        self.stats = {"anarchist_food_stolen": 0, "govt_upkeep_paid": 0,
                      "cells_placed": 0, "cells_destroyed": 0,
                      "raids_empty": 0, "raids_found": 0}

    def get_region_food(self, region):
        base = self.food_production[region] + self.region_food_boost.get(region, 0)
        if self.paralyzed[region] > 0:
            return 0
        if self.food_halved[region] > 0:
            return base // 2
        return base

    def collect_food_govt(self):
        """Government collects food BUT pays upkeep and loses to skimming."""
        gross = 0
        for region in REGIONS:
            if self.region_owner[region] == "govt" and self.paralyzed[region] <= 0:
                region_food = self.get_region_food(region)
                # Anarchist cells skim a percentage
                total_cells = self.hidden_cells[region] + self.revealed_cells[region]
                if total_cells > 0:
                    skim = int(region_food * (self.skim_rate * total_cells) / 100)
                    skim = min(skim, region_food)  # can't skim more than produced
                    region_food -= skim
                    self.anarchist_food += skim
                    self.stats["anarchist_food_stolen"] += skim
                    if skim > 0:
                        self.log.append(f"    Workers in {region} skim {skim} food to anarchists")
                gross += region_food

        # Government upkeep — garrisons cost food to maintain
        total_garrisons = sum(self.garrisons[r] for r in REGIONS)
        upkeep = (total_garrisons // 2) * self.garrison_upkeep + self.extra_upkeep
        self.stats["govt_upkeep_paid"] += upkeep

        # Corruption tax — the bigger the treasury, the more waste
        corruption = self.govt_food // 50  # 2% waste per turn
        total_cost = upkeep + corruption

        net = gross - total_cost
        self.govt_food += net
        self.govt_food = max(0, self.govt_food)
        return gross, upkeep, corruption

    def collect_food_anarchist(self):
        """Anarchist collects base income + food from controlled regions.
        Skimming from govt regions happens in collect_food_govt."""
        total = self.anarchist_base_income
        for region in REGIONS:
            if self.region_owner[region] == "anarchist":
                total += self.get_region_food(region)

        # Momentum bonus — if anarchist acted a lot last turn
        if self.consecutive_anarchist_captures > 0:
            momentum_bonus = self.consecutive_anarchist_captures
            total += momentum_bonus
            if momentum_bonus > 0:
                self.log.append(f"    Momentum bonus: +{momentum_bonus} food")

        self.anarchist_food += total
        return total

    def collect_unrest_effects(self):
        """Unrest in regions drains government food and gives anarchist points."""
        for region in REGIONS:
            # Hidden cells generate unrest
            cells = self.hidden_cells[region] + self.revealed_cells[region]
            if cells > 0 and self.region_owner[region] == "govt":
                self.unrest[region] = min(5, self.unrest[region] + cells)
            else:
                self.unrest[region] = max(0, self.unrest[region] - 1)

            # High unrest effects
            if self.unrest[region] >= 3:
                drain = self.unrest[region] - 2
                self.govt_food = max(0, self.govt_food - drain)
                if drain > 0:
                    self.log.append(f"    Unrest in {region} (level {self.unrest[region]}) drains {drain} govt food")

            # Unrest level 5 = region flips
            if self.unrest[region] >= 5 and self.region_owner[region] == "govt":
                self.region_owner[region] = "anarchist"
                self.anarchist_points += 3
                if region == "Paris":
                    self.anarchist_points += 2
                self.log.append(f"    >> UNREST REVOLUTION in {region}! People rose up! (+3 pts)")

    def update_region_control(self, region):
        old_owner = self.region_owner[region]
        if self.revealed_cells[region] > self.garrisons[region]:
            self.region_owner[region] = "anarchist"
        elif self.garrisons[region] > 0 and self.revealed_cells[region] == 0 and self.hidden_cells[region] == 0:
            self.region_owner[region] = "govt"

        if old_owner != self.region_owner[region]:
            new = self.region_owner[region]
            if new == "anarchist":
                pts = 3 + (2 if region == "Paris" else 0)
                self.anarchist_points += pts
                self.consecutive_anarchist_captures += 1
                self.log.append(f"  >> ANARCHIST captures {region}! (+{pts} pts, total: {self.anarchist_points})")
            else:
                self.govt_points += 3
                self.consecutive_anarchist_captures = 0
                self.log.append(f"  >> GOVERNMENT recaptures {region}! (+3 pts, total: {self.govt_points})")

    def place_hidden_cell(self, region):
        if self.curfew[region] > 0:
            self.log.append(f"  Cannot place cell in {region} — curfew active")
            return False
        self.hidden_cells[region] += 1
        self.face_down_tokens[region] = True
        self.stats["cells_placed"] += 1
        self.log.append(f"  Placed hidden cell in {region}")
        return True

    def reveal_cell(self, region):
        if self.hidden_cells[region] > 0:
            self.hidden_cells[region] -= 1
            self.revealed_cells[region] += 1
            self.log.append(f"  Revealed cell in {region} (now {self.revealed_cells[region]} active)")
            if self.hidden_cells[region] == 0:
                self.face_down_tokens[region] = False
            self.update_region_control(region)
            return True
        return False

    def remove_cell(self, region, hidden=True):
        if hidden and self.hidden_cells[region] > 0:
            # Protected cells have a chance to survive
            if self.protected_cells[region] > 0:
                if random.random() < 0.5:
                    self.log.append(f"  Cell in {region} evaded capture (forged documents)")
                    return False
            self.hidden_cells[region] -= 1
            if self.hidden_cells[region] == 0:
                self.face_down_tokens[region] = False
            self.stats["cells_destroyed"] += 1
            self.log.append(f"  Removed hidden cell from {region}")
            return True
        elif not hidden and self.revealed_cells[region] > 0:
            self.revealed_cells[region] -= 1
            self.stats["cells_destroyed"] += 1
            self.update_region_control(region)
            self.log.append(f"  Removed revealed cell from {region}")
            return True
        return False

    def tick_timers(self):
        for region in REGIONS:
            if self.paralyzed[region] > 0:
                self.paralyzed[region] -= 1
            if self.curfew[region] > 0:
                self.curfew[region] -= 1
            if self.food_halved[region] > 0:
                self.food_halved[region] -= 1
            if self.protected_cells[region] > 0:
                self.protected_cells[region] -= 1
        self.govt_cost_increase = 0
        self.anarchist_draw_penalty = 0
        self.anarchist_influence_blocked = False
        self.govt_movement_blocked = False
        self.anarchist_actions_this_turn = 0
        self.extra_upkeep = 0

    def ww1_drain(self):
        if self.turn >= 5:
            removed = 0
            for _ in range(2):
                best = max(REGIONS.keys(), key=lambda r: self.garrisons[r])
                if self.garrisons[best] > 0:
                    self.garrisons[best] -= 1
                    removed += 1
                    self.update_region_control(best)
            if removed:
                self.log.append(f"  WWI DRAIN: {removed} garrisons sent to the front")

    def draw_card(self, side):
        if side == "anarchist":
            if self.anarchist_deck:
                card = self.anarchist_deck.pop()
                self.anarchist_hand.append(card)
                return card
        else:
            if self.govt_deck:
                card = self.govt_deck.pop()
                self.govt_hand.append(card)
                return card
        return None

    def get_winner(self):
        if self.anarchist_points >= self.winning_score:
            return "anarchist"
        if self.govt_points >= self.winning_score:
            return "govt"
        if not self.anarchist_deck and not self.govt_deck:
            return "anarchist" if self.anarchist_points > self.govt_points else "govt"
        return None


# ──────────────────────────────────────────────────────────
# AI PLAYERS (SMARTER)
# ──────────────────────────────────────────────────────────

def anarchist_ai_turn(state: GameState):
    state.log.append(f"\n{'='*55}")
    state.log.append(f"  ANARCHIST TURN {state.turn}")
    state.log.append(f"{'='*55}")

    income = state.collect_food_anarchist()
    state.log.append(f"  Food income: +{income} (total: {state.anarchist_food})")

    drawn = state.draw_card("anarchist")
    if drawn:
        state.log.append(f"  Drew: {drawn['name']}")

    # Strategy phases
    total_cells = sum(state.hidden_cells[r] + state.revealed_cells[r] for r in REGIONS)
    regions_held = sum(1 for r in REGIONS if state.region_owner[r] == "anarchist")

    cards_played = 0
    max_cards_per_turn = 4

    # Phase 1: ALWAYS try to skim/steal first (build economy)
    for card in list(state.anarchist_hand):
        if cards_played >= max_cards_per_turn:
            break
        if card["effect"] == "steal_percent" and card["cost"] <= state.anarchist_food:
            state.anarchist_food -= card["cost"]
            state.anarchist_hand.remove(card)
            stolen = max(1, int(state.govt_food * card["value"] / 100))
            state.anarchist_food += stolen
            state.govt_food -= stolen
            state.stats["anarchist_food_stolen"] += stolen
            state.log.append(f"  Played {card['name']} — stole {stolen} food ({card['value']}% of govt treasury)")
            cards_played += 1

    # Phase 2: Spread cells (but diversify — max 2 per region)
    for card in list(state.anarchist_hand):
        if cards_played >= max_cards_per_turn:
            break
        if card["effect"] == "place_cell" and card["cost"] <= state.anarchist_food:
            # Pick regions with fewest cells, prioritize weak garrisons
            targets = sorted(REGIONS.keys(),
                key=lambda r: (state.hidden_cells[r] + state.revealed_cells[r],
                               state.garrisons[r]))
            placed = 0
            for t in targets:
                if placed >= card["value"]:
                    break
                if state.curfew[t] <= 0 and (state.hidden_cells[t] + state.revealed_cells[t]) < 2:
                    state.anarchist_food -= card["cost"] if placed == 0 else 0
                    if placed == 0:
                        state.anarchist_hand.remove(card)
                    state.place_hidden_cell(t)
                    placed += 1
            if placed > 0:
                cards_played += 1

    # Phase 3: Free points and propaganda
    for card in list(state.anarchist_hand):
        if cards_played >= max_cards_per_turn:
            break
        if card["effect"] == "free_point" and card["cost"] <= state.anarchist_food:
            state.anarchist_food -= card["cost"]
            state.anarchist_hand.remove(card)
            state.anarchist_points += 1
            state.log.append(f"  Played {card['name']} — +1 point ({state.anarchist_points} total)")
            cards_played += 1
        elif card["effect"] == "cell_and_point" and card["cost"] <= state.anarchist_food:
            state.anarchist_food -= card["cost"]
            state.anarchist_hand.remove(card)
            targets = sorted(REGIONS.keys(), key=lambda r: state.garrisons[r])
            for t in targets:
                if state.curfew[t] <= 0:
                    state.place_hidden_cell(t)
                    break
            state.anarchist_points += 1
            state.log.append(f"  Played {card['name']} — cell + 1 point")
            cards_played += 1

    # Phase 4: Card draw
    for card in list(state.anarchist_hand):
        if cards_played >= max_cards_per_turn:
            break
        if card["effect"] == "draw_cards" and card["cost"] <= state.anarchist_food:
            state.anarchist_food -= card["cost"]
            state.anarchist_hand.remove(card)
            for _ in range(card["value"]):
                state.draw_card("anarchist")
            state.log.append(f"  Played {card['name']} — drew {card['value']} cards")
            cards_played += 1

    # Phase 5: Activate cells and attack when strong enough
    for card in list(state.anarchist_hand):
        if cards_played >= max_cards_per_turn:
            break
        if card["effect"] == "activate_cell" and card["cost"] <= state.anarchist_food:
            best = None
            for r in REGIONS:
                if state.hidden_cells[r] > 0:
                    # Only activate if we can win
                    potential = state.revealed_cells[r] + state.hidden_cells[r]
                    if potential > state.garrisons[r]:
                        if best is None or state.garrisons[r] < state.garrisons[best]:
                            best = r
            if best:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                state.reveal_cell(best)
                state.log.append(f"  Played {card['name']} in {best}")
                cards_played += 1

    # Phase 6: Direct attacks
    for card in list(state.anarchist_hand):
        if cards_played >= max_cards_per_turn:
            break
        if card["effect"] == "attack_bonus" and card["cost"] <= state.anarchist_food:
            for r in REGIONS:
                if state.revealed_cells[r] > 0 and state.region_owner[r] == "govt":
                    attack_str = state.revealed_cells[r] + card["value"] + random.randint(1, 6) + random.randint(1, 6)
                    defend_str = state.garrisons[r] + random.randint(1, 6) + random.randint(1, 6)
                    state.anarchist_food -= card["cost"]
                    state.anarchist_hand.remove(card)
                    state.log.append(f"  Played {card['name']} — attacking {r} (ATK {attack_str} vs DEF {defend_str})")
                    if attack_str > defend_str:
                        state.garrisons[r] = max(0, state.garrisons[r] - 1)
                        state.update_region_control(r)
                    else:
                        state.anarchist_food = max(0, state.anarchist_food - 1)
                        state.log.append(f"  Attack failed — lost 1 food")
                    cards_played += 1
                    break
            break

        elif card["effect"] == "damage_garrison" and card["cost"] <= state.anarchist_food:
            # Remove garrison from region with fewest
            target = min([r for r in REGIONS if state.garrisons[r] > 0 and state.region_owner[r] == "govt"],
                        key=lambda r: state.garrisons[r], default=None)
            if target:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                state.garrisons[target] -= 1
                state.log.append(f"  Played {card['name']} — removed garrison from {target}")
                state.update_region_control(target)
                cards_played += 1
                break

        elif card["effect"] == "halve_food" and card["cost"] <= state.anarchist_food:
            target = max([r for r in REGIONS if state.region_owner[r] == "govt"],
                        key=lambda r: state.get_region_food(r), default=None)
            if target:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                state.food_halved[target] = card["value"]
                state.log.append(f"  Played {card['name']} — sabotaged {target}")
                cards_played += 1
                break

        elif card["effect"] == "paralyze" and card["cost"] <= state.anarchist_food:
            target = max([r for r in REGIONS if state.region_owner[r] == "govt"],
                        key=lambda r: state.get_region_food(r), default=None)
            if target:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                state.paralyzed[target] = 1
                state.log.append(f"  Played {card['name']} — paralyzed {target}")
                cards_played += 1
                break

        elif card["effect"] == "convert_garrison" and card["cost"] <= state.anarchist_food:
            target = min([r for r in REGIONS if state.garrisons[r] > 0],
                        key=lambda r: state.garrisons[r], default=None)
            if target:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                state.garrisons[target] -= 1
                state.revealed_cells[target] += 1
                state.log.append(f"  Played {card['name']} — converted garrison in {target} to cell!")
                state.update_region_control(target)
                cards_played += 1
                break

        elif card["effect"] == "remove_frontline" and card["cost"] <= state.anarchist_food:
            targets = [r for r in REGIONS if REGIONS[r].get("frontline") and state.garrisons[r] > 0]
            if targets:
                target = targets[0]
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                removed = min(card["value"], state.garrisons[target])
                state.garrisons[target] -= removed
                state.log.append(f"  Played {card['name']} — removed {removed} from {target}")
                state.update_region_control(target)
                cards_played += 1
                break

        elif card["effect"] == "increase_upkeep" and card["cost"] <= state.anarchist_food:
            state.anarchist_food -= card["cost"]
            state.anarchist_hand.remove(card)
            state.extra_upkeep = card["value"] * sum(state.garrisons[r] for r in REGIONS) // 3
            state.log.append(f"  Played {card['name']} — govt upkeep increased by {state.extra_upkeep}")
            cards_played += 1
            break

        elif card["effect"] == "increase_skim" and card["cost"] <= state.anarchist_food:
            state.anarchist_food -= card["cost"]
            state.anarchist_hand.remove(card)
            state.skim_rate = min(30, state.skim_rate + card["value"])
            state.log.append(f"  Played {card['name']} — skim rate now {state.skim_rate}%")
            cards_played += 1
            break

        elif card["effect"] == "protect_cells" and card["cost"] <= state.anarchist_food:
            target = max(REGIONS.keys(), key=lambda r: state.hidden_cells[r])
            if state.hidden_cells[target] > 0:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                state.protected_cells[target] = card["value"]
                state.log.append(f"  Played {card['name']} — cells in {target} protected for {card['value']} turns")
                cards_played += 1
                break

        elif card["effect"] == "unrest_boost" and card["cost"] <= state.anarchist_food:
            target = max([r for r in REGIONS if state.hidden_cells[r] + state.revealed_cells[r] > 0],
                        key=lambda r: state.unrest[r], default=None)
            if target:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                state.unrest[target] = min(5, state.unrest[target] + 2)
                state.log.append(f"  Played {card['name']} — unrest in {target} now {state.unrest[target]}")
                cards_played += 1
                break

    # Trim hand
    while len(state.anarchist_hand) > 7:
        # Discard most expensive
        state.anarchist_hand.sort(key=lambda c: c["cost"], reverse=True)
        state.anarchist_hand.pop(0)

    state.log.append(f"  End: {state.anarchist_food} food, {state.anarchist_points} pts, "
                     f"{total_cells} cells on board, hand: {len(state.anarchist_hand)}")


def government_ai_turn(state: GameState):
    state.log.append(f"\n{'='*55}")
    state.log.append(f"  GOVERNMENT TURN {state.turn}")
    state.log.append(f"{'='*55}")

    gross, upkeep, corruption = state.collect_food_govt()
    state.log.append(f"  Food: +{gross} gross, -{upkeep} upkeep, -{corruption} corruption = {state.govt_food} total")

    drawn = state.draw_card("govt")
    if drawn:
        state.log.append(f"  Drew: {drawn['name']}")

    # Unrest effects
    state.collect_unrest_effects()

    # Government strategy: prioritize based on threat level
    threat_level = sum(state.hidden_cells[r] + state.revealed_cells[r] for r in REGIONS)
    lost_regions = sum(1 for r in REGIONS if state.region_owner[r] == "anarchist")
    high_unrest = sum(1 for r in REGIONS if state.unrest[r] >= 3)

    cards_played = 0
    max_cards = 4

    # Phase 1: Emergency — recapture lost regions
    if lost_regions > 0:
        for card in list(state.govt_hand):
            if cards_played >= max_cards:
                break
            cost = card["cost"] + state.govt_cost_increase
            if card["effect"] == "recapture" and cost <= state.govt_food:
                for r in REGIONS:
                    if state.region_owner[r] == "anarchist":
                        state.govt_food -= cost
                        state.govt_hand.remove(card)
                        attack = state.garrisons.get(r, 0) + card["value"] + random.randint(1, 6) + random.randint(1, 6)
                        defend = state.revealed_cells[r] + random.randint(1, 6) + random.randint(1, 6)
                        state.log.append(f"  Played {card['name']} — counterattacking {r} (ATK {attack} vs DEF {defend})")
                        if attack > defend:
                            state.revealed_cells[r] = max(0, state.revealed_cells[r] - 1)
                            state.garrisons[r] = max(state.garrisons[r], 1)
                            state.update_region_control(r)
                        else:
                            state.log.append(f"  Counterattack failed!")
                        cards_played += 1
                        break
                break

    # Phase 2: Raid regions (the blind search)
    suspicious = sorted(REGIONS.keys(),
        key=lambda r: state.unrest[r] + (2 if state.face_down_tokens[r] else 0) +
                      state.revealed_cells[r] * 3, reverse=True)

    for card in list(state.govt_hand):
        if cards_played >= max_cards:
            break
        cost = card["cost"] + state.govt_cost_increase
        if card["effect"] == "raid_region" and cost <= state.govt_food:
            if suspicious:
                # Government picks most suspicious region
                target = suspicious.pop(0)
                state.govt_food -= cost
                state.govt_hand.remove(card)
                state.log.append(f"  Played {card['name']} — raiding {target}...")
                if state.hidden_cells[target] > 0:
                    if state.remove_cell(target, hidden=True):
                        state.govt_points += 2
                        state.stats["raids_found"] += 1
                        state.log.append(f"  >> FOUND AND REMOVED a cell! (+2 pts, total: {state.govt_points})")
                    else:
                        state.stats["raids_empty"] += 1
                        state.log.append(f"  >> Cell escaped! (forged documents)")
                else:
                    state.stats["raids_empty"] += 1
                    state.log.append(f"  >> Found nothing! Wasted {cost} food.")
                cards_played += 1

    # Phase 3: Reinforce
    for card in list(state.govt_hand):
        if cards_played >= max_cards:
            break
        cost = card["cost"] + state.govt_cost_increase
        if card["effect"] == "add_garrison" and cost <= state.govt_food:
            weakest = min([r for r in REGIONS if state.region_owner[r] == "govt"],
                        key=lambda r: state.garrisons[r], default=None)
            if weakest and state.garrisons[weakest] < 3:
                state.govt_food -= cost
                state.govt_hand.remove(card)
                state.garrisons[weakest] += card["value"]
                state.log.append(f"  Played {card['name']} — +{card['value']} garrisons in {weakest}")
                state.update_region_control(weakest)
                cards_played += 1

    # Phase 4: Lois Scelerates on high-cell regions
    for card in list(state.govt_hand):
        if cards_played >= max_cards:
            break
        cost = card["cost"] + state.govt_cost_increase
        if card["effect"] == "reveal_cells_capped" and cost <= state.govt_food:
            target = max(REGIONS.keys(), key=lambda r: state.hidden_cells[r])
            if state.hidden_cells[target] >= 2:
                state.govt_food -= cost
                state.govt_hand.remove(card)
                removed = min(card["value"], state.hidden_cells[target])
                state.hidden_cells[target] -= removed
                if state.hidden_cells[target] == 0:
                    state.face_down_tokens[target] = False
                state.govt_points += removed * 2
                state.stats["cells_destroyed"] += removed
                state.log.append(f"  Played {card['name']} in {target} — removed {removed} cells! (+{removed*2} pts)")
                cards_played += 1

    # Phase 5: Other useful cards
    for card in list(state.govt_hand):
        if cards_played >= max_cards:
            break
        cost = card["cost"] + state.govt_cost_increase
        if card["effect"] == "gain_food" and cost <= state.govt_food and state.govt_food < 30:
            state.govt_food -= cost
            state.govt_food += card["value"]
            state.govt_hand.remove(card)
            state.log.append(f"  Played {card['name']} — gained {card['value']} food")
            cards_played += 1

        elif card["effect"] == "execute" and cost <= state.govt_food:
            for r in REGIONS:
                if state.revealed_cells[r] > 0:
                    state.govt_food -= cost
                    state.govt_hand.remove(card)
                    state.revealed_cells[r] -= 1
                    state.govt_points += 2
                    state.anarchist_points += 1
                    state.log.append(f"  Played {card['name']} in {r} — +2 govt pts, +1 anarchist (martyrdom)")
                    state.update_region_control(r)
                    cards_played += 1
                    break
            break

        elif card["effect"] == "paris_points" and cost <= state.govt_food:
            if state.region_owner["Paris"] == "govt":
                state.govt_food -= cost
                state.govt_hand.remove(card)
                state.govt_points += card["value"]
                state.log.append(f"  Played {card['name']} — +{card['value']} pts ({state.govt_points} total)")
                cards_played += 1

        elif card["effect"] == "garrison_all" and cost <= state.govt_food and threat_level >= 5:
            state.govt_food -= cost
            state.govt_hand.remove(card)
            for r in REGIONS:
                if state.region_owner[r] == "govt":
                    state.garrisons[r] += 1
            state.log.append(f"  Played {card['name']} — +1 garrison everywhere")
            cards_played += 1

        elif card["effect"] == "reduce_unrest" and cost <= state.govt_food and high_unrest > 0:
            target = max(REGIONS.keys(), key=lambda r: state.unrest[r])
            if state.unrest[target] >= 2:
                state.govt_food -= cost
                state.govt_hand.remove(card)
                state.unrest[target] = max(0, state.unrest[target] - card["value"])
                state.log.append(f"  Played {card['name']} — unrest in {target} reduced to {state.unrest[target]}")
                cards_played += 1

        elif card["effect"] == "block_placement" and cost <= state.govt_food:
            target = max(REGIONS.keys(), key=lambda r: state.hidden_cells[r] + state.revealed_cells[r])
            if state.hidden_cells[target] + state.revealed_cells[target] > 0:
                state.govt_food -= cost
                state.govt_hand.remove(card)
                state.curfew[target] = card["value"]
                state.log.append(f"  Played {card['name']} — curfew in {target}")
                cards_played += 1

    while len(state.govt_hand) > 7:
        state.govt_hand.sort(key=lambda c: c["cost"])
        state.govt_hand.pop(0)

    state.log.append(f"  End: {state.govt_food} food, {state.govt_points} pts, "
                     f"hand: {len(state.govt_hand)}")


# ──────────────────────────────────────────────────────────
# MAP VISUALIZATION (improved)
# ──────────────────────────────────────────────────────────

def render_map(state: GameState):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
    except ImportError:
        return

    fig, ax = plt.subplots(1, 1, figsize=(14, 11))
    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(-0.10, 1.05)
    ax.set_aspect('equal')
    ax.set_facecolor('#f5f0e1')
    fig.patch.set_facecolor('#2b2b2b')

    ax.set_title(f"LA PROPAGANDE PAR LE FAIT — Turn {state.turn}\n"
                 f"Anarchist: {state.anarchist_points} pts / {state.anarchist_food} food (skim {state.skim_rate}%)   |   "
                 f"Government: {state.govt_points} pts / {state.govt_food} food",
                 fontsize=13, fontweight='bold', color='white', pad=20)

    # France outline
    france_x = [0.45, 0.55, 0.70, 0.82, 0.85, 0.78, 0.65, 0.58, 0.55, 0.48,
                0.35, 0.22, 0.10, 0.08, 0.12, 0.18, 0.25, 0.35, 0.45]
    france_y = [0.95, 0.92, 0.85, 0.70, 0.55, 0.40, 0.22, 0.10, 0.08, 0.10,
                0.12, 0.15, 0.25, 0.40, 0.55, 0.65, 0.72, 0.82, 0.95]
    ax.fill(france_x, france_y, color='#e8dcc8', edgecolor='#8b7355', linewidth=2, zorder=1)

    # Connections
    drawn_edges = set()
    for name, data in REGIONS.items():
        for neighbor in data["neighbors"]:
            edge = tuple(sorted([name, neighbor]))
            if edge not in drawn_edges:
                drawn_edges.add(edge)
                nx, ny = REGIONS[neighbor]["x"], REGIONS[neighbor]["y"]
                ax.plot([data["x"], nx], [data["y"], ny],
                       color='#8b7355', linewidth=1, alpha=0.4, zorder=2)

    # Regions
    for name, data in REGIONS.items():
        x, y = data["x"], data["y"]
        owner = state.region_owner[name]
        garrison = state.garrisons[name]
        hidden = state.hidden_cells[name]
        revealed = state.revealed_cells[name]
        food = state.get_region_food(name)
        unrest = state.unrest[name]

        # Color based on state
        if owner == "anarchist":
            color = '#1a1a1a'
            edge_color = '#cc0000'
        elif state.paralyzed[name] > 0:
            color = '#888888'
            edge_color = '#444444'
        elif unrest >= 3:
            # Unrest glow
            color = '#003366'
            edge_color = '#ff6600'
        else:
            color = '#003366'
            edge_color = '#0055aa'

        # Unrest ring
        if unrest >= 2 and owner == "govt":
            unrest_circle = plt.Circle((x, y), 0.075, facecolor='none',
                                      edgecolor='#ff4400', linewidth=unrest, alpha=0.5, zorder=4)
            ax.add_patch(unrest_circle)

        circle = plt.Circle((x, y), 0.065, facecolor=color,
                           edgecolor=edge_color, linewidth=3, zorder=5)
        ax.add_patch(circle)

        # Name
        ax.text(x, y + 0.028, name, ha='center', va='center',
               fontsize=9, fontweight='bold', color='white', zorder=6)

        # Food
        ax.text(x, y + 0.005, f"F:{food}", ha='center', va='center',
               fontsize=8, color='#ffcc00', zorder=6)

        # Garrison and cells
        info_parts = []
        if garrison > 0:
            info_parts.append(f"G:{garrison}")
        if revealed > 0:
            info_parts.append(f"A:{revealed}")
        if info_parts:
            ax.text(x, y - 0.018, "  ".join(info_parts), ha='center', va='center',
                   fontsize=7, color='#aaddff' if garrison > 0 else '#ff6666', zorder=6)

        # Hidden tokens
        if hidden > 0:
            ax.text(x, y - 0.038, f"[?x{hidden}]", ha='center', va='center',
                   fontsize=7, color='#ffaa00', zorder=6)

        # Unrest level
        if unrest > 0:
            ax.text(x + 0.055, y + 0.04, f"U:{unrest}", ha='center', va='center',
                   fontsize=7, color='#ff4400', fontweight='bold', zorder=6)

        # Status effects
        status_y = y + 0.058
        if state.paralyzed[name] > 0:
            ax.text(x, status_y, "PARALYZED", ha='center', fontsize=6, color='yellow', fontweight='bold', zorder=6)
        if state.curfew[name] > 0:
            ax.text(x, status_y, "CURFEW", ha='center', fontsize=6, color='orange', fontweight='bold', zorder=6)
        if state.food_halved[name] > 0:
            ax.text(x, status_y, "SABOTAGED", ha='center', fontsize=6, color='#ff6600', fontweight='bold', zorder=6)
        if state.protected_cells[name] > 0:
            ax.text(x, status_y - 0.012, "PROTECTED", ha='center', fontsize=5, color='#00ff00', fontweight='bold', zorder=6)

        if data.get("frontline"):
            ax.text(x, y - 0.075, "FRONTLINE", ha='center', fontsize=6, color='#ff4444', fontweight='bold',
                   bbox=dict(boxstyle='round,pad=0.1', facecolor='#440000', alpha=0.8), zorder=6)

    # Stats bar at bottom
    stats_text = (f"Cells placed: {state.stats['cells_placed']}  |  "
                  f"Cells destroyed: {state.stats['cells_destroyed']}  |  "
                  f"Food stolen: {state.stats['anarchist_food_stolen']}  |  "
                  f"Raids empty: {state.stats['raids_empty']}  |  "
                  f"Raids found: {state.stats['raids_found']}  |  "
                  f"Govt upkeep paid: {state.stats['govt_upkeep_paid']}")
    ax.text(0.5, -0.06, stats_text, ha='center', va='center', fontsize=8,
           color='#aaaaaa', transform=ax.transAxes)

    # Legend
    legend_items = [
        mpatches.Patch(color='#003366', label='Government'),
        mpatches.Patch(color='#1a1a1a', label='Anarchist'),
        mpatches.Patch(color='#888888', label='Paralyzed'),
        mpatches.Patch(facecolor='none', edgecolor='#ff4400', linewidth=2, label='Unrest'),
    ]
    ax.legend(handles=legend_items, loc='lower left', fontsize=8,
             facecolor='#2b2b2b', edgecolor='#555555', labelcolor='white')

    if state.turn >= 5:
        ax.text(0.95, 0.02, "WWI DRAIN ACTIVE", ha='right', va='bottom',
               fontsize=10, color='#ff4444', fontweight='bold', transform=ax.transAxes)

    ax.set_xticks([])
    ax.set_yticks([])

    output_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(output_dir, f"v2_turn_{state.turn:02d}.png")
    plt.savefig(path, dpi=150, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    return path


# ──────────────────────────────────────────────────────────
# GAME LOOP
# ──────────────────────────────────────────────────────────

def run_game(max_turns=25, verbose=True):
    state = GameState()

    # Anarchist initial placement: 3 hidden cells in different regions
    starting_regions = random.sample(list(REGIONS.keys()), 3)
    state.log.append("=" * 55)
    state.log.append("  LA PROPAGANDE PAR LE FAIT — v2")
    state.log.append("=" * 55)
    state.log.append(f"\nGAME START")
    state.log.append(f"Anarchist places hidden cells in: {', '.join(starting_regions)}")
    for r in starting_regions:
        state.place_hidden_cell(r)

    render_map(state)

    for turn in range(1, max_turns + 1):
        state.turn = turn
        state.tick_timers()

        anarchist_ai_turn(state)
        winner = state.get_winner()
        if winner:
            break

        government_ai_turn(state)
        state.ww1_drain()
        render_map(state)

        winner = state.get_winner()
        if winner:
            break

    # Final summary
    state.log.append(f"\n{'=' * 55}")
    if not winner:
        winner = "anarchist" if state.anarchist_points > state.govt_points else "govt"
        state.log.append(f"  Deck exhausted!")
    state.log.append(f"  {'ANARCHIST VICTORY!' if winner == 'anarchist' else 'GOVERNMENT HOLDS!'}")
    state.log.append(f"  Final: Anarchist {state.anarchist_points} pts vs Government {state.govt_points} pts")
    state.log.append(f"\n  GAME STATS:")
    state.log.append(f"  Cells placed: {state.stats['cells_placed']}")
    state.log.append(f"  Cells destroyed: {state.stats['cells_destroyed']}")
    state.log.append(f"  Food stolen by anarchists: {state.stats['anarchist_food_stolen']}")
    state.log.append(f"  Govt upkeep paid: {state.stats['govt_upkeep_paid']}")
    state.log.append(f"  Raids that found nothing: {state.stats['raids_empty']}")
    state.log.append(f"  Raids that found cells: {state.stats['raids_found']}")
    state.log.append(f"{'=' * 55}")

    render_map(state)

    if verbose:
        print("\n".join(state.log))

    return state


if __name__ == "__main__":
    print("Running balanced game simulation (v2)...\n")
    state = run_game(max_turns=25)
    print(f"\nMaps saved to anarchy_game/v2_turn_XX.png")
