"""
La Propagande par le Fait — Multiplayer Server v5
Territory → Cards → Power. Cooperation & Betrayal.
Run: python3 anarchy_game/app_mp.py
"""

import os, sys, string, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, render_template, request, jsonify, session, send_from_directory, send_file
from flask_socketio import SocketIO, emit, join_room, leave_room

from game_mp import (
    REGIONS, ROLES, ANARCHIST_ROLES, TURN_ORDER,
    FACTION_NAMES, FACTION_COLORS, FACTION_BRIEFINGS,
    GameState, bot_decide,
)

app = Flask(__name__)
app.secret_key = "commune-1871-" + str(random.randint(1000, 9999))
socketio = SocketIO(app, cors_allowed_origins="*")

rooms = {}

# Cards whose reveal is "loud" — the government notices them even if played by anarchists
# (bombings, killings, mass uprisings — things that make noise)
LOUD_CARDS = {
    "Bombing", "Assassination", "Propaganda of the Deed",
    "Sabotage", "Insurrection", "Martyr's Bomb", "Revolution",
    "General Strike", "False Flag",
}


def make_code():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))


# ── Effects snapshot helpers ─────────────────────────────────────────
# Signature-effect tagging: picks the UI effect key for each card name.
SIGNATURE_EFFECTS = {
    # Militant
    "Bombing": "bombing", "Propaganda of the Deed": "bombing",
    "Martyr's Bomb": "bombing", "Martyr\u2019s Bomb": "bombing",
    "Sabotage": "sabotage", "Assassination": "dagger",
    "Scatter": "scatter", "Insurrection": "uprising",
    "False Flag": "flag_swap", "Reprisal": "dagger",
    "Dynamite Cache": "spark",
    # Press
    "Print Run": "newspaper", "Inflammatory Article": "newspaper",
    "Leaflet Drop": "leaflet", "Counter-Narrative": "newspaper",
    "Exposé": "flashlight", "Narrative Spin": "newspaper",
    "Martyrdom Story": "newspaper", "Call Election": "election",
    "National Broadsheet": "newspaper", "Underground Press": "newspaper",
    "Recruit Writers": "recruit",
    "Move Workers": "trail",
    # Organizer
    "Safe Passage": "trail", "Underground Railroad": "trail",
    "Recruit Network": "recruit", "Mutual Aid": "handshake",
    "Forge Papers": "forge", "Smuggle": "trail",
    "Safehouse Upgrade": "shield", "Evacuation": "trail",
    "General Strike": "strike", "Revolution": "uprising",
    # Govt
    "Patrol": "flashlight", "Infiltrate": "flashlight",
    "Telegraph": "flashlight",
    "Raid": "cage", "Mass Arrest": "cage", "Bounty": "cage",
    "Crackdown": "cage", "Martial Law": "cage", "Show Trial": "cage",
    "Curfew": "shield", "Censorship": "shield", "Informant": "flashlight",
    "Agent Provocateur": "spark",
    "Garrison": "shield", "Propaganda Poster": "poster",
    "Patriotic Rally": "rally", "Bread Subsidies": "bread",
    # Build
    "Build Press": "build", "Build Safe House": "build", "Build Arms Cache": "build",
}


def _snapshot_cities(state):
    """Capture per-city numeric state so we can diff after the card runs."""
    snap = {}
    for name, c in state.cities.items():
        snap[name] = {
            "green": c.green,
            "street": c.street,
            "loyal": c.loyal,
            "dead": c.dead,
            "garrison": c.garrison,
            "suspicion": c.suspicion,
            "jail": len(c.jail),
            "flag": c.flag,
            "flag_owner": c.flag_owner,
            "seized_by": c.seized_by,
            "bombed": c.bombed,
            "censored": c.censored_rounds,
            "curfew": c.curfew_rounds,
            "buildings": {r: [dict(b) for b in c.buildings[r]] for r in ANARCHIST_ROLES},
            "workers": dict(c.workers),
        }
    return snap


