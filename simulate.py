"""Headless bot-vs-bot simulation harness for La Propagande par le Fait.

Runs N full games with all 4 factions controlled by the bot AI, then prints
balance statistics: win rate per faction, average game length, common win
conditions, card usage, and "dead" cards that never get played.

Usage:
  python3 anarchy_game/simulate.py                  # 50 games
  python3 anarchy_game/simulate.py 200              # 200 games
  python3 anarchy_game/simulate.py 200 --verbose    # show per-game results
"""
import sys
import random
import time
from collections import Counter, defaultdict

from anarchy_game.game_mp import (
    GameState, bot_decide, ROLES, ANARCHIST_ROLES, TURN_ORDER,
    FACTION_NAMES, PRESS_CARDS, ORGANIZER_CARDS, MILITANT_CARDS, GOVT_CARDS,
)

MAX_ROUNDS = 30         # hard cap; longer = likely stalemate
MAX_TURNS_PER_GAME = 3000  # safety cap on total turns (AP ticks)
COMBO_ACCEPT_RATE = 0.6    # bot agrees to combo requests 60% of the time


def _bot_auto_resolve_combo(state, from_role, card_name, city_name, combo_req, stats=None):
    """If a played card offers a combo, bot partner(s) resolve it automatically.

    Factions cooperate most of the time (0.6) but occasionally defer, and govt
    never combos — they're the opposition.
    """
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
            if stats is not None:
                stats.setdefault("combos_fired", Counter())[f"{card_name}→{to_role}"] += 1
        else:
            state.resolve_combo(combo_id, "deny")


def all_card_names():
    names = set()
    for pool in (PRESS_CARDS, ORGANIZER_CARDS, MILITANT_CARDS, GOVT_CARDS):
        for c in pool:
            names.add(c["name"])
    return names


def simulate_one(seed=None):
    """Run one bot-vs-bot game. Returns (winner, reason, rounds, stats)."""
    if seed is not None:
        random.seed(seed)

    state = GameState()
    # Mark every role as a player so the rest of the engine doesn't balk.
    state.roles = {r: r for r in ROLES}

    stats = {
        "cards_played": Counter(),
        "cards_passed_with_in_hand": Counter(),
        "pass_stuck_by_role": defaultdict(Counter),    # role -> Counter(card_name -> count)
        "play_by_role": defaultdict(Counter),          # role -> Counter(card_name -> count)
        "exec_fail_by_role": defaultdict(Counter),     # role -> Counter("card_name: msg" -> count)
        "pass_turns_by_role": Counter(),               # role -> # of turns passed
        "play_turns_by_role": Counter(),               # role -> # of turns with successful play
        "revolution_triggered": False,
        "elections_won": 0,
        "destruction": 0,
        "jailed": 0,
        "network_size_final": 0,
        "rounds": 0,
    }

    # Start round 1 → phase == "build"
    state.start_round()
    state.finish_build_phase("govt")  # govt has no HQ

    # Bots place HQs (preferred city type per faction)
    for role in ANARCHIST_ROLES:
        action, data = bot_decide(state, role)
        if action == "place_hq":
            state.place_hq(role, data["city"])
            state.finish_build_phase(role)

    if state.phase != "action":
        # Fallback — something didn't complete build; bail.
        return "draw", "build phase failed", state.round_num, stats

    turns = 0
    while True:
        turns += 1
        if turns > MAX_TURNS_PER_GAME:
            return "draw", "turn cap reached", state.round_num, stats
        if state.round_num > MAX_ROUNDS:
            return "draw", "round cap reached", state.round_num, stats

        role = state.current_role

        # Bots take their action
        action, data = bot_decide(state, role)

        if action == "card":
            card_index = data.get("card_index")
            target_city = data.get("target_city")
            extra = data.get("extra", {})
            hand = state.hands[role]
            if card_index is None or not (0 <= card_index < len(hand)):
                action = "pass"
            else:
                card = hand[card_index]
                success, msg, combo_req = state.execute_card(role, card["name"], target_city, extra)
                if success:
                    stats["cards_played"][card["name"]] += 1
                    stats["play_by_role"][role][card["name"]] += 1
                    stats["play_turns_by_role"][role] += 1
                    state.hands[role].pop(card_index)
                    state.discards[role].append(card)
                    # ── Bot combo auto-accept (Fix F) ──
                    # When a card offers a combo to an ally, bots accept ~60% of
                    # the time so cooperation actually fires in simulation.
                    _bot_auto_resolve_combo(state, role, card["name"], target_city, combo_req, stats)
                else:
                    # Bot asked to play but execute refused — record WHY
                    stats["exec_fail_by_role"][role][f"{card['name']} :: {msg[:40]}"] += 1
                    action = "pass"

        if action != "card":
            # Pass: record what's in hand (stuck cards are a signal of bad balance)
            stats["pass_turns_by_role"][role] += 1
            for c in state.hands[role]:
                stats["cards_passed_with_in_hand"][c["name"]] += 1
                stats["pass_stuck_by_role"][role][c["name"]] += 1
            state.ap_remaining = 1  # forces advance_turn to end the turn

        winner, reason = state.advance_turn()
        if winner:
            stats["rounds"] = state.round_num
            stats["revolution_triggered"] = state.revolution_cities >= 2
            stats["elections_won"] = len(state.elections_won)
            stats["destruction"] = state.destruction_points
            stats["jailed"] = sum(len(c.jail) for c in state.cities.values())
            stats["network_size_final"] = len(state._get_network_cities())
            return winner, reason, state.round_num, stats


