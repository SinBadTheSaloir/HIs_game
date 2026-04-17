"""Play one full bot game and print a turn-by-turn narrative.

Shows card-by-card what happens, round summaries, and momentum indicators so we
can judge FUN and PACING — not just win rates.

Usage:
  python3 -m anarchy_game.replay            # one game, seed=42
  python3 -m anarchy_game.replay 7          # one game, seed=7
  python3 -m anarchy_game.replay 7 --terse  # less verbose
"""
import sys
import random

from anarchy_game.game_mp import (
    GameState, bot_decide, ROLES, ANARCHIST_ROLES, FACTION_NAMES,
)

COMBO_ACCEPT_RATE = 0.6  # bot partner agrees to combo ~60% of the time


def _auto_resolve_combo(state, from_role, card_name, city_name, combo_req, terse):
    """Bot partners resolve any offered combo automatically (Fix F)."""
    if not combo_req or not combo_req.get("combo_with"):
        return
    partner = combo_req["combo_with"]
    targets = list(ANARCHIST_ROLES) if partner == "all" else [partner]
    for to_role in targets:
        if to_role == from_role or to_role == "govt":
            continue
        combo_id = state.request_combo(from_role, to_role, card_name, city_name)
        if random.random() < COMBO_ACCEPT_RATE:
            state.resolve_combo(combo_id, "agree")
            if not terse:
                print(f"     ↳ COMBO {SHORT_NAME[to_role]} agrees → {card_name}")
        else:
            state.resolve_combo(combo_id, "deny")
            if not terse:
                print(f"     ↳ combo {SHORT_NAME[to_role]} declines")

SHORT_NAME = {
    "propagandist": "PRESS",
    "organizer":    "ORG  ",
    "militant":     "MIL  ",
    "govt":         "GOVT ",
}


def snapshot(state):
    """One-line status after each round."""
    press_cities = sum(
        1 for c in state.cities.values()
        if c.count_role_building_type("propagandist", "press") > 0
    )
    sh_cities = sum(
        1 for c in state.cities.values()
        if c.count_role_building_type("organizer", "safe_house") > 0
    )
    ac_cities = sum(
        1 for c in state.cities.values()
        if c.count_role_building_type("militant", "arms_cache") > 0
    )
    garrisons = sum(c.garrison for c in state.cities.values())
    net = len(state._get_network_cities())
    elections = len(state.elections_won)
    destruction = state.destruction_points
    jailed = sum(len(c.jail) for c in state.cities.values())

    return (
        f"  📊  "
        f"Press: {press_cities} cities, {elections}/4 elections  | "
        f"Org: {sh_cities} SH, {net}/6 network  | "
        f"Mil: {ac_cities} AC, {destruction}/12 dp  | "
        f"Govt: {garrisons} garrisons, {jailed}/8 jailed"
    )


def describe_action(role, action, data, result=None):
    short = SHORT_NAME[role]
    if action == "pass":
        return f"  {short} pass"
    if action == "card":
        card_idx = data.get("card_index")
        city = data.get("target_city")
        extra = data.get("extra", {})
        tag = ""
        if extra.get("from_city") and extra.get("to_city"):
            tag = f" ({extra['from_city']}→{extra['to_city']})"
        elif extra.get("from_city"):
            tag = f" (from {extra['from_city']})"
        ok_tag = "✓" if result else "✗"
        return f"  {short} {ok_tag} card #{card_idx} → {city}{tag}"
    return f"  {short} {action}"


def play(seed=42, terse=False):
    random.seed(seed)
    state = GameState()
    state.roles = {r: r for r in ROLES}

    print(f"\n╔{'═'*72}╗")
    print(f"║  REPLAY — seed={seed}")
    print(f"╚{'═'*72}╝")

    state.start_round()
    state.finish_build_phase("govt")

    # Bots place HQs
    hq_lines = []
    for role in ANARCHIST_ROLES:
        action, data = bot_decide(state, role)
        if action == "place_hq":
            state.place_hq(role, data["city"])
            state.finish_build_phase(role)
            hq_lines.append(f"  {SHORT_NAME[role]} HQ → {data['city']}")
    print("\nBUILD PHASE — HQ placement:")
    for line in hq_lines:
        print(line)

    if state.phase != "action":
        print("⚠️ build phase failed")
        return

    last_round = 0
    turns = 0

    while True:
        turns += 1
        if turns > 3000:
            print("\n⏱️  Turn cap reached — draw")
            return
        if state.round_num > 30:
            print(f"\n⏱️  Round cap reached — draw at round {state.round_num}")
            return

        # Print round header when round changes
        if state.round_num != last_round:
            if last_round > 0 and not terse:
                print(snapshot(state))
            print(f"\n── Round {state.round_num} ──")
            last_round = state.round_num

        role = state.current_role
        action, data = bot_decide(state, role)

        card_name = None
        success = False
        msg = ""
        if action == "card":
            idx = data.get("card_index")
            city = data.get("target_city")
            extra = data.get("extra", {})
            hand = state.hands[role]
            if idx is not None and 0 <= idx < len(hand):
                card = hand[idx]
                card_name = card["name"]
                success, msg, combo_req = state.execute_card(role, card_name, city, extra)
                if success:
                    state.hands[role].pop(idx)
                    state.discards[role].append(card)
                    if not terse:
                        print(f"  {SHORT_NAME[role]} ▶ {card_name:22s} → {city}")
                    _auto_resolve_combo(state, role, card_name, city, combo_req, terse)
                else:
                    action = "pass"
                    if not terse:
                        print(f"  {SHORT_NAME[role]} ✗ {card_name:22s} → {city}  ({msg})")

        if action == "pass":
            state.ap_remaining = 1
            if not terse and card_name is None:
                hand_names = [c["name"][:18] for c in state.hands[role][:3]]
                print(f"  {SHORT_NAME[role]} … pass (hand: {hand_names})")

        winner, reason = state.advance_turn()
        if winner:
            print(snapshot(state))
            print(f"\n🏁  {FACTION_NAMES.get(winner, winner)} WINS at round {state.round_num}")
            print(f"    {reason}")
            return


if __name__ == "__main__":
    seed = 42
    terse = False
    for arg in sys.argv[1:]:
        if arg == "--terse" or arg == "-t":
            terse = True
        elif arg.lstrip("-").isdigit():
            seed = int(arg)
    play(seed=seed, terse=terse)