def _compute_effects(card, target_city, player_role, before, state):
    """Compare pre/post snapshots and return a structured effects payload
    the frontend can use to play animations."""
    after = _snapshot_cities(state)

    city_deltas = {}
    flag_flips = []
    destroyed_buildings = []
    built_buildings = []
    elections_won_new = []

    for name, pre in before.items():
        post = after[name]
        d = {}
        for key in ("green", "street", "loyal", "dead", "garrison", "suspicion", "jail"):
            if pre[key] != post[key]:
                d[key] = post[key] - pre[key]
        # Workers delta (anarchist presence)
        wd = {}
        for r, pv in pre["workers"].items():
            if post["workers"][r] != pv:
                wd[r] = post["workers"][r] - pv
        if wd:
            d["workers"] = wd
        if d:
            city_deltas[name] = d

        # Flag flip
        if pre["flag"] != post["flag"]:
            flag_flips.append({
                "city": name,
                "old": pre["flag"],
                "new": post["flag"],
                "owner": post["flag_owner"],
            })

        # Destroyed buildings (per role, per type)
        for r in ANARCHIST_ROLES:
            pre_types = [b["type"] for b in pre["buildings"][r]]
            post_types = [b["type"] for b in post["buildings"][r]]
            # naive diff: anything that was there but isn't now
            for t in set(pre_types):
                lost = pre_types.count(t) - post_types.count(t)
                for _ in range(lost):
                    destroyed_buildings.append({"city": name, "role": r, "type": t})
                built = post_types.count(t) - pre_types.count(t)
                for _ in range(built):
                    built_buildings.append({"city": name, "role": r, "type": t})

    # Elections won this tick (propagandist's elections_won list grew)
    elections_won_set = getattr(state, "elections_won", set())
    # We can't tell which ones are NEW here without pre-state; compare jail only isn't enough.
    # Instead: any city whose seized_by was None before and is the propagandist role after
    # OR whose flag is now permanent propagandist via elections_won.
    for name, pre in before.items():
        post = after[name]
        if name in elections_won_set and pre["flag"] != "propagandist" and post["flag"] == "propagandist":
            elections_won_new.append(name)

    # Loud violence flags for screen-shake / flash
    cname = card.get("name", "")
    sig = SIGNATURE_EFFECTS.get(cname, "generic")

    return {
        "card_name": cname,
        "signature": sig,
        "player_role": player_role,
        "target_city": target_city,
        "city_deltas": city_deltas,
        "flag_flips": flag_flips,
        "destroyed_buildings": destroyed_buildings,
        "built_buildings": built_buildings,
        "elections_won": elections_won_new,
    }


def _emit_effects(room, effects, role):
    """Broadcast effects payload to all players in the room (govt filtering handled by card_revealed)."""
    for sid, r in room["role_map"].items():
        socketio.emit("effects", effects, room=sid)


@app.route("/")
def index():
    return render_template("mp.html")


@app.route("/cards")
def cards():
    """Serve the printable cards gallery (all cards with AI images)."""
    return send_file(os.path.join(os.path.dirname(__file__), "cards_printable.html"))


@app.route("/api/briefings")
def api_briefings():
    """Serve faction briefings to the lobby before any game starts."""
    return jsonify(FACTION_BRIEFINGS)


@app.route("/ai_card_image/<path:filename>")
def card_images(filename):
    """Serve card images for the cards gallery."""
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), "ai_card_image"), filename
    )


# ── REST API ──

@app.route("/api/create_room", methods=["POST"])
def create_room():
    code = make_code()
    rooms[code] = {
        "state": None,
        "players": {},
        "role_map": {},
        "started": False,
        "bots": set(),
    }
    return jsonify({"ok": True, "code": code})


@app.route("/api/room_status/<code>")
def room_status(code):
    room = rooms.get(code)
    if not room:
        return jsonify({"error": "Room not found"}), 404
    taken = list(room["role_map"].values())
    available = [r for r in ROLES if r not in taken]
    return jsonify({
        "ok": True,
        "code": code,
        "players": {FACTION_NAMES.get(r, r): r for r in taken},
        "available": available,
        "started": room["started"],
        "faction_names": FACTION_NAMES,
        "faction_colors": FACTION_COLORS,
    })


# ── SOCKET EVENTS ──

