"""
La Propagande par le Fait — Board Game Simulator
France divided into 8 regions. Anarchists vs Government.
Hidden cells, asymmetric costs, point-based victory.
"""

import random
import os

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
    {"name": "Ravachol's Dynamite",       "type": "attack",    "cost": 2, "effect": "attack_bonus",    "value": 3, "desc": "Bombed judges' homes, 1892"},
    {"name": "Vaillant's Nail Bomb",      "type": "attack",    "cost": 2, "effect": "damage_garrison", "value": 1, "desc": "Bomb in Chamber of Deputies, 1893"},
    {"name": "Assassinate an Official",   "type": "attack",    "cost": 3, "effect": "remove_strongest","value": 1, "desc": "Caserio killed President Carnot, 1894"},
    {"name": "Bonnot Gang Raid",          "type": "attack",    "cost": 1, "effect": "steal_food",      "value": 3, "desc": "First motorized bank robbery, 1911"},
    {"name": "Factory Sabotage",          "type": "attack",    "cost": 2, "effect": "halve_food",      "value": 2, "desc": "Syndicalist slowdowns, Pouget's doctrine"},
    {"name": "General Strike",            "type": "attack",    "cost": 4, "effect": "paralyze",        "value": 1, "desc": "CGT shut down cities, 1906"},
    {"name": "Trench Mutiny",             "type": "attack",    "cost": 4, "effect": "convert_garrison","value": 1, "desc": "40,000 soldiers refused orders, 1917"},
    {"name": "Desertion Pamphlets",       "type": "attack",    "cost": 2, "effect": "remove_frontline","value": 2, "desc": "'Why die for the bosses?'"},
    {"name": "Railway Sabotage",          "type": "attack",    "cost": 3, "effect": "block_movement",  "value": 1, "desc": "Cut supply lines during strikes"},
    {"name": "Place a Cell",              "type": "attack",    "cost": 1, "effect": "place_cell",      "value": 1, "desc": "Autonomous affinity groups spread"},
    {"name": "Place Two Cells",           "type": "attack",    "cost": 3, "effect": "place_cell",      "value": 2, "desc": "Network expansion across France"},
    {"name": "Activate Sleeper Cell",     "type": "attack",    "cost": 2, "effect": "activate_cell",   "value": 2, "desc": "Hidden cells strike when ready"},
    {"name": "Insurrection",             "type": "attack",    "cost": 5, "effect": "insurrection",    "value": 4, "desc": "All or nothing — echoes the Commune"},
    {"name": "Propaganda of the Deed",    "type": "attack",    "cost": 1, "effect": "free_point",      "value": 1, "desc": "The act itself is the message"},
    # Influence cards
    {"name": "Mutual Aid",                "type": "influence", "cost": 1, "effect": "move_food",       "value": 0, "desc": "Kropotkin's cooperative networks"},
    {"name": "Union Hall",                "type": "influence", "cost": 2, "effect": "food_boost",      "value": 1, "desc": "Bourses du Travail, worker exchanges"},
    {"name": "Underground Press",         "type": "influence", "cost": 1, "effect": "draw_cards",      "value": 2, "desc": "Le Pere Peinard, Le Libertaire"},
    {"name": "Louise Michel Speaks",      "type": "influence", "cost": 2, "effect": "cell_and_point",  "value": 1, "desc": "The Red Virgin rallied thousands"},
    {"name": "Free School",               "type": "influence", "cost": 2, "effect": "reduce_attack_cost","value": 1, "desc": "Ferrer's Escuela Moderna model"},
    {"name": "International Solidarity",  "type": "influence", "cost": 3, "effect": "cell_and_food",   "value": 2, "desc": "Global anarchist networks"},
    {"name": "Illegalism",                "type": "influence", "cost": 0, "effect": "steal_food",      "value": 1, "desc": "Theft as political reclamation"},
    {"name": "War Weariness",             "type": "influence", "cost": 2, "effect": "increase_govt_costs","value": 2, "desc": "By 1917 France was exhausted"},
    {"name": "Martyrdom",                 "type": "influence", "cost": 0, "effect": "martyrdom",       "value": 2, "desc": "Every execution inspired the next"},
]

