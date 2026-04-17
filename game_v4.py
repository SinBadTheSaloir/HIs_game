"""
La Propagande par le Fait v4 — Token & Zone System
People are the board. Both sides kill civilians. The death toll is the point.

v4.1: Suspicion, Tension, Network bonus, Safe Houses
"""

import random
import math

# ──────────────────────────────────────────────────────────
# REGIONS
# ──────────────────────────────────────────────────────────

REGIONS = {
    "Paris":      {"pop": 12, "x": 0.48, "y": 0.62, "neighbors": ["Lille", "Nantes", "Lyon", "Bordeaux"], "rural": False},
    "Lyon":       {"pop": 8,  "x": 0.55, "y": 0.38, "neighbors": ["Paris", "Marseille", "Strasbourg", "Toulouse"], "rural": False},
    "Marseille":  {"pop": 6,  "x": 0.55, "y": 0.18, "neighbors": ["Lyon", "Toulouse"], "coastal": True, "rural": False},
    "Bordeaux":   {"pop": 6,  "x": 0.25, "y": 0.30, "neighbors": ["Paris", "Nantes", "Toulouse"], "coastal": True, "rural": False},
    "Lille":      {"pop": 8,  "x": 0.50, "y": 0.82, "neighbors": ["Paris", "Strasbourg"], "rural": False},
    "Toulouse":   {"pop": 4,  "x": 0.38, "y": 0.18, "neighbors": ["Bordeaux", "Marseille", "Lyon"], "rural": True},
    "Nantes":     {"pop": 4,  "x": 0.18, "y": 0.55, "neighbors": ["Paris", "Bordeaux"], "coastal": True, "rural": True},
    "Strasbourg": {"pop": 6,  "x": 0.78, "y": 0.65, "neighbors": ["Lille", "Lyon"], "rural": False},
}

WINNING_SCORE = 999   # no mid-game point win — game always goes to end
MAX_TURNS = 20
HAND_LIMIT = 5
DRAW_PER_TURN = 2
ACTIONS_PER_TURN = 3
JAIL_DURATION = 2
TENSION_THRESHOLD = 3   # tension hits this → auto-radicalize
SAFE_HOUSE_DURATION = 2


# ──────────────────────────────────────────────────────────
# CARDS
# ──────────────────────────────────────────────────────────

ANARCHIST_CARDS = [
    # Influence (5) — no suspicion raised
    {"name": "Underground Press",      "type": "influence", "actions": 1, "desc": "Newspapers, pamphlets, whispered truths"},
    {"name": "Louise Michel Speaks",   "type": "influence", "actions": 1, "desc": "The Red Virgin rallied thousands"},
    {"name": "Mutual Aid",             "type": "influence", "actions": 1, "desc": "Kropotkin's cooperative networks"},
    {"name": "Faure's Tour",           "type": "influence", "actions": 1, "desc": "Lectures that crossed France"},
    {"name": "War Weariness",          "type": "influence", "actions": 1, "desc": "The war drags on. People stop believing."},
    # Attack (4) — raises suspicion
    {"name": "Bombing",                "type": "attack",    "actions": 1, "desc": "Dynamite at the doorstep of power"},
    {"name": "Cafe Bomb",              "type": "attack",    "actions": 1, "desc": "There are no innocents — Emile Henry"},
    {"name": "Assassination",          "type": "attack",    "actions": 2, "desc": "A dagger for the President"},
    {"name": "General Strike",         "type": "attack",    "actions": 2, "desc": "The city stops. Everything stops."},
    # Takeover (2)
    {"name": "Uprising",               "type": "takeover",  "actions": 2, "desc": "The people rise"},
    {"name": "Declare the Commune",    "type": "takeover",  "actions": 3, "desc": "Paris belongs to the people"},
    # Utility (1) — NEW: safe house
    {"name": "Safe House",             "type": "influence", "actions": 1, "desc": "They will not find us here"},
    # Reaction (1)
    {"name": "Martyrdom",              "type": "reaction",  "actions": 0, "desc": "Every death feeds the cause"},
]

GOVERNMENT_CARDS = [
    # Control (5)
    {"name": "Patriotic Rally",        "type": "control",   "actions": 1, "desc": "The flag still means something"},
    {"name": "Church Support",         "type": "control",   "actions": 1, "desc": "God favors order"},
    {"name": "Prefect System",         "type": "control",   "actions": 1, "desc": "The state sees everything"},
    {"name": "Censorship Bureau",      "type": "control",   "actions": 1, "desc": "Anastasie and her scissors"},
    {"name": "Bread Subsidies",        "type": "control",   "actions": 1, "desc": "Feed them and they forget"},
    # Force (5)
    {"name": "Raid",                   "type": "force",     "actions": 1, "desc": "Kick in doors, hope for the best"},
    {"name": "Lois Scelerates",        "type": "force",     "actions": 2, "desc": "The Villainous Laws"},
    {"name": "Clemenceau's Iron Fist", "type": "force",     "actions": 2, "desc": "France's top cop"},
    {"name": "Conscription",           "type": "force",     "actions": 2, "desc": "The war machine eats the young"},
    {"name": "Execute a Prisoner",     "type": "force",     "actions": 1, "desc": "The guillotine falls"},
    # Force multiplier (1)
    {"name": "Reward Poster",          "type": "force_mult","actions": 0, "desc": "A waiter recognized Ravachol"},
    # Reaction (1)
    {"name": "Counterattack",          "type": "reaction",  "actions": 0, "desc": "Versailles marches"},
]


