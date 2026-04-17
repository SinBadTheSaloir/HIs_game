"""
La Propagande par le Fait v4 — Flask Web UI
Run with: python3 anarchy_game/app_v4.py
"""

import uuid
import json
from flask import Flask, render_template, request, jsonify, session

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from game_v4 import (
    REGIONS, ANARCHIST_CARDS, GOVERNMENT_CARDS,
    GameState, execute_anarchist_card, execute_government_card,
    resolve_uprising, government_ai_turn
)

app = Flask(__name__)
app.secret_key = "propagande-par-le-fait-v4-1892"

games = {}


def get_game():
    gid = session.get("game_id")
    if gid and gid in games:
        return games[gid]
    return None


@app.route("/")
def index():
    return render_template("game_v4.html")


@app.route("/api/new_game", methods=["POST"])
def new_game():
    gid = str(uuid.uuid4())[:8]
    session["game_id"] = gid

    state = GameState()
    state.current_player = "anarchist"
    state.start_turn()

    games[gid] = {
        "state": state,
        "side": "anarchist",  # human plays anarchist
    }

    return jsonify({"ok": True, "game_id": gid, "state": state.to_dict("anarchist")})


@app.route("/api/state", methods=["GET"])
def get_state():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400
    side = g["side"]
    return jsonify(g["state"].to_dict(side))


@app.route("/api/play_card", methods=["POST"])
def play_card():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400

    state = g["state"]
    side = g["side"]
    data = request.json

    if state.current_player != side:
        return jsonify({"error": "Not your turn"}), 400

    card_index = data.get("card_index")
    target_city = data.get("target_city")
    extra = data.get("extra", {})

    hand = state.get_hand(side)
    if card_index is None or card_index < 0 or card_index >= len(hand):
        return jsonify({"error": "Invalid card index"}), 400

    card = hand[card_index]

    # Check actions
    if card["actions"] > state.actions_remaining:
        return jsonify({"error": f"Need {card['actions']} actions, have {state.actions_remaining}"}), 400

    # Execute
    if side == "anarchist":
        success, msg, trigger = execute_anarchist_card(state, card["name"], target_city, extra)
    else:
        success, msg, trigger = execute_government_card(state, card["name"], target_city, extra)

    if not success:
        return jsonify({"error": msg}), 400

    # Remove card from hand, add to discard
    state.discard_card(side, card_index)
    state.actions_remaining -= card["actions"]

    result = {"ok": True, "msg": msg}

    if trigger:
        result["trigger"] = trigger

    # Auto-end turn after playing one card (or free action)
    # But if there's a reaction window (uprising/commune), don't auto-end yet
    if trigger and trigger.get("type") == "counterattack_window":
        result["state"] = state.to_dict(side)
        return jsonify(result)

    # Check for martyrdom trigger — let player react before ending
    if trigger and trigger.get("type") == "martyrdom_check":
        has_martyrdom = any(c["name"] == "Martyrdom" for c in state.anarchist_hand)
        if has_martyrdom:
            result["state"] = state.to_dict(side)
            result["await_reaction"] = True
            return jsonify(result)

    # Auto end turn and run AI
    auto_result = _do_end_turn(g)
    result.update(auto_result)
    result["state"] = state.to_dict(side)
    return jsonify(result)


@app.route("/api/free_action", methods=["POST"])
def free_action():
    """Whisper (anarchist) or Patrol (govt)."""
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400

    state = g["state"]
    side = g["side"]
    data = request.json
    target_city = data.get("target_city")

    if state.current_player != side:
        return jsonify({"error": "Not your turn"}), 400
    if state.actions_remaining <= 0:
        return jsonify({"error": "No actions left"}), 400

    city = state.cities.get(target_city)
    if not city:
        return jsonify({"error": "Invalid city"}), 400

    if side == "anarchist":
        # Whisper: 1 street → underground
        if city.locked_down > 0:
            return jsonify({"error": f"{target_city} is locked down"}), 400
        if city.street <= 0:
            return jsonify({"error": f"No neutral people in {target_city}"}), 400
        city.street -= 1
        city.underground += 1
        state.actions_remaining -= 1
        state.add_log(f"Whisper in {target_city}: 1 person slips underground")
    else:
        # Patrol: peek at 1 underground token
        state.prefect_intel.add(target_city)
        underground = city.underground
        radicalized = city.radicalized
        state.actions_remaining -= 1
        state.add_log(f"Patrol in {target_city}: {underground} underground ({radicalized} radicalized)")

    # Auto end turn after free action
    result = {"ok": True, "msg": f"Action in {target_city}"}
    auto_result = _do_end_turn(g)
    result.update(auto_result)
    result["state"] = state.to_dict(side)
    return jsonify(result)


def _do_end_turn(g):
    """Shared logic: end human turn, run AI, end AI turn."""
    state = g["state"]
    side = g["side"]
    result = {}

    # Resolve any pending uprising
    if state.pending_reaction and state.pending_reaction.get("card") == "Uprising":
        resolve_uprising(state, state.pending_reaction["city"])
        state.pending_reaction = None

    # End human turn, switch to AI
    winner, reason = state.end_turn()
    if winner:
        result["winner"] = winner
        result["reason"] = reason
        return result

    # AI plays
    ai_log = government_ai_turn(state)
    result["ai_log"] = ai_log

    # End AI turn
    winner, reason = state.end_turn()
    if winner:
        result["winner"] = winner
        result["reason"] = reason

    return result


@app.route("/api/end_turn", methods=["POST"])
def end_turn():
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400

    state = g["state"]
    side = g["side"]

    if state.current_player != side:
        return jsonify({"error": "Not your turn"}), 400

    result = {"ok": True}
    auto_result = _do_end_turn(g)
    result.update(auto_result)
    result["state"] = state.to_dict(side)
    return jsonify(result)


@app.route("/api/react", methods=["POST"])
def react():
    """Play a reaction card."""
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400

    state = g["state"]
    side = g["side"]
    data = request.json

    card_index = data.get("card_index")
    hand = state.get_hand(side)

    if card_index is None or card_index < 0 or card_index >= len(hand):
        return jsonify({"error": "Invalid card"}), 400

    card = hand[card_index]

    if card["name"] == "Martyrdom" and side == "anarchist":
        target_city = data.get("target_city")
        city = state.cities.get(target_city)
        if city:
            moved = min(2, city.street)
            city.street -= moved
            city.underground += moved
            state.discard_card(side, card_index)
            state.add_log(f"MARTYRDOM in {target_city}: {moved} radicalized by the death")
            # Auto end turn after reaction
            result = {"ok": True, "msg": f"Martyrdom: {moved} join underground"}
            auto_result = _do_end_turn(g)
            result.update(auto_result)
            result["state"] = state.to_dict(side)
            return jsonify(result)

    return jsonify({"error": "Cannot play that reaction now"}), 400


@app.route("/api/skip_react", methods=["POST"])
def skip_react():
    """Skip reaction window."""
    g = get_game()
    if not g:
        return jsonify({"error": "No game"}), 400
    state = g["state"]
    state.pending_reaction = None
    # Auto end turn after skipping reaction
    result = {"ok": True}
    auto_result = _do_end_turn(g)
    result.update(auto_result)
    result["state"] = state.to_dict(g["side"])
    return jsonify(result)


if __name__ == "__main__":
    print("\n  La Propagande par le Fait v4")
    print("  http://localhost:5001\n")
    app.run(debug=True, port=5001)