@socketio.on("join")
def on_join(data):
    code = data.get("code", "").upper()
    role = data.get("role")
    room = rooms.get(code)

    if not room:
        emit("error", {"msg": "Room not found"}); return
    if role not in ROLES:
        emit("error", {"msg": "Invalid role"}); return

    taken = list(room["role_map"].values())
    if role in taken:
        emit("error", {"msg": f"{FACTION_NAMES[role]} is already taken"}); return

    sid = request.sid
    room["role_map"][sid] = role
    room["players"][sid] = role
    join_room(code)
    session["code"] = code
    session["role"] = role

    emit("joined", {"role": role, "name": FACTION_NAMES[role], "color": FACTION_COLORS[role]})

    taken = list(room["role_map"].values())
    available = [r for r in ROLES if r not in taken]
    socketio.emit("lobby_update", {
        "players": {FACTION_NAMES[r]: r for r in taken},
        "available": available,
        "count": len(taken),
    }, room=code)

    if len(taken) >= 4 and not room["started"]:
        start_game(code)


@socketio.on("force_start")
def on_force_start(data):
    code = data.get("code", "").upper()
    room = rooms.get(code)
    if room and not room["started"] and len(room["role_map"]) >= 2:
        start_game(code)


@socketio.on("solo_start")
def on_solo_start(data):
    """Start a solo game — fill remaining slots with AI bots."""
    code = data.get("code", "").upper()
    room = rooms.get(code)
    if not room or room["started"]:
        return
    if not room["role_map"]:
        emit("error", {"msg": "Pick a faction first"})
        return

    taken = set(room["role_map"].values())
    bots = set()
    for r in ROLES:
        if r not in taken:
            bots.add(r)
    room["bots"] = bots
    start_game(code)


def start_game(code):
    room = rooms[code]
    room["started"] = True
    state = GameState()
    room["state"] = state

    # Start first round (build phase)
    state.start_round()

    # Govt auto-finishes build phase (no HQ to place)
    state.finish_build_phase("govt")

    # Bots place HQ automatically
    if state.phase == "build":
        for bot_role in room.get("bots", set()):
            if bot_role != "govt":
                run_bot_build(code, bot_role)

    for sid, role in room["role_map"].items():
        payload = state.to_dict(role)
        # Send the player their faction briefing so they know how to win.
        payload["briefing"] = FACTION_BRIEFINGS.get(role)
        socketio.emit("game_start", payload, room=sid)


@socketio.on("place_hq")
def on_place_hq(data):
    """Build phase: player clicks a city to place their HQ."""
    code = session.get("code")
    role = session.get("role")
    room = rooms.get(code)
    if not room or not room["started"]:
        emit("error", {"msg": "Game not started"}); return

    state = room["state"]
    if state.phase != "build":
        emit("error", {"msg": "Not in build phase"}); return

    city_name = data.get("city")
    ok, msg = state.place_hq(role, city_name)
    if not ok:
        emit("error", {"msg": msg}); return

    # place_hq sets build_phase_done for this role.
    # finish_build_phase checks if ALL are done and transitions to action + deals cards.
    state.finish_build_phase(role)

    broadcast_state(code, room)