def build_deck(card_templates, copies=2):
    deck = []
    for card in card_templates:
        for _ in range(copies):
            deck.append(dict(card))
    random.shuffle(deck)
    return deck


# ──────────────────────────────────────────────────────────
# CITY STATE
# ──────────────────────────────────────────────────────────

class CityState:
    def __init__(self, name, population):
        self.name = name
        self.street = population
        self.loyal = 0
        self.underground = 0
        self.radicalized = 0
        self.jail = []
        self.dead = 0
        self.dead_by_anarchist = 0
        self.dead_by_government = 0
        self.locked_down = 0
        self.lois_revealed = False

        # NEW MECHANICS
        self.suspicion = 0       # 0-5, govt can only raid at >= 2
        self.tension = 0         # goes up with raids, at 3 → auto-radicalize
        self.safe_house = 0      # turns remaining of safe house protection

    @property
    def total_alive(self):
        return self.street + self.loyal + self.underground + len(self.jail)

    @property
    def jail_count(self):
        return len(self.jail)

    def controller(self):
        if self.underground > self.loyal:
            return "anarchist"
        return "govt"

    def process_jail(self, current_turn):
        released = 0
        remaining = []
        for jailed_turn in self.jail:
            if current_turn - jailed_turn >= JAIL_DURATION:
                released += 1
            else:
                remaining.append(jailed_turn)
        self.jail = remaining
        self.street += released
        return released

    def tick_suspicion(self):
        """Suspicion decays by 1 per turn, min 0. Radicalized tokens add 1."""
        if self.radicalized > 0:
            self.suspicion = min(5, self.suspicion + 1)
        self.suspicion = max(0, self.suspicion - 1)

    def tick_tension(self):
        """If tension hits threshold, auto-radicalize 2 street → underground."""
        radicalized = 0
        if self.tension >= TENSION_THRESHOLD:
            moved = min(2, self.street)
            self.street -= moved
            self.underground += moved
            radicalized = moved
            self.tension = 0  # reset
        return radicalized

    def tick_safe_house(self):
        if self.safe_house > 0:
            self.safe_house -= 1

    def add_suspicion(self, amount):
        self.suspicion = min(5, self.suspicion + amount)

    def add_tension(self, amount):
        self.tension += amount

    def to_dict(self, side):
        d = {
            "name": self.name,
            "street": self.street,
            "loyal": self.loyal,
            "jail": len(self.jail),
            "dead": self.dead,
            "dead_by_anarchist": self.dead_by_anarchist,
            "dead_by_government": self.dead_by_government,
            "total_alive": self.total_alive,
            "controller": self.controller(),
            "locked_down": self.locked_down > 0,
            "radicalized": self.radicalized,
            "suspicion": self.suspicion,
            "tension": self.tension,
            "safe_house": self.safe_house > 0,
        }
        if side == "anarchist":
            d["underground"] = self.underground
        else:
            d["underground"] = None
            d["missing"] = REGIONS[self.name]["pop"] - self.street - self.loyal - len(self.jail) - self.dead
        return d


# ──────────────────────────────────────────────────────────
# GAME STATE
# ──────────────────────────────────────────────────────────