GOVERNMENT_CARDS = [
    # Attack cards
    {"name": "Police Raid",               "type": "attack",    "cost": 2, "effect": "raid_region",     "value": 1, "desc": "Surete rounded up suspects"},
    {"name": "Lois Scelerates",           "type": "attack",    "cost": 3, "effect": "reveal_all_cells","value": 1, "desc": "Villainous Laws banned anarchism, 1893"},
    {"name": "Agent Provocateur",         "type": "attack",    "cost": 3, "effect": "spy_and_remove",  "value": 1, "desc": "Surete infiltrated anarchist groups"},
    {"name": "Deportation",               "type": "attack",    "cost": 3, "effect": "permanent_remove","value": 1, "desc": "Devil's Island penal colony"},
    {"name": "Military Garrison",         "type": "attack",    "cost": 2, "effect": "add_garrison",    "value": 2, "desc": "Army deployed to break strikes"},
    {"name": "Clemenceau's Iron Fist",    "type": "attack",    "cost": 4, "effect": "defense_and_remove","value": 4,"desc": "France's top cop crushed strikes"},
    {"name": "Artillery Bombardment",     "type": "attack",    "cost": 4, "effect": "destroy_all_cells","value": 1, "desc": "Bloody Week killed 20,000, 1871"},
    {"name": "Arrest the Leaders",        "type": "attack",    "cost": 3, "effect": "block_influence", "value": 1, "desc": "Trial of the Thirty, 1894"},
    {"name": "Suppress the Press",        "type": "attack",    "cost": 2, "effect": "reduce_draw",     "value": 1, "desc": "Seized printing presses"},
    {"name": "Counterattack",             "type": "attack",    "cost": 3, "effect": "recapture",       "value": 2, "desc": "Versailles retook Paris, 1871"},
    {"name": "Show of Force",             "type": "attack",    "cost": 2, "effect": "defense_all",     "value": 2, "desc": "Military parades, Bastille Day"},
    {"name": "Execute a Prisoner",        "type": "attack",    "cost": 2, "effect": "execute",         "value": 2, "desc": "Guillotine — order and martyrs"},
    {"name": "Conscription Drive",        "type": "attack",    "cost": 3, "effect": "garrison_all",    "value": 1, "desc": "Mobilisation generale, 1914"},
    {"name": "Curfew",                    "type": "attack",    "cost": 2, "effect": "block_placement", "value": 2, "desc": "State of siege, military curfew"},
    {"name": "Border Closure",            "type": "attack",    "cost": 2, "effect": "block_solidarity","value": 2, "desc": "Expelled foreign anarchists"},
    # Influence cards
    {"name": "War Bonds",                 "type": "influence", "cost": 1, "effect": "gain_food",       "value": 4, "desc": "Citizens funded the war effort"},
    {"name": "Church Support",            "type": "influence", "cost": 1, "effect": "rural_defense",   "value": 1, "desc": "Priests preached obedience"},
    {"name": "Patriotic Rally",           "type": "influence", "cost": 2, "effect": "paris_points",    "value": 2, "desc": "Union Sacree united France, 1914"},
    {"name": "Colonial Troops",           "type": "influence", "cost": 3, "effect": "add_garrison",    "value": 3, "desc": "600,000 colonial soldiers in WWI"},
    {"name": "Censorship Bureau",         "type": "influence", "cost": 2, "effect": "see_hand",        "value": 1, "desc": "Anastasie controlled all press"},
    {"name": "Prefect System",            "type": "influence", "cost": 2, "effect": "food_from_control","value": 1, "desc": "Napoleon's centralized control"},
    {"name": "Railroad Network",          "type": "influence", "cost": 2, "effect": "move_garrisons",  "value": 3, "desc": "Best rail network in Europe"},
    {"name": "Entente Support",           "type": "influence", "cost": 3, "effect": "food_and_garrison","value": 3, "desc": "British and Russian allied aid"},
    {"name": "Reward Poster",             "type": "influence", "cost": 1, "effect": "reveal_next_cell","value": 1, "desc": "Bounties — Ravachol caught by a waiter"},
    {"name": "State of Emergency",        "type": "influence", "cost": 3, "effect": "block_attacks",   "value": 2, "desc": "Suspend civil liberties"},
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
        self.region_owner = {}        # "govt" or "anarchist"
        self.garrisons = {}           # number of govt garrisons
        self.hidden_cells = {}        # number of hidden anarchist cells
        self.revealed_cells = {}      # number of revealed anarchist cells
        self.food_production = {}     # current food output
        self.paralyzed = {}           # turns of paralysis remaining
        self.curfew = {}              # turns of curfew remaining
        self.food_halved = {}         # turns of sabotage remaining
        self.region_food_boost = {}   # permanent food boosts for anarchist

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

        # Player state
        self.anarchist_food = 5
        self.govt_food = 0  # collects on first turn
        self.anarchist_base_income = 2

        # Card decks and hands
        self.anarchist_deck = list(ANARCHIST_CARDS) * 2  # two copies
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
        self.govt_attacks_blocked_regions = set()

        # Tokens on the board (face-down markers for each region)
        # Government sees these as unknown — they don't know which have cells
        self.face_down_tokens = {}  # region -> True/False (has cell underneath)
        for name in REGIONS:
            self.face_down_tokens[name] = False

        # History
        self.log = []

    def get_region_food(self, region):
        """Get actual food production of a region."""
        base = self.food_production[region] + self.region_food_boost.get(region, 0)
        if self.paralyzed[region] > 0:
            return 0
        if self.food_halved[region] > 0:
            return base // 2
        return base

    def collect_food_govt(self):
        total = 0
        for region in REGIONS:
            if self.region_owner[region] == "govt" and self.paralyzed[region] <= 0:
                total += self.get_region_food(region)
        self.govt_food += total
        return total

    def collect_food_anarchist(self):
        total = self.anarchist_base_income
        for region in REGIONS:
            if self.region_owner[region] == "anarchist":
                total += self.get_region_food(region)
            elif self.revealed_cells[region] > 0 and self.region_owner[region] == "govt":
                # Contested — anarchist gets half
                total += self.get_region_food(region) // 2
        self.anarchist_food += total
        return total

    def update_region_control(self, region):
        """Check if control has changed."""
        old_owner = self.region_owner[region]
        if self.revealed_cells[region] > self.garrisons[region]:
            self.region_owner[region] = "anarchist"
        elif self.garrisons[region] > 0 and self.revealed_cells[region] == 0:
            self.region_owner[region] = "govt"

        if old_owner != self.region_owner[region]:
            new = self.region_owner[region]
            if new == "anarchist":
                self.anarchist_points += 3
                if region == "Paris":
                    self.anarchist_points += 2  # bonus
                self.log.append(f"  >> ANARCHIST captures {region}! (+3 pts, total: {self.anarchist_points})")
            else:
                self.govt_points += 3
                self.log.append(f"  >> GOVERNMENT recaptures {region}! (+3 pts, total: {self.govt_points})")

    def place_hidden_cell(self, region):
        """Place a face-down token with a cell underneath."""
        if self.curfew[region] > 0:
            self.log.append(f"  Cannot place cell in {region} — curfew active")
            return False
        self.hidden_cells[region] += 1
        self.face_down_tokens[region] = True
        self.log.append(f"  Placed hidden cell in {region}")
        return True

    def reveal_cell(self, region):
        """Flip a hidden cell face-up."""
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
        """Remove a cell. Returns True if one was removed."""
        if hidden and self.hidden_cells[region] > 0:
            self.hidden_cells[region] -= 1
            if self.hidden_cells[region] == 0:
                self.face_down_tokens[region] = False
            self.log.append(f"  Removed hidden cell from {region}")
            return True
        elif not hidden and self.revealed_cells[region] > 0:
            self.revealed_cells[region] -= 1
            self.update_region_control(region)
            self.log.append(f"  Removed revealed cell from {region}")
            return True
        return False

    def tick_timers(self):
        """Decrement temporary effects."""
        for region in REGIONS:
            if self.paralyzed[region] > 0:
                self.paralyzed[region] -= 1
            if self.curfew[region] > 0:
                self.curfew[region] -= 1
            if self.food_halved[region] > 0:
                self.food_halved[region] -= 1
        self.govt_cost_increase = 0
        self.anarchist_draw_penalty = 0
        self.anarchist_influence_blocked = False
        self.govt_movement_blocked = False
        self.govt_attacks_blocked_regions.clear()

    def ww1_drain(self):
        """After turn 5, government loses garrisons to the front."""
        if self.turn >= 5:
            removed = 0
            # Remove from regions with most garrisons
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
# AI PLAYERS
# ──────────────────────────────────────────────────────────

def anarchist_ai_turn(state: GameState):
    """Simple anarchist AI: spread cells, build up, strike when strong."""
    state.log.append(f"\n{'='*50}")
    state.log.append(f"  ANARCHIST TURN {state.turn}")
    state.log.append(f"{'='*50}")

    # Collect food
    income = state.collect_food_anarchist()
    state.log.append(f"  Food income: +{income} (total: {state.anarchist_food})")

    # Draw card
    drawn = state.draw_card("anarchist")
    if drawn:
        state.log.append(f"  Drew: {drawn['name']}")

    # Play cards (simple strategy)
    played_any = True
    while played_any:
        played_any = False
        affordable = [c for c in state.anarchist_hand if c["cost"] <= state.anarchist_food]
        if not affordable:
            break

        # Priority: place cells > propaganda > raids > attacks
        for card in sorted(affordable, key=lambda c: c["cost"]):
            if card["effect"] == "place_cell" and card["cost"] <= state.anarchist_food:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                # Place in weakest government regions
                targets = sorted(REGIONS.keys(),
                    key=lambda r: state.garrisons[r])
                for _ in range(card["value"]):
                    for t in targets:
                        if state.curfew[t] <= 0:
                            state.place_hidden_cell(t)
                            break
                played_any = True
                break

            elif card["effect"] == "free_point" and card["cost"] <= state.anarchist_food:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                state.anarchist_points += 1
                state.log.append(f"  Played {card['name']} — +1 point ({state.anarchist_points} total)")
                played_any = True
                break

            elif card["effect"] == "steal_food" and card["cost"] <= state.anarchist_food:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                stolen = min(card["value"], state.govt_food)
                state.anarchist_food += stolen
                state.govt_food -= stolen
                state.log.append(f"  Played {card['name']} — stole {stolen} food")
                played_any = True
                break

            elif card["effect"] == "draw_cards" and card["cost"] <= state.anarchist_food:
                state.anarchist_food -= card["cost"]
                state.anarchist_hand.remove(card)
                for _ in range(card["value"]):
                    state.draw_card("anarchist")
                state.log.append(f"  Played {card['name']} — drew {card['value']} cards")
                played_any = True
                break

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
                played_any = True
                break

            elif card["effect"] == "activate_cell" and card["cost"] <= state.anarchist_food:
                # Find a region with hidden cells and weak garrison
                best = None
                for r in REGIONS:
                    if state.hidden_cells[r] > 0:
                        if best is None or state.garrisons[r] < state.garrisons[best]:
                            best = r
                if best and (state.revealed_cells[best] + state.hidden_cells[best] + card["value"] > state.garrisons[best]):
                    state.anarchist_food -= card["cost"]
                    state.anarchist_hand.remove(card)
                    state.reveal_cell(best)
                    state.log.append(f"  Played {card['name']} in {best} (+{card['value']} attack)")
                    played_any = True
                    break

            elif card["effect"] == "attack_bonus" and card["cost"] <= state.anarchist_food:
                # Attack a region where we have revealed cells
                for r in REGIONS:
                    if state.revealed_cells[r] > 0 and state.region_owner[r] == "govt":
                        attack_str = state.revealed_cells[r] + card["value"] + random.randint(1, 6)
                        defend_str = state.garrisons[r] + random.randint(1, 6)
                        state.anarchist_food -= card["cost"]
                        state.anarchist_hand.remove(card)
                        state.log.append(f"  Played {card['name']} — attacking {r} (ATK {attack_str} vs DEF {defend_str})")
                        if attack_str > defend_str:
                            state.garrisons[r] = max(0, state.garrisons[r] - 1)
                            state.update_region_control(r)
                        else:
                            state.anarchist_food = max(0, state.anarchist_food - 1)
                            state.log.append(f"  Attack failed — lost 1 food")
                        played_any = True
                        break
                break

            elif card["effect"] == "halve_food" and card["cost"] <= state.anarchist_food:
                # Sabotage richest govt region
                target = max([r for r in REGIONS if state.region_owner[r] == "govt"],
                           key=lambda r: state.get_region_food(r), default=None)
                if target:
                    state.anarchist_food -= card["cost"]
                    state.anarchist_hand.remove(card)
                    state.food_halved[target] = card["value"]
                    state.log.append(f"  Played {card['name']} — sabotaged {target} for {card['value']} turns")
                    played_any = True
                    break

            elif card["effect"] == "paralyze" and card["cost"] <= state.anarchist_food:
                target = max([r for r in REGIONS if state.region_owner[r] == "govt"],
                           key=lambda r: state.get_region_food(r), default=None)
                if target:
                    state.anarchist_food -= card["cost"]
                    state.anarchist_hand.remove(card)
                    state.paralyzed[target] = 1
                    state.log.append(f"  Played {card['name']} — paralyzed {target}")
                    played_any = True
                    break

    # Trim hand to 7
    while len(state.anarchist_hand) > 7:
        state.anarchist_hand.pop(0)

    state.log.append(f"  End: {state.anarchist_food} food, {state.anarchist_points} pts, "
                     f"hand: {len(state.anarchist_hand)} cards")


def government_ai_turn(state: GameState):
    """Government AI: raid tokens, garrison weak spots, hunt cells."""
    state.log.append(f"\n{'='*50}")
    state.log.append(f"  GOVERNMENT TURN {state.turn}")
    state.log.append(f"{'='*50}")

    # Collect food
    income = state.collect_food_govt()
    state.log.append(f"  Food income: +{income} (total: {state.govt_food})")

    # Draw card
    drawn = state.draw_card("govt")
    if drawn:
        state.log.append(f"  Drew: {drawn['name']}")

    # RAID FACE-DOWN TOKENS — the key mechanic
    # Government picks regions to investigate, spending food
    # They DON'T know which tokens have cells underneath
    regions_with_tokens = [r for r in REGIONS if state.face_down_tokens[r] or state.hidden_cells[r] > 0 or state.revealed_cells[r] > 0]

    # But from govt perspective, they just see suspicious activity
    # Simulate: govt picks randomly from regions they suspect
    suspicious = list(REGIONS.keys())  # govt doesn't know for sure
    random.shuffle(suspicious)

    # Play cards
    played_any = True
    while played_any:
        played_any = False
        affordable = [c for c in state.govt_hand
                      if c["cost"] + state.govt_cost_increase <= state.govt_food]
        if not affordable:
            break

        for card in sorted(affordable, key=lambda c: c["cost"]):
            cost = card["cost"] + state.govt_cost_increase

            if card["effect"] == "raid_region" and cost <= state.govt_food:
                # Pick a random region to raid — might find nothing!
                if suspicious:
                    target = suspicious.pop(0)
                    state.govt_food -= cost
                    state.govt_hand.remove(card)
                    state.log.append(f"  Played {card['name']} — raiding {target}...")
                    if state.hidden_cells[target] > 0:
                        state.remove_cell(target, hidden=True)
                        state.govt_points += 2
                        state.log.append(f"  >> FOUND AND REMOVED a cell! (+2 pts, total: {state.govt_points})")
                    else:
                        state.log.append(f"  >> Found nothing! Wasted {cost} food.")
                    played_any = True
                    break

            elif card["effect"] == "add_garrison" and cost <= state.govt_food:
                # Reinforce weakest region
                weakest = min([r for r in REGIONS if state.region_owner[r] == "govt"],
                            key=lambda r: state.garrisons[r], default=None)
                if weakest:
                    state.govt_food -= cost
                    state.govt_hand.remove(card)
                    state.garrisons[weakest] += card["value"]
                    state.log.append(f"  Played {card['name']} — +{card['value']} garrisons in {weakest}")
                    state.update_region_control(weakest)
                    played_any = True
                    break

            elif card["effect"] == "gain_food" and cost <= state.govt_food:
                state.govt_food -= cost
                state.govt_food += card["value"]
                state.govt_hand.remove(card)
                state.log.append(f"  Played {card['name']} — gained {card['value']} food")
                played_any = True
                break

            elif card["effect"] == "garrison_all" and cost <= state.govt_food:
                state.govt_food -= cost
                state.govt_hand.remove(card)
                for r in REGIONS:
                    if state.region_owner[r] == "govt":
                        state.garrisons[r] += 1
                state.log.append(f"  Played {card['name']} — +1 garrison in all govt regions")
                played_any = True
                break

            elif card["effect"] == "reveal_all_cells" and cost <= state.govt_food:
                # Lois Scelerates — pick a region, reveal all
                target = max(REGIONS.keys(), key=lambda r: state.hidden_cells[r])
                if state.hidden_cells[target] > 0:
                    state.govt_food -= cost
                    state.govt_hand.remove(card)
                    removed = state.hidden_cells[target]
                    state.hidden_cells[target] = 0
                    state.face_down_tokens[target] = False
                    state.govt_points += removed * 2
                    state.log.append(f"  Played {card['name']} in {target} — found and removed {removed} cells! (+{removed*2} pts)")
                    played_any = True
                    break

            elif card["effect"] == "destroy_all_cells" and cost <= state.govt_food:
                target = max(REGIONS.keys(),
                           key=lambda r: state.hidden_cells[r] + state.revealed_cells[r])
                total_cells = state.hidden_cells[target] + state.revealed_cells[target]
                if total_cells > 0:
                    state.govt_food -= cost
                    state.govt_hand.remove(card)
                    state.hidden_cells[target] = 0
                    state.revealed_cells[target] = 0
                    state.face_down_tokens[target] = False
                    state.food_halved[target] = 2
                    state.govt_points += total_cells * 2
                    state.log.append(f"  Played {card['name']} in {target} — destroyed {total_cells} cells but damaged region")
                    state.update_region_control(target)
                    played_any = True
                    break

            elif card["effect"] == "execute" and cost <= state.govt_food:
                # Find a region with revealed cells
                for r in REGIONS:
                    if state.revealed_cells[r] > 0:
                        state.govt_food -= cost
                        state.govt_hand.remove(card)
                        state.revealed_cells[r] -= 1
                        state.govt_points += 2
                        state.anarchist_points += 1  # martyrdom
                        state.log.append(f"  Played {card['name']} in {r} — +2 govt pts but +1 anarchist pt (martyrdom)")
                        state.update_region_control(r)
                        played_any = True
                        break
                break

            elif card["effect"] == "recapture" and cost <= state.govt_food:
                for r in REGIONS:
                    if state.region_owner[r] == "anarchist":
                        state.govt_food -= cost
                        state.govt_hand.remove(card)
                        attack = state.garrisons[r] + card["value"] + random.randint(1, 6) + random.randint(1, 6)
                        defend = state.revealed_cells[r] + random.randint(1, 6) + random.randint(1, 6)
                        state.log.append(f"  Played {card['name']} — counterattacking {r} (ATK {attack} vs DEF {defend})")
                        if attack > defend:
                            state.revealed_cells[r] = max(0, state.revealed_cells[r] - 1)
                            state.garrisons[r] += 1
                            state.update_region_control(r)
                        played_any = True
                        break
                break

            elif card["effect"] == "food_and_garrison" and cost <= state.govt_food:
                state.govt_food -= cost
                state.govt_hand.remove(card)
                state.govt_food += card["value"]
                weakest = min([r for r in REGIONS if state.region_owner[r] == "govt"],
                            key=lambda r: state.garrisons[r], default=None)
                if weakest:
                    state.garrisons[weakest] += 1
                state.log.append(f"  Played {card['name']} — +{card['value']} food, +1 garrison")
                played_any = True
                break

            elif card["effect"] == "paris_points" and cost <= state.govt_food:
                if state.region_owner["Paris"] == "govt":
                    state.govt_food -= cost
                    state.govt_hand.remove(card)
                    state.govt_points += card["value"]
                    state.log.append(f"  Played {card['name']} — Paris rally! +{card['value']} pts ({state.govt_points} total)")
                    played_any = True
                    break

            elif card["effect"] == "block_placement" and cost <= state.govt_food:
                # Curfew on region with most cells
                target = max(REGIONS.keys(), key=lambda r: state.hidden_cells[r] + state.revealed_cells[r])
                state.govt_food -= cost
                state.govt_hand.remove(card)
                state.curfew[target] = card["value"]
                state.log.append(f"  Played {card['name']} — curfew in {target} for {card['value']} turns")
                played_any = True
                break

    # Trim hand
    while len(state.govt_hand) > 7:
        state.govt_hand.pop(0)

    state.log.append(f"  End: {state.govt_food} food, {state.govt_points} pts, "
                     f"hand: {len(state.govt_hand)} cards")


# ──────────────────────────────────────────────────────────
# MAP VISUALIZATION
# ──────────────────────────────────────────────────────────

def render_map(state: GameState):
    """Render the game map using matplotlib."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
        from matplotlib.patches import FancyBboxPatch
    except ImportError:
        print("matplotlib not installed — skipping map render")
        return

    fig, ax = plt.subplots(1, 1, figsize=(12, 10))
    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(-0.05, 1.05)
    ax.set_aspect('equal')
    ax.set_facecolor('#f5f0e1')
    fig.patch.set_facecolor('#2b2b2b')

    # Title
    ax.set_title(f"LA PROPAGANDE PAR LE FAIT — Turn {state.turn}\n"
                 f"Anarchist: {state.anarchist_points} pts / {state.anarchist_food} food   |   "
                 f"Government: {state.govt_points} pts / {state.govt_food} food",
                 fontsize=14, fontweight='bold', color='white', pad=20)

    # Draw France outline (simplified)
    france_x = [0.45, 0.55, 0.70, 0.82, 0.85, 0.78, 0.65, 0.58, 0.55, 0.48,
                0.35, 0.22, 0.10, 0.08, 0.12, 0.18, 0.25, 0.35, 0.45]
    france_y = [0.95, 0.92, 0.85, 0.70, 0.55, 0.40, 0.22, 0.10, 0.08, 0.10,
                0.12, 0.15, 0.25, 0.40, 0.55, 0.65, 0.72, 0.82, 0.95]
    ax.fill(france_x, france_y, color='#e8dcc8', edgecolor='#8b7355', linewidth=2, zorder=1)

    # Draw connections
    drawn_edges = set()
    for name, data in REGIONS.items():
        for neighbor in data["neighbors"]:
            edge = tuple(sorted([name, neighbor]))
            if edge not in drawn_edges:
                drawn_edges.add(edge)
                nx, ny = REGIONS[neighbor]["x"], REGIONS[neighbor]["y"]
                ax.plot([data["x"], nx], [data["y"], ny],
                       color='#8b7355', linewidth=1, alpha=0.4, zorder=2)

    # Draw regions
    for name, data in REGIONS.items():
        x, y = data["x"], data["y"]
        owner = state.region_owner[name]
        garrison = state.garrisons[name]
        hidden = state.hidden_cells[name]
        revealed = state.revealed_cells[name]
        food = state.get_region_food(name)

        # Region circle color
        if owner == "anarchist":
            color = '#1a1a1a'
            edge_color = '#cc0000'
            text_color = 'white'
        elif state.paralyzed[name] > 0:
            color = '#888888'
            edge_color = '#444444'
            text_color = 'white'
        else:
            color = '#003366'
            edge_color = '#0055aa'
            text_color = 'white'

        # Main circle
        circle = plt.Circle((x, y), 0.065, facecolor=color,
                           edgecolor=edge_color, linewidth=3, zorder=5)
        ax.add_patch(circle)

        # Region name
        ax.text(x, y + 0.025, name, ha='center', va='center',
               fontsize=9, fontweight='bold', color=text_color, zorder=6)

        # Food icon
        food_str = f"{'🍞' * food}" if food <= 5 else f"🍞x{food}"
        ax.text(x, y - 0.005, food_str, ha='center', va='center',
               fontsize=7, zorder=6)

        # Garrison count
        if garrison > 0:
            ax.text(x - 0.04, y - 0.025, f"⚔{garrison}", ha='center', va='center',
                   fontsize=8, color='#4488ff', zorder=6)

        # Cell indicators
        if revealed > 0:
            ax.text(x + 0.04, y - 0.025, f"Ⓐ{revealed}", ha='center', va='center',
                   fontsize=8, color='#ff3333', zorder=6)

        # Hidden cell tokens (face-down — shown as ? to represent uncertainty)
        if hidden > 0:
            ax.text(x, y - 0.045, f"[?x{hidden}]", ha='center', va='center',
                   fontsize=7, color='#ffaa00', zorder=6)

        # Status effects
        if state.paralyzed[name] > 0:
            ax.text(x, y + 0.055, "PARALYZED", ha='center', va='center',
                   fontsize=6, color='yellow', fontweight='bold', zorder=6)
        if state.curfew[name] > 0:
            ax.text(x, y + 0.055, "CURFEW", ha='center', va='center',
                   fontsize=6, color='orange', fontweight='bold', zorder=6)
        if state.food_halved[name] > 0:
            ax.text(x, y + 0.055, "SABOTAGED", ha='center', va='center',
                   fontsize=6, color='#ff6600', fontweight='bold', zorder=6)

        # Frontline marker
        if data.get("frontline"):
            ax.text(x, y - 0.075, "FRONTLINE", ha='center', va='center',
                   fontsize=6, color='#ff4444', fontweight='bold',
                   bbox=dict(boxstyle='round,pad=0.1', facecolor='#440000', alpha=0.8),
                   zorder=6)

    # Legend
    legend_items = [
        mpatches.Patch(color='#003366', label='Government controlled'),
        mpatches.Patch(color='#1a1a1a', label='Anarchist controlled'),
        mpatches.Patch(color='#888888', label='Paralyzed (strike)'),
    ]
    ax.legend(handles=legend_items, loc='lower left', fontsize=8,
             facecolor='#2b2b2b', edgecolor='#555555', labelcolor='white')

    # Turn indicator
    if state.turn >= 5:
        ax.text(0.95, 0.02, "⚠ WWI DRAIN ACTIVE", ha='right', va='bottom',
               fontsize=10, color='#ff4444', fontweight='bold',
               transform=ax.transAxes)

    ax.set_xticks([])
    ax.set_yticks([])

    output_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(output_dir, f"game_turn_{state.turn:02d}.png")
    plt.savefig(path, dpi=150, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    return path


# ──────────────────────────────────────────────────────────
# GAME LOOP
# ──────────────────────────────────────────────────────────

def run_game(max_turns=30, verbose=True):
    state = GameState()

    # Anarchist initial placement: 3 hidden cells
    starting_regions = random.sample(list(REGIONS.keys()), 3)
    state.log.append("GAME START")
    state.log.append(f"Anarchist places hidden cells in: {', '.join(starting_regions)}")
    for r in starting_regions:
        state.place_hidden_cell(r)

    # Render initial map
    render_map(state)

    for turn in range(1, max_turns + 1):
        state.turn = turn

        # Tick down temporary effects
        state.tick_timers()

        # Anarchist turn
        anarchist_ai_turn(state)

        # Check winner
        winner = state.get_winner()
        if winner:
            break

        # Government turn
        government_ai_turn(state)

        # WWI drain
        state.ww1_drain()

        # Render map every turn
        render_map(state)

        # Check winner
        winner = state.get_winner()
        if winner:
            break

    # Final
    state.log.append(f"\n{'='*50}")
    if winner:
        state.log.append(f"  {'ANARCHIST' if winner == 'anarchist' else 'GOVERNMENT'} WINS!")
    else:
        winner = "anarchist" if state.anarchist_points > state.govt_points else "govt"
        state.log.append(f"  Time's up! {'ANARCHIST' if winner == 'anarchist' else 'GOVERNMENT'} wins on points!")
    state.log.append(f"  Final: Anarchist {state.anarchist_points} pts vs Government {state.govt_points} pts")
    state.log.append(f"{'='*50}")

    # Render final map
    render_map(state)

    if verbose:
        print("\n".join(state.log))

    return state


if __name__ == "__main__":
    print("Running game simulation...\n")
    state = run_game(max_turns=20)
    print(f"\nMaps saved to anarchy_game/game_turn_XX.png")