@socketio.on("play_card")
def on_play_card(data):
    code = session.get("code")
    role = session.get("role")
    room = rooms.get(code)
    if not room or not room["started"]:
        emit("error", {"msg": "Game not started"}); return

    state = room["state"]
    if state.phase == "game_over":
        emit("error", {"msg": "Game is over"}); return

    if state.phase == "build":
        emit("error", {"msg": "Place your HQ first"}); return

    # Action phase: must be your turn
    if state.current_role != role:
        emit("error", {"msg": "Not your turn"}); return
    if state.ap_remaining <= 0:
        emit("error", {"msg": "No action points left — pass your turn"}); return

    card_index = data.get("card_index")
    target_city = data.get("target_city")
    extra = data.get("extra", {})

    hand = state.hands[role]
    if card_index is None or card_index < 0 or card_index >= len(hand):
        emit("error", {"msg": "Invalid card"}); return

    card = hand[card_index]
    if card["type"] == "reaction":
        emit("error", {"msg": "Can't play reactions on your turn"}); return

    before = _snapshot_cities(state)
    success, msg, combo_req = state.execute_card(role, card["name"], target_city, extra)
    if not success:
        emit("error", {"msg": msg}); return

    # Remove card from hand
    state.hands[role].pop(card_index)
    state.discards[role].append(card)

    effects = _compute_effects(card, target_city, role, before, state)

    # Broadcast card reveal with visibility rules:
    # - Government actions are public: everyone sees them.
    # - Anarchist actions are secret: only other anarchists see them, UNLESS the card is "loud"
    #   (bombing, assassination, etc.) — then the government notices too.
    is_loud = card["name"] in LOUD_CARDS
    for sid, r in room["role_map"].items():
        if role == "govt" or r != "govt" or is_loud:
            socketio.emit("card_revealed", {
                "card": card,
                "player_role": role,
                "player_name": FACTION_NAMES[role],
                "player_color": FACTION_COLORS[role],
                "target_city": target_city,
                "is_loud": is_loud,
                "is_self": (r == role),
                "effects": effects,
            }, room=sid)
            socketio.emit("effects", effects, room=sid)

    # Handle combo request
    if combo_req and combo_req.get("combo_with"):
        combo_with = combo_req["combo_with"]
        if combo_with == "all":
            # Request combo from all anarchists
            for ar in ANARCHIST_ROLES:
                if ar != role:
                    combo_id = state.request_combo(role, ar, card["name"], target_city)
                    # Notify the target player
                    for sid, r in room["role_map"].items():
                        if r == ar:
                            socketio.emit("combo_request", {
                                "id": combo_id,
                                "from": role,
                                "from_name": FACTION_NAMES[role],
                                "card": card["name"],
                                "city": target_city,
                            }, room=sid)
        elif combo_with in ANARCHIST_ROLES:
            combo_id = state.request_combo(role, combo_with, card["name"], target_city)
            for sid, r in room["role_map"].items():
                if r == combo_with:
                    socketio.emit("combo_request", {
                        "id": combo_id,
                        "from": role,
                        "from_name": FACTION_NAMES[role],
                        "card": card["name"],
                        "city": target_city,
                    }, room=sid)

    # Advance turn
    winner, reason = state.advance_turn()
    if winner:
        state.phase = "game_over"
        broadcast_state(code, room)
        socketio.emit("game_over", {"winner": winner, "reason": reason}, room=code)
        return

    broadcast_state(code, room)


@socketio.on("finish_build")
def on_finish_build(data):
    """Legacy — build phase now auto-completes on HQ placement."""
    pass


@socketio.on("combo_respond")
def on_combo_respond(data):
    """Respond to a cooperation request: agree, deny, or snitch."""
    code = session.get("code")
    role = session.get("role")
    room = rooms.get(code)
    if not room or not room["started"]:
        return

    state = room["state"]
    combo_id = data.get("combo_id")
    response = data.get("response", "deny")  # agree, deny, snitch

    if response not in ("agree", "deny", "snitch"):
        emit("error", {"msg": "Invalid response"}); return

    success, msg = state.resolve_combo(combo_id, response)
    if not success:
        emit("error", {"msg": msg}); return

    broadcast_state(code, room)


@socketio.on("bounty_respond")
def on_bounty_respond(data):
    """An anarchist responds to a government bounty."""
    code = session.get("code")
    role = session.get("role")
    room = rooms.get(code)
    if not room or not room["started"]:
        return
    if role not in ANARCHIST_ROLES:
        return

    state = room["state"]
    info_city = data.get("city")
    info_role = data.get("target_role")

    success, msg = state.handle_bounty_response(role, info_city, info_role)
    if not success:
        emit("error", {"msg": msg}); return

    broadcast_state(code, room)


@socketio.on("pass_turn")
def on_pass_turn(data):
    code = session.get("code")
    role = session.get("role")
    room = rooms.get(code)
    if not room or not room["started"]:
        return

    state = room["state"]
    if state.phase == "build":
        # Passing in build phase = finish build
        state.finish_build_phase(role)
        state.add_feed(role, f"{FACTION_NAMES[role]} ready")
        broadcast_state(code, room)
        return

    if state.current_role != role:
        emit("error", {"msg": "Not your turn"}); return

    state.ap_remaining = 1
    state.add_feed(role, "passes")

    winner, reason = state.advance_turn()
    if winner:
        state.phase = "game_over"
        broadcast_state(code, room)
        socketio.emit("game_over", {"winner": winner, "reason": reason}, room=code)
        return

    broadcast_state(code, room)