class GameState:
    def __init__(self):
        self.turn = 0
        self.anarchist_points = 0
        self.govt_points = 0
        self.phase = "action"
        self.current_player = "anarchist"
        self.actions_remaining = ACTIONS_PER_TURN

        # Cities
        self.cities = {}
        for name, data in REGIONS.items():
            self.cities[name] = CityState(name, data["pop"])

        # Starting positions — anarchist gets a quiet foothold
        self.cities["Paris"].street -= 5
        self.cities["Paris"].underground = 3
        self.cities["Paris"].loyal = 2
        self.cities["Lyon"].street -= 3
        self.cities["Lyon"].underground = 1
        self.cities["Lyon"].loyal = 2
        # Other cities: only 1 loyal (weaker govt start)
        for name in REGIONS:
            if name not in ("Paris", "Lyon"):
                city = self.cities[name]
                loyal_count = min(1, city.street)
                city.street -= loyal_count
                city.loyal += loyal_count

        # Decks and hands
        self.anarchist_deck = build_deck(ANARCHIST_CARDS, copies=2)
        self.govt_deck = build_deck(GOVERNMENT_CARDS, copies=2)
        self.anarchist_hand = [self.anarchist_deck.pop() for _ in range(4)]
        self.govt_hand = [self.govt_deck.pop() for _ in range(3)]
        self.anarchist_discard = []
        self.govt_discard = []

        # Death tracking
        self.total_dead = 0
        self.dead_by_anarchist = 0
        self.dead_by_government = 0
        self.death_log = []

        # Commune tracker
        self.commune_declared = False
        self.commune_turns_held = 0

        # Pending reaction
        self.pending_reaction = None

        # Reward poster active
        self.reward_poster_city = None

        # Turn log
        self.log = []

        # Prefect intel
        self.prefect_intel = set()

    def add_log(self, msg):
        self.log.append({"turn": self.turn, "msg": msg})

    def get_network_bonus(self, city_name):
        """Count adjacent cities that also have underground tokens."""
        count = 0
        for neighbor in REGIONS[city_name]["neighbors"]:
            if self.cities[neighbor].underground > 0:
                count += 1
        return min(count, 3)  # cap at 3 bonus

    def kill_token(self, city_name, zone, count, blame, cause):
        city = self.cities[city_name]
        actual = 0
        for _ in range(count):
            if zone == "street" and city.street > 0:
                city.street -= 1
                actual += 1
            elif zone == "loyal" and city.loyal > 0:
                city.loyal -= 1
                actual += 1
            elif zone == "underground" and city.underground > 0:
                city.underground -= 1
                if city.radicalized > 0:
                    city.radicalized -= 1
                actual += 1
            elif zone == "any":
                if city.street > 0:
                    city.street -= 1
                    actual += 1
                elif city.loyal > 0:
                    city.loyal -= 1
                    actual += 1
                elif city.underground > 0:
                    city.underground -= 1
                    if city.radicalized > 0:
                        city.radicalized -= 1
                    actual += 1

        city.dead += actual
        self.total_dead += actual
        if blame == "anarchist":
            city.dead_by_anarchist += actual
            self.dead_by_anarchist += actual
        else:
            city.dead_by_government += actual
            self.dead_by_government += actual

        if actual > 0:
            self.death_log.append({
                "turn": self.turn, "city": city_name,
                "cause": cause, "side": blame, "count": actual,
            })
        return actual

    def move_to_jail(self, city_name, zone, count):
        city = self.cities[city_name]
        actual = 0
        for _ in range(count):
            if zone == "underground" and city.underground > 0:
                city.underground -= 1
                if city.radicalized > 0:
                    city.radicalized -= 1
                city.jail.append(self.turn)
                actual += 1
            elif zone == "loyal" and city.loyal > 0:
                city.loyal -= 1
                city.jail.append(self.turn)
                actual += 1
        return actual

    def draw_cards(self, side, count=1):
        if side == "anarchist":
            deck, hand, discard = self.anarchist_deck, self.anarchist_hand, self.anarchist_discard
        else:
            deck, hand, discard = self.govt_deck, self.govt_hand, self.govt_discard

        drawn = []
        for _ in range(count):
            if len(hand) >= HAND_LIMIT:
                break
            if not deck:
                deck.extend(discard)
                discard.clear()
                random.shuffle(deck)
                if side == "anarchist":
                    self.anarchist_deck = deck
                else:
                    self.govt_deck = deck
            if deck:
                card = deck.pop()
                hand.append(card)
                drawn.append(card)
        return drawn

    def discard_card(self, side, card_index):
        if side == "anarchist":
            if 0 <= card_index < len(self.anarchist_hand):
                card = self.anarchist_hand.pop(card_index)
                self.anarchist_discard.append(card)
                return card
        else:
            if 0 <= card_index < len(self.govt_hand):
                card = self.govt_hand.pop(card_index)
                self.govt_discard.append(card)
                return card
        return None

    def get_raid_target(self, city_name):
        city = self.cities[city_name]
        total = city.total_alive
        if total == 0:
            return 1
        ratio = city.underground / total
        if ratio < 0.20:
            return 1
        elif ratio < 0.35:
            return 2
        elif ratio < 0.50:
            return 3
        elif ratio < 0.65:
            return 4
        elif ratio < 0.80:
            return 5
        else:
            return 6

    def roll_raid(self, city_name):
        target = self.get_raid_target(city_name)
        roll = random.randint(1, 6)
        return roll, target, roll <= target

    def score_phase(self):
        a_cities = 0
        g_cities = 0
        for name, city in self.cities.items():
            if city.controller() == "anarchist":
                a_cities += 1
            else:
                g_cities += 1
        return a_cities, g_cities

    def jail_phase(self):
        total_released = 0
        for city in self.cities.values():
            released = city.process_jail(self.turn)
            total_released += released
        return total_released

    def tick_phase(self):
        """Process suspicion decay, tension triggers, safe house timers."""
        tension_events = []
        for name, city in self.cities.items():
            city.tick_suspicion()
            radicalized = city.tick_tension()
            if radicalized > 0:
                tension_events.append((name, radicalized))
            city.tick_safe_house()
        return tension_events

    def check_win(self):
        if self.commune_declared and self.commune_turns_held >= 2:
            return "anarchist", "The Commune holds. Paris is free."

        if self.turn >= MAX_TURNS:
            a_cities = 0
            g_cities = 0
            for city in self.cities.values():
                if city.controller() == "anarchist":
                    a_cities += 1
                else:
                    g_cities += 1
            self.anarchist_points += a_cities * 3
            self.govt_points += g_cities * 3
            if self.anarchist_points > self.govt_points:
                return "anarchist", f"The struggle ends. Anarchist controls {a_cities} cities."
            elif self.govt_points > self.anarchist_points:
                return "govt", f"Order prevails. Government holds {g_cities} cities."
            else:
                return "govt", "A draw — the state endures by default."
        return None, None

    def start_turn(self):
        self.turn += 1
        self.actions_remaining = ACTIONS_PER_TURN

        self.draw_cards(self.current_player, DRAW_PER_TURN)

        for city in self.cities.values():
            if city.locked_down > 0:
                city.locked_down -= 1

        if self.commune_declared:
            if self.cities["Paris"].controller() == "anarchist":
                self.commune_turns_held += 1
            else:
                self.commune_declared = False
                self.commune_turns_held = 0

    def end_turn(self):
        # Score phase (display only)
        a_cities, g_cities = self.score_phase()
        self.add_log(f"Control: Anarchist holds {a_cities}, Government holds {g_cities}")

        # Jail phase
        released = self.jail_phase()
        if released:
            self.add_log(f"{released} token(s) released from jail (neutral)")

        # Tick phase: suspicion decay, tension triggers, safe houses
        tension_events = self.tick_phase()
        for city_name, count in tension_events:
            self.add_log(f"TENSION BOILS OVER in {city_name}: {count} people radicalized by government overreach!")

        # Check win
        winner, reason = self.check_win()
        if winner:
            self.phase = "game_over"
            return winner, reason

        # Switch player
        if self.current_player == "anarchist":
            self.current_player = "govt"
        else:
            self.current_player = "anarchist"

        self.start_turn()
        return None, None

    def get_hand(self, side):
        if side == "anarchist":
            return self.anarchist_hand
        return self.govt_hand

    def to_dict(self, side):
        cities = {}
        for name, city in self.cities.items():
            cities[name] = city.to_dict(side)

        hand = []
        for i, c in enumerate(self.get_hand(side)):
            hand.append({"index": i, "name": c["name"], "type": c["type"],
                         "actions": c["actions"], "desc": c["desc"]})

        return {
            "turn": self.turn,
            "current_player": self.current_player,
            "actions_remaining": self.actions_remaining,
            "side": side,
            "anarchist_points": self.anarchist_points,
            "govt_points": self.govt_points,
            "winning_score": WINNING_SCORE,
            "max_turns": MAX_TURNS,
            "hand": hand,
            "cities": cities,
            "regions": {n: {"x": d["x"], "y": d["y"], "neighbors": d["neighbors"],
                            "rural": d.get("rural", False), "coastal": d.get("coastal", False)}
                        for n, d in REGIONS.items()},
            "total_dead": self.total_dead,
            "dead_by_anarchist": self.dead_by_anarchist,
            "dead_by_government": self.dead_by_government,
            "death_log": self.death_log[-10:],
            "log": self.log[-20:],
            "commune_declared": self.commune_declared,
            "commune_turns_held": self.commune_turns_held,
            "phase": self.phase,
            "pending_reaction": self.pending_reaction,
            "reward_poster_city": self.reward_poster_city,
            "prefect_intel": list(self.prefect_intel) if side == "govt" else [],
        }