def run_sim(n_games=50, verbose=False):
    start = time.time()
    winners = Counter()
    reasons = Counter()
    round_totals = []
    elections = []
    destruction = []
    jailed = []
    networks = []
    revolutions = 0
    all_cards_played = Counter()
    all_cards_passed = Counter()
    pass_stuck_by_role = defaultdict(Counter)
    play_by_role = defaultdict(Counter)
    exec_fail_by_role = defaultdict(Counter)
    pass_turns_by_role = Counter()
    play_turns_by_role = Counter()
    combos_fired = Counter()

    # Seed for reproducibility of the aggregate
    random.seed(1337)
    seeds = [random.randint(0, 10**9) for _ in range(n_games)]

    for i, seed in enumerate(seeds):
        winner, reason, rounds, stats = simulate_one(seed=seed)
        winners[winner] += 1
        reasons[f"{winner}: {reason[:60]}" if winner != "draw" else f"draw: {reason}"] += 1
        round_totals.append(rounds)
        if winner != "draw":
            elections.append(stats["elections_won"])
            destruction.append(stats["destruction"])
            jailed.append(stats["jailed"])
            networks.append(stats["network_size_final"])
            if stats["revolution_triggered"]:
                revolutions += 1
        for name, ct in stats["cards_played"].items():
            all_cards_played[name] += ct
        for name, ct in stats["cards_passed_with_in_hand"].items():
            all_cards_passed[name] += ct
        for r, c in stats["pass_stuck_by_role"].items():
            pass_stuck_by_role[r].update(c)
        for r, c in stats["play_by_role"].items():
            play_by_role[r].update(c)
        for r, c in stats["exec_fail_by_role"].items():
            exec_fail_by_role[r].update(c)
        for r, ct in stats["pass_turns_by_role"].items():
            pass_turns_by_role[r] += ct
        for r, ct in stats["play_turns_by_role"].items():
            play_turns_by_role[r] += ct
        for key, ct in stats.get("combos_fired", {}).items():
            combos_fired[key] += ct

        if verbose:
            print(f"  game {i+1:3d} | winner={winner:12s} | rounds={rounds:2d} | {reason}")

    elapsed = time.time() - start

    # ── REPORT ──
    print("\n" + "=" * 72)
    print(f"  BALANCE REPORT — {n_games} games, {elapsed:.1f}s ({elapsed/n_games:.2f}s/game)")
    print("=" * 72)

    print("\nWin rate by faction:")
    for role in ["propagandist", "organizer", "militant", "govt", "draw"]:
        count = winners.get(role, 0)
        pct = (count / n_games) * 100
        name = FACTION_NAMES.get(role, role.upper())
        bar = "█" * int(pct / 2)
        print(f"  {name:22s} {count:4d} ({pct:5.1f}%)  {bar}")

    if round_totals:
        avg_rounds = sum(round_totals) / len(round_totals)
        print(f"\nGame length: avg {avg_rounds:.1f} rounds "
              f"(min {min(round_totals)}, max {max(round_totals)})")

    print(f"\nFinal state averages (wins only):")
    if elections:
        print(f"  elections won      : avg {sum(elections)/len(elections):.2f} (target 4)")
    if destruction:
        print(f"  destruction points : avg {sum(destruction)/len(destruction):.2f} (target 12)")
    if jailed:
        print(f"  anarchists jailed  : avg {sum(jailed)/len(jailed):.2f} (target 8)")
    if networks:
        print(f"  organizer network  : avg {sum(networks)/len(networks):.2f} cities (target 6)")
    print(f"  revolutions fired  : {revolutions}/{n_games - winners['draw']}")

    print("\nTop win reasons:")
    for reason, ct in reasons.most_common(8):
        print(f"  {ct:3d}  {reason}")

    print("\nTop 15 cards actually played:")
    for name, ct in all_cards_played.most_common(15):
        print(f"  {ct:5d}  {name}")

    print(f"\nCombos fired: {sum(combos_fired.values())} total across {n_games} games")
    for key, ct in combos_fired.most_common(10):
        print(f"  {ct:4d}×  {key}")

    # Dead cards — never played across any sim
    every_card = all_card_names()
    never_played = every_card - set(all_cards_played.keys())
    if never_played:
        print("\nDEAD CARDS (never played by any bot):")
        for name in sorted(never_played):
            stuck = all_cards_passed.get(name, 0)
            print(f"  {name:30s}  (sat in hand {stuck}×)")
    else:
        print("\nDEAD CARDS: none")

    # Cards that often sit stuck in hand when a player passes
    print("\nTop cards that sit stuck in hand on pass (likely dead-weight when playable):")
    for name, ct in all_cards_passed.most_common(10):
        played = all_cards_played.get(name, 0)
        if played == 0 or ct > played * 5:
            print(f"  stuck {ct:4d}× / played {played:4d}×  {name}")

    # ── Per-role stuck-card breakdown ──
    print("\n" + "=" * 72)
    print("  PER-ROLE STUCK-CARD ANALYSIS (why each faction passes)")
    print("=" * 72)
    for role in ["organizer", "propagandist", "militant", "govt"]:
        name = FACTION_NAMES.get(role, role)
        passes = pass_turns_by_role.get(role, 0)
        plays = play_turns_by_role.get(role, 0)
        total = passes + plays
        pass_pct = (passes / total * 100) if total else 0
        print(f"\n  ── {name} ── turns: {plays} played / {passes} passed ({pass_pct:.1f}% pass rate)")
        print("    stuck-in-hand (top 10 on passes):")
        for cname, ct in pass_stuck_by_role.get(role, Counter()).most_common(10):
            played = play_by_role.get(role, Counter()).get(cname, 0)
            print(f"      stuck {ct:5d}× / played {played:4d}×   {cname}")
        if exec_fail_by_role.get(role):
            print("    EXECUTE FAILURES (bot asked to play but execute_card refused):")
            for fail_key, ct in exec_fail_by_role[role].most_common(8):
                print(f"      {ct:4d}×  {fail_key}")

    print("\n" + "=" * 72)
    return winners, all_cards_played, all_cards_passed


if __name__ == "__main__":
    n = 50
    verbose = False
    for arg in sys.argv[1:]:
        if arg == "--verbose" or arg == "-v":
            verbose = True
        elif arg.isdigit():
            n = int(arg)
    run_sim(n_games=n, verbose=verbose)