@socketio.on("discard_draw")
def on_discard_draw(data):
    code = session.get("code")
    role = session.get("role")
    room = rooms.get(code)
    if not room or not room["started"]:
        return

    state = room["state"]
    if state.current_role != role:
        emit("error", {"msg": "Not your turn"}); return
    if state.discards_this_turn.get(role, 0) >= state.max_discards_per_turn:
        emit("error", {"msg": f"Already discarded {state.max_discards_per_turn} times this turn"}); return

    card_index = data.get("card_index")
    hand = state.hands[role]
    if card_index is None or card_index < 0 or card_index >= len(hand):
        emit("error", {"msg": "Invalid card"}); return

    card = hand[card_index]
    state.hands[role].pop(card_index)
    state.discards[role].append(card)
    state._draw(role, 1)
    state.discards_this_turn[role] = state.discards_this_turn.get(role, 0) + 1

    broadcast_state(code, room)


@socketio.on("disconnect")
def on_disconnect():
    code = session.get("code")
    room = rooms.get(code)
    if room:
        sid = request.sid
        role = room["role_map"].pop(sid, None)
        room["players"].pop(sid, None)
        if role:
            socketio.emit("player_left", {"role": role, "name": FACTION_NAMES.get(role, role)}, room=code)


def broadcast_state(code, room):
    state = room["state"]
    for sid, role in room["role_map"].items():
        socketio.emit("state_update", state.to_dict(role), room=sid)
    # Bot turns
    if state.phase == "action" and state.current_role in room.get("bots", set()):
        socketio.start_background_task(run_bot_turn, code)


def run_bot_build(code, bot_role):
    """Execute bot build phase — pick a random city for HQ."""
    room = rooms.get(code)
    if not room or not room["started"]:
        return
    state = room["state"]

    action_type, data = bot_decide(state, bot_role)
    if action_type == "place_hq":
        city = data.get("city")
        state.place_hq(bot_role, city)

    # Check if all done
    if all(state.build_phase_done.values()):
        state.finish_build_phase(bot_role)


def run_bot_turn(code):
    """Execute one bot turn after a short delay."""
    import time
    time.sleep(1.5)

    room = rooms.get(code)
    if not room or not room["started"]:
        return
    state = room["state"]
    if state.phase != "action":
        return

    role = state.current_role
    if role not in room.get("bots", set()):
        return

    if state.ap_remaining <= 0:
        state.ap_remaining = 1
        state.add_feed(role, "passes")
        winner, reason = state.advance_turn()
        if winner:
            state.phase = "game_over"
            broadcast_state(code, room)
            socketio.emit("game_over", {"winner": winner, "reason": reason}, room=code)
            return
        broadcast_state(code, room)
        return

    action_type, data = bot_decide(state, role)

    if action_type == "card":
        card_index = data.get("card_index")
        target_city = data.get("target_city")
        extra = data.get("extra", {})

        hand = state.hands[role]
        if card_index is not None and 0 <= card_index < len(hand):
            card = hand[card_index]
            before = _snapshot_cities(state)
            success, msg, _ = state.execute_card(role, card["name"], target_city, extra)
            if success:
                state.hands[role].pop(card_index)
                state.discards[role].append(card)

                effects = _compute_effects(card, target_city, role, before, state)

                # Broadcast card reveal (same visibility rules as human plays)
                is_loud = card["name"] in LOUD_CARDS
                for sid, r in room["role_map"].items():
                    if role == "govt" or r != "govt" or is_loud:
                        socketio.emit("card_revealed", {
                            "card": card,
                            "player_role": role,
                            "player_name": FACTION_NAMES[role],
                            "player_color": FACTION_COLORS[role],
                            "target_city": target_city,
                            "is_loud": is_loud,
                            "is_self": (r == role),
                            "effects": effects,
                        }, room=sid)
                        socketio.emit("effects", effects, room=sid)
            else:
                action_type = "pass"

    if action_type == "pass" or action_type == "finish_build":
        state.ap_remaining = 1
        state.add_feed(role, "passes")

    winner, reason = state.advance_turn()
    if winner:
        state.phase = "game_over"
        broadcast_state(code, room)
        socketio.emit("game_over", {"winner": winner, "reason": reason}, room=code)
        return

    broadcast_state(code, room)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5002))
    print(f"\n  La Propagande par le Fait — Multiplayer v5")
    print(f"  http://localhost:{port}")
    print(f"  Share your network IP for LAN play\n")
    socketio.run(app, host="0.0.0.0", port=port, debug=True, allow_unsafe_werkzeug=True)