# ──────────────────────────────────────────────────────────
# CARD EXECUTION — ANARCHIST
# ──────────────────────────────────────────────────────────

def execute_anarchist_card(state: GameState, card_name: str, target_city: str, extra=None):
    city = state.cities.get(target_city)

    if card_name == "Underground Press":
        if not city:
            return False, "Pick a city", None
        if city.locked_down > 0:
            return False, f"{target_city} is locked down", None
        # Network bonus: +1 recruit per adjacent city with underground
        bonus = state.get_network_bonus(target_city)
        moved = min(2 + bonus, city.street)
        city.street -= moved
        city.underground += moved
        msg = f"Underground Press in {target_city}: {moved} recruited"
        if bonus > 0:
            msg += f" (network bonus +{bonus})"
        state.add_log(msg)
        # Influence cards do NOT raise suspicion
        return True, msg, None

    elif card_name == "Louise Michel Speaks":
        if not city:
            return False, "Pick a city", None
        if city.locked_down > 0:
            return False, f"{target_city} is locked down", None
        radicalized = 0
        if city.underground > city.radicalized:
            city.radicalized += 1
            radicalized = 1
        recruited = 0
        bonus = state.get_network_bonus(target_city)
        to_recruit = 1 + bonus
        recruited = min(to_recruit, city.street)
        city.street -= recruited
        city.underground += recruited
        msg = f"Louise Michel in {target_city}: {radicalized} radicalized, {recruited} recruited"
        state.add_log(msg)
        # Radicalized tokens are visible → suspicion +1
        if radicalized > 0:
            city.add_suspicion(1)
        return True, msg, None

    elif card_name == "Mutual Aid":
        if not city:
            return False, "Pick a city", None
        if extra and extra.get("action") == "jailbreak":
            if len(city.jail) > 0:
                city.jail.pop(0)
                city.underground += 1
                state.add_log(f"Mutual Aid: 1 freed from jail in {target_city} → underground")
                return True, f"Jailbreak in {target_city}", None
            return False, "No one in jail there", None
        else:
            to_city_name = extra.get("to") if extra else None
            if not to_city_name or to_city_name not in state.cities:
                return False, "Pick destination city", None
            if to_city_name not in REGIONS[target_city]["neighbors"]:
                return False, f"{to_city_name} is not adjacent to {target_city}", None
            count = min(2, city.underground)
            city.underground -= count
            rad_moved = min(count, city.radicalized)
            city.radicalized -= rad_moved
            state.cities[to_city_name].underground += count
            state.cities[to_city_name].radicalized += rad_moved
            state.add_log(f"Mutual Aid: {count} moved from {target_city} → {to_city_name}")
            return True, f"Moved {count} underground", None

    elif card_name == "Faure's Tour":
        cities_list = extra.get("cities", []) if extra else []
        if len(cities_list) < 1:
            return False, "Pick up to 3 cities", None
        count = 0
        for cname in cities_list[:3]:
            c = state.cities.get(cname)
            if c and c.street > 0 and c.locked_down <= 0:
                c.street -= 1
                c.underground += 1
                count += 1
        state.add_log(f"Faure's Tour: recruited 1 in {', '.join(cities_list[:3])}")
        return True, f"Faure recruits in {count} cities", None

    elif card_name == "War Weariness":
        if not city:
            return False, "Pick a city", None
        moved = min(2, city.loyal)
        city.loyal -= moved
        city.street += moved
        state.add_log(f"War Weariness in {target_city}: {moved} loyalists lose faith")
        return True, f"{moved} disillusioned in {target_city}", None

    elif card_name == "Safe House":
        if not city:
            return False, "Pick a city", None
        city.safe_house = SAFE_HOUSE_DURATION
        state.add_log(f"Safe House established in {target_city} — protected for {SAFE_HOUSE_DURATION} turns")
        return True, f"Safe house in {target_city}", None

    elif card_name == "Bombing":
        if not city:
            return False, "Pick a city", None
        if city.locked_down > 0:
            return False, f"{target_city} is locked down", None
        killed = state.kill_token(target_city, "loyal", 1, "anarchist", "bombing")
        bonus = state.get_network_bonus(target_city)
        moved = min(2 + bonus, city.street)
        city.street -= moved
        city.underground += moved
        # RAISES SUSPICION
        city.add_suspicion(2)
        msg = f"Bombing in {target_city}: {killed} loyalist killed, {moved} radicalized"
        state.add_log(msg)
        if killed > 0:
            return True, msg, {"type": "martyrdom_check", "city": target_city, "deaths": killed}
        return True, msg, None

    elif card_name == "Cafe Bomb":
        if not city:
            return False, "Pick a city", None
        if city.locked_down > 0:
            return False, f"{target_city} is locked down", None
        killed = state.kill_token(target_city, "street", 1, "anarchist", "cafe bombing")
        if killed == 0:
            killed = state.kill_token(target_city, "any", 1, "anarchist", "cafe bombing")
        moved = city.street
        city.street = 0
        city.underground += moved
        # BIG suspicion
        city.add_suspicion(3)
        msg = f"Cafe Bomb in {target_city}: {killed} civilian killed, {moved} turned by horror"
        state.add_log(msg)
        return True, msg, {"type": "martyrdom_check", "city": target_city, "deaths": killed}

    elif card_name == "Assassination":
        if not city:
            return False, "Pick a city", None
        if city.loyal == 0:
            if city.underground > 0:
                state.move_to_jail(target_city, "underground", 1)
                city.add_suspicion(2)
                state.add_log(f"Assassination attempt in {target_city} FAILED — agent exposed")
                return True, "Assassination failed", None
            return False, "No targets", None
        killed = state.kill_token(target_city, "loyal", 1, "anarchist", "assassination")
        collateral = state.kill_token(target_city, "street", 1, "anarchist", "assassination crossfire")
        city.add_suspicion(3)
        state.add_log(f"Assassination in {target_city}: official killed, {collateral} bystander dead")
        return True, f"Assassination in {target_city}", {"type": "martyrdom_check", "city": target_city, "deaths": killed + collateral}

    elif card_name == "General Strike":
        if not city:
            return False, "Pick a city", None
        city.locked_down = 2
        moved = min(2, city.street)
        city.street -= moved
        city.underground += moved
        city.add_suspicion(1)
        state.add_log(f"General Strike in {target_city}: locked down, {moved} join the cause")
        return True, f"Strike in {target_city}", None

    elif card_name == "Uprising":
        if not city:
            return False, "Pick a city", None
        if city.underground <= city.loyal + city.street:
            city.add_suspicion(3)
            state.add_log(f"Uprising in {target_city} FAILED")
            jailed = state.move_to_jail(target_city, "underground", city.radicalized)
            city.radicalized = 0
            return True, f"Uprising failed, {jailed} arrested", None
        state.pending_reaction = {"type": "counterattack", "city": target_city, "card": "Uprising"}
        city.add_suspicion(5)
        state.add_log(f"Uprising in {target_city}!")
        return True, f"Uprising in {target_city}!", {"type": "counterattack_window", "city": target_city}

    elif card_name == "Declare the Commune":
        if target_city != "Paris":
            return False, "The Commune can only be declared in Paris", None
        city = state.cities["Paris"]
        if city.underground == 0:
            return False, "No underground presence in Paris", None
        state.commune_declared = True
        state.commune_turns_held = 0
        state.anarchist_points += 3
        jailed = state.move_to_jail("Paris", "loyal", city.loyal)
        state.pending_reaction = {"type": "counterattack", "city": "Paris", "card": "Declare the Commune"}
        state.add_log(f"THE COMMUNE IS DECLARED! {jailed} loyalists detained.")
        return True, "The Commune is declared!", {"type": "counterattack_window", "city": "Paris"}

    return False, f"Unknown card: {card_name}", None


def resolve_uprising(state: GameState, city_name: str):
    city = state.cities[city_name]
    if city.underground > city.loyal + city.street:
        jailed = state.move_to_jail(city_name, "loyal", city.loyal)
        state.anarchist_points += 2
        state.add_log(f"Uprising succeeds in {city_name}! +2 pts. {jailed} loyalists captured.")
        return True
    else:
        jailed = state.move_to_jail(city_name, "underground", city.radicalized)
        city.radicalized = 0
        state.add_log(f"Uprising in {city_name} crushed. {jailed} arrested.")
        return False


# ──────────────────────────────────────────────────────────
# CARD EXECUTION — GOVERNMENT
# ──────────────────────────────────────────────────────────

def execute_government_card(state: GameState, card_name: str, target_city: str, extra=None):
    city = state.cities.get(target_city)

    if card_name == "Patriotic Rally":
        if not city:
            return False, "Pick a city", None
        if city.radicalized > 0:
            return False, f"Can't rally in {target_city} — visible anarchists", None
        moved = min(3, city.street)
        city.street -= moved
        city.loyal += moved
        state.add_log(f"Patriotic Rally in {target_city}: {moved} rally to the flag")
        return True, f"{moved} loyal in {target_city}", None

    elif card_name == "Church Support":
        if not city:
            return False, "Pick a city", None
        if not REGIONS[target_city].get("rural", False):
            return False, f"{target_city} is not rural", None
        moved = min(2, city.street)
        city.street -= moved
        city.loyal += moved
        state.add_log(f"Church Support in {target_city}: {moved} guided by the priest")
        return True, f"{moved} loyal in {target_city}", None

    elif card_name == "Prefect System":
        if not city:
            return False, "Pick a city", None
        state.prefect_intel.add(target_city)
        city.lois_revealed = True
        # Also raises suspicion by 1 (investigation draws attention)
        city.add_suspicion(1)
        underground = city.underground
        radicalized = city.radicalized
        state.add_log(f"Prefect intel on {target_city}: {underground} underground ({radicalized} radicalized)")
        return True, f"Intel: {target_city} has {underground} underground", None

    elif card_name == "Censorship Bureau":
        hand = state.anarchist_hand
        if not hand:
            return False, "Anarchist has no cards", None
        discard_idx = extra.get("discard_index", 0) if extra else 0
        if 0 <= discard_idx < len(hand):
            card = hand.pop(discard_idx)
            state.anarchist_discard.append(card)
            state.add_log(f"Censorship: confiscated '{card['name']}'")
            return True, f"Confiscated {card['name']}", None
        return False, "Invalid card index", None

    elif card_name == "Bread Subsidies":
        if not city:
            return False, "Pick a city", None
        if target_city not in state.prefect_intel:
            return False, f"No intel on {target_city} — use Prefect System first", None
        moved = min(2, city.underground)
        city.underground -= moved
        rad_lost = min(moved, city.radicalized)
        city.radicalized -= rad_lost
        city.street += moved
        state.add_log(f"Bread Subsidies in {target_city}: {moved} return to neutral")
        return True, f"{moved} de-radicalized in {target_city}", None

    elif card_name == "Raid":
        if not city:
            return False, "Pick a city", None
        if city.locked_down > 0:
            return False, f"{target_city} is locked down", None
        # SUSPICION CHECK: can only raid if suspicion >= 2
        if city.suspicion < 2:
            return False, f"Not enough suspicion in {target_city} (need 2, have {city.suspicion})", None
        # SAFE HOUSE CHECK: all raids auto-miss
        if city.safe_house > 0:
            city.add_tension(1)
            city.suspicion = max(0, city.suspicion - 1)
            state.add_log(f"Raid in {target_city}: found nothing (safe house). Tension rises.")
            return True, f"Raid found nothing in {target_city}", None

        questions = extra.get("questions", 2) if extra else 2
        questions = max(1, min(3, questions))
        use_poster = extra.get("use_poster", False) if extra else False

        # TENSION: each raid adds tension
        city.add_tension(1)
        # Raid consumes suspicion
        city.suspicion = max(0, city.suspicion - 1)

        results = []
        for i in range(questions):
            if city.total_alive == 0:
                break
            if use_poster and i == 0 and state.reward_poster_city == target_city:
                if city.underground > 0:
                    state.move_to_jail(target_city, "underground", 1)
                    state.govt_points += 1
                    results.append({"roll": 0, "target": 0, "hit": True, "poster": True})
                    state.add_log(f"Raid {target_city}: informant identified anarchist — arrested!")
                else:
                    results.append({"roll": 0, "target": 0, "hit": False, "poster": True, "safe": True})
                    state.add_log(f"Raid {target_city}: informant says clean — spared")
                state.reward_poster_city = None
                continue

            roll, target, hit = state.roll_raid(target_city)
            if hit:
                jailed = state.move_to_jail(target_city, "underground", 1)
                if jailed:
                    state.govt_points += 1
                    state.add_log(f"Raid {target_city}: rolled {roll}/{target} — HIT! Arrested.")
                else:
                    state.add_log(f"Raid {target_city}: rolled {roll}/{target} — hit but nobody there")
                results.append({"roll": roll, "target": target, "hit": True})
            else:
                killed = state.kill_token(target_city, "street", 1, "govt", "raid (wrong person)")
                if killed == 0:
                    killed = state.kill_token(target_city, "loyal", 1, "govt", "raid (friendly fire)")
                radicalized = 0
                if city.street > 0:
                    city.street -= 1
                    city.underground += 1
                    radicalized = 1
                state.add_log(f"Raid {target_city}: rolled {roll}/{target} — MISS. Innocent killed. {radicalized} radicalized.")
                results.append({"roll": roll, "target": target, "hit": False})

        trigger = None
        misses = sum(1 for r in results if not r.get("hit"))
        if misses > 0:
            trigger = {"type": "martyrdom_check", "city": target_city, "deaths": misses}
        return True, f"Raid in {target_city}: {len(results)} questioned", trigger

    elif card_name == "Lois Scelerates":
        if not city:
            return False, "Pick a city", None
        if city.suspicion < 2:
            return False, f"Not enough suspicion in {target_city}", None
        underground = city.underground
        city.lois_revealed = True
        state.prefect_intel.add(target_city)
        arrests = extra.get("arrests", 2) if extra else 2
        arrests = min(arrests, city.underground, 2)
        jailed = state.move_to_jail(target_city, "underground", arrests)
        state.govt_points += jailed
        city.add_tension(2)  # heavy-handed
        for neighbor in REGIONS[target_city]["neighbors"]:
            nc = state.cities[neighbor]
            if nc.street > 0:
                nc.street -= 1
                nc.underground += 1
        state.add_log(f"Lois Scelerates in {target_city}: {jailed} arrested. Fear spreads.")
        return True, f"Lois Scelerates: {jailed} arrested", None

    elif card_name == "Clemenceau's Iron Fist":
        if not city:
            return False, "Pick a city", None
        jailed = state.move_to_jail(target_city, "underground", city.underground)
        city.radicalized = 0
        state.govt_points += jailed
        killed = state.kill_token(target_city, "street", 1, "govt", "Clemenceau's crackdown")
        city.add_tension(3)  # massive overreach
        state.add_log(f"Clemenceau in {target_city}: {jailed} arrested, {killed} civilian killed")
        trigger = None
        if killed > 0:
            trigger = {"type": "martyrdom_check", "city": target_city, "deaths": killed}
        return True, f"Iron Fist: {jailed} jailed, {killed} collateral", trigger

    elif card_name == "Conscription":
        total_drafted = 0
        for cname, c in state.cities.items():
            killed = state.kill_token(cname, "street", 1, "govt", "conscription (sent to war)")
            total_drafted += killed
            c.add_tension(1)  # people resent it
        state.govt_points += total_drafted
        state.add_log(f"Conscription: {total_drafted} drafted — sent to the front")
        return True, f"{total_drafted} conscripted", None

    elif card_name == "Execute a Prisoner":
        if not city:
            return False, "Pick a city", None
        if len(city.jail) == 0:
            return False, f"No prisoners in {target_city}", None
        city.jail.pop(0)
        city.dead += 1
        city.dead_by_government += 1
        state.total_dead += 1
        state.dead_by_government += 1
        state.death_log.append({
            "turn": state.turn, "city": target_city,
            "cause": "execution", "side": "govt", "count": 1
        })
        state.govt_points += 1
        city.add_tension(1)
        state.add_log(f"Execution in {target_city}. The guillotine falls.")
        return True, "Prisoner executed", {"type": "martyrdom_check", "city": target_city, "deaths": 1}

    elif card_name == "Reward Poster":
        if not city:
            return False, "Pick a city", None
        state.reward_poster_city = target_city
        city.add_suspicion(1)
        state.add_log(f"Reward Poster in {target_city}")
        return True, f"Poster in {target_city}", None

    return False, f"Unknown card: {card_name}", None


# ──────────────────────────────────────────────────────────
# AI (Government) — respects suspicion system
# ──────────────────────────────────────────────────────────

def government_ai_turn(state: GameState):
    """AI plays 1 card then ends turn (matches human rules)."""
    log = []
    hand = state.govt_hand

    if not hand:
        # Free action: patrol most suspicious city
        best = max(state.cities.values(), key=lambda c: c.suspicion)
        state.prefect_intel.add(best.name)
        log.append(f"AI patrols {best.name}")
        return log

    # Find raidable cities (suspicion >= 2)
    raidable = [(n, c) for n, c in state.cities.items()
                if c.suspicion >= 2 and c.locked_down <= 0 and c.safe_house <= 0]

    # Threat cities (underground > loyal)
    threat_cities = [(n, c) for n, c in state.cities.items()
                     if c.underground > c.loyal and c.underground > 0]

    # Priority 1: Raid raidable + threatening cities
    for i, card in enumerate(hand):
        if card["name"] == "Raid" and raidable:
            # Prefer cities that are also threats
            raidable_threats = [x for x in raidable if x[0] in dict(threat_cities)]
            target_list = raidable_threats if raidable_threats else raidable
            target = max(target_list, key=lambda x: x[1].suspicion)[0]
            success, msg, trigger = execute_government_card(state, "Raid", target, {"questions": 2})
            if success:
                state.discard_card("govt", i)
                log.append(f"AI raids {target} (suspicion: {state.cities[target].suspicion})")
                return log

    # Priority 2: Clemenceau on big threats
    for i, card in enumerate(hand):
        if card["name"] == "Clemenceau's Iron Fist" and threat_cities:
            target = max(threat_cities, key=lambda x: x[1].underground)[0]
            if state.cities[target].underground >= 4:
                success, msg, _ = execute_government_card(state, "Clemenceau's Iron Fist", target)
                if success:
                    state.discard_card("govt", i)
                    log.append(f"AI plays Clemenceau in {target}")
                    return log

    # Priority 3: Patriotic Rally where we can
    for i, card in enumerate(hand):
        if card["name"] == "Patriotic Rally":
            for cname, c in state.cities.items():
                if c.street >= 3 and c.radicalized == 0:
                    success, msg, _ = execute_government_card(state, "Patriotic Rally", cname)
                    if success:
                        state.discard_card("govt", i)
                        log.append(f"AI rallies in {cname}")
                        return log

    # Priority 4: Prefect System on suspicious cities
    for i, card in enumerate(hand):
        if card["name"] == "Prefect System":
            # Scout cities with missing people
            missing = [(n, REGIONS[n]["pop"] - c.street - c.loyal - len(c.jail) - c.dead)
                       for n, c in state.cities.items() if n not in state.prefect_intel]
            missing.sort(key=lambda x: -x[1])
            if missing and missing[0][1] > 0:
                target = missing[0][0]
                success, msg, _ = execute_government_card(state, "Prefect System", target)
                if success:
                    state.discard_card("govt", i)
                    log.append(f"AI scouts {target}")
                    return log

    # Priority 5: Church Support in rural
    for i, card in enumerate(hand):
        if card["name"] == "Church Support":
            for cname, c in state.cities.items():
                if REGIONS[cname].get("rural") and c.street >= 2:
                    success, msg, _ = execute_government_card(state, "Church Support", cname)
                    if success:
                        state.discard_card("govt", i)
                        log.append(f"AI plays Church Support in {cname}")
                        return log

    # Priority 6: Execute prisoners
    for i, card in enumerate(hand):
        if card["name"] == "Execute a Prisoner":
            for cname, c in state.cities.items():
                if len(c.jail) > 0:
                    success, msg, _ = execute_government_card(state, "Execute a Prisoner", cname)
                    if success:
                        state.discard_card("govt", i)
                        log.append(f"AI executes in {cname}")
                        return log

    # Priority 7: Reward Poster to build suspicion
    for i, card in enumerate(hand):
        if card["name"] == "Reward Poster":
            # Place on city with most missing people
            missing = [(n, REGIONS[n]["pop"] - c.street - c.loyal - len(c.jail) - c.dead)
                       for n, c in state.cities.items()]
            missing.sort(key=lambda x: -x[1])
            if missing and missing[0][1] > 0:
                target = missing[0][0]
                success, msg, _ = execute_government_card(state, "Reward Poster", target)
                if success:
                    state.discard_card("govt", i)
                    log.append(f"AI posts reward in {target}")
                    return log

    # Priority 8: Conscription late game
    for i, card in enumerate(hand):
        if card["name"] == "Conscription" and state.turn >= 10:
            success, msg, _ = execute_government_card(state, "Conscription", None)
            if success:
                state.discard_card("govt", i)
                log.append("AI plays Conscription")
                return log

    # Fallback: patrol
    best = max(state.cities.values(), key=lambda c: (REGIONS[c.name]["pop"] - c.street - c.loyal - len(c.jail) - c.dead))
    state.prefect_intel.add(best.name)
    log.append(f"AI patrols {best.name}")
    return log
