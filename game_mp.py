"""
La Propagande par le Fait — Multiplayer Engine v5
Territory → Cards → Power. Cooperation & Betrayal.
3 Anarchist factions + 1 Government. 4 players.
"""

import random

# ── MAP ──

REGIONS = {
    "Paris":      {"pop": 18, "loyal": 8,  "x": 0.523, "y": 0.749, "neighbors": ["Lille", "Nantes", "Lyon", "Strasbourg"], "city_type": "capital"},
    "Lyon":       {"pop": 14, "loyal": 6,  "x": 0.689, "y": 0.453, "neighbors": ["Paris", "Marseille", "Strasbourg", "Toulouse"], "city_type": "industrial"},
    "Marseille":  {"pop": 10, "loyal": 4,  "x": 0.725, "y": 0.219, "neighbors": ["Lyon", "Toulouse"], "city_type": "port", "coastal": True},
    "Bordeaux":   {"pop": 10, "loyal": 4,  "x": 0.328, "y": 0.366, "neighbors": ["Nantes", "Toulouse"], "city_type": "port", "coastal": True},
    "Lille":      {"pop": 14, "loyal": 6,  "x": 0.571, "y": 0.917, "neighbors": ["Paris", "Strasbourg"], "city_type": "industrial"},
    "Toulouse":   {"pop": 8,  "loyal": 3,  "x": 0.463, "y": 0.248, "neighbors": ["Bordeaux", "Marseille", "Lyon"], "city_type": "cultural"},
    "Nantes":     {"pop": 8,  "loyal": 3,  "x": 0.263, "y": 0.592, "neighbors": ["Paris", "Bordeaux"], "city_type": "port", "coastal": True},
    "Strasbourg": {"pop": 10, "loyal": 5,  "x": 0.883, "y": 0.721, "neighbors": ["Lille", "Lyon", "Paris"], "city_type": "industrial"},
}

ROLES = ["propagandist", "organizer", "militant", "govt"]
ANARCHIST_ROLES = ["propagandist", "organizer", "militant"]
TURN_ORDER = ["propagandist", "organizer", "militant", "govt"]

FACTION_NAMES = {
    "propagandist": "The Press",
    "organizer": "The Organizers",
    "militant": "The Militants",
    "govt": "The Government",
}

FACTION_COLORS = {
    "propagandist": "#5aaa5a",
    "organizer": "#aa5aaa",
    "militant": "#c4483e",
    "govt": "#4a7abf",
}

# Win-condition briefings shown at game start to each player. Plain prose so
# new players know what they're aiming for the first time they sit down.
FACTION_BRIEFINGS = {
    "propagandist": {
        "title": "The Press — Win the narrative",
        "tagline": "You don't fight with guns. You fight with ink.",
        "image": "/ai_card_image/Card Images/National Broadsheet.png",
        "primary": "Win 4 elections (cities where sympathizers > loyalists + uncommitted).",
        "alt": "OR: control 5+ press buildings AND win 2 elections (Mass Press).",
        "how": [
            "Place writers, Build Press, run Print Run / Inflammatory Article to convert loyal→street→green.",
            "Each election you win cascades green into adjacent cities AND gives +2 writers.",
            "Your presses can be censored — build Hidden Printer to protect key cities.",
        ],
        "combo": "Partner with Organizers (Print Run, Call Election) — their safe-house cities amplify your reach.",
    },
    "organizer": {
        "title": "The Organizers — Build the network",
        "tagline": "One safe house is hiding. Six is a revolution.",
        "image": "/ai_card_image/Card Images/Underground Railroad.png",
        "primary": "Revolution: link 6+ cities into your safe-house network, then rise simultaneously.",
        "alt": "OR: hold 8 safe-houses with full network coverage (Full Network).",
        "how": [
            "Build Safe Houses in cities where you have organizers. Lay Underground Rail between them.",
            "Recruit Network + General Meeting scale with your safe-house count — more houses, more workers.",
            "Revolution card needs 2+ connected cities; partial uprisings (3+) spring prisoners from jail.",
        ],
        "combo": "Partner with Press (Underground Press) or Militants (Revolution assault) to escalate.",
    },
    "militant": {
        "title": "The Militants — Propaganda of the deed",
        "tagline": "The old world burns. You set the fire.",
        "image": "/ai_card_image/Card Images/bombing.png",
        "primary": "Rack up 12 destruction points via Bombing, Sabotage, Assassination, Propaganda of the Deed.",
        "alt": "OR: Seize cities with Insurrection to keep pressure on the state.",
        "how": [
            "Build Arms Cache to enable Arms Buildup and lower suspicion costs.",
            "Violence draws suspicion — manage it with Scatter or False Flag.",
            "Dynamite Cache makes your arms cache bombings cheaper in suspicion.",
        ],
        "combo": "Partner with Press (Assassination, Propaganda of the Deed) — they spin your violence into converts.",
    },
    "govt": {
        "title": "The Government — Restore order",
        "tagline": "Jail them all. Let history sort them out.",
        "image": "/ai_card_image/Card Images/Martial Law.png",
        "primary": "Jail 8 anarchists to declare order restored.",
        "alt": "OR: 12 anarchists jailed (Overwhelming Force) for a decisive state victory.",
        "how": [
            "Patrol cities to enable Raid and Infiltrate; use Deploy Agents to gather intel.",
            "Garrison cities to convert street→loyal each round; Censorship silences presses.",
            "Martial Law at 8+ destruction points gives you extra cards per round.",
        ],
        "combo": "You don't need allies. Anarchists snitch on each other — use their intel.",
    },
}

CITY_TYPE_ICONS = {
    "industrial": "⚙️",
    "cultural": "📜",
    "port": "⚓",
    "capital": "⭐",
}

# ── CONSTANTS ──

WORKER_RESERVE = 15
HAND_LIMIT = 7
STARTING_HAND = 5
AP_PER_TURN = 1
GOVT_AP_PER_TURN = 1

# Building costs
BUILDING_COST = {"press": 2, "safe_house": 1, "arms_cache": 3}
STAFF_REQUIRED = {"press": 2, "safe_house": 1, "arms_cache": 2}
MAX_PER_CITY = {"press": 2, "safe_house": 3, "arms_cache": 2}

# Win conditions
PRESS_WIN_ELECTIONS = 4        # Win elections in 4 cities (primary)
PRESS_WIN_ALT_PRESSES = 5      # Alt: 5+ press buildings + 2 elections
PRESS_WIN_ALT_ELECTIONS = 2    # Alt elections requirement
ORGANIZER_WIN_NETWORK = 6      # Network Revolution reaches 6+ connected cities
ORGANIZER_WIN_FULL_NETWORK = 8 # Full network win (all 8 cities connected)
MILITANT_WIN_DESTRUCTION = 12  # 12 destruction points
GOVT_WIN_JAILED = 8            # Jail 8 anarchists
INSURRECTION_FIGHTERS = 5

# Rail (Underground Railroad) building — edge between two cities
RAIL_COST_WORKERS = 1  # Organizer workers consumed from each endpoint

# ── CARD POOLS ──
# Each faction draws ONLY from their own pool. No cross-faction draws.

PRESS_CARDS = [
    # ── BUILD (4 copies — Press can't compete without presses on the map) ──
    {"name": "Build Press",       "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place a press in a city with 2+ of your workers."},
    {"name": "Build Press",       "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place a press in a city with 2+ of your workers."},
    {"name": "Build Press",       "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place a press in a city with 2+ of your workers."},
    {"name": "Build Press",       "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place a press in a city with 2+ of your workers."},

    # ── RECRUIT / PLACE WRITERS (6 copies — set up the build cards) ──
    {"name": "Recruit Writers",   "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place 3 writers from reserve into any city. +1 if your press is there."},
    {"name": "Recruit Writers",   "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place 3 writers from reserve into any city. +1 if your press is there."},
    {"name": "Recruit Writers",   "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place 3 writers from reserve into any city. +1 if your press is there."},
    {"name": "Dispatch Writers",  "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place 2 writers from reserve into any city WITHOUT your press (expand reach)."},
    {"name": "Dispatch Writers",  "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Place 2 writers from reserve into any city WITHOUT your press (expand reach)."},
    {"name": "Move Workers",      "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Move up to 2 of your workers to an adjacent city."},

    # ── PROPAGANDA ENGINES (press-powered conversion) ──
    {"name": "Print Run",          "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "In every city with your press: convert 2 loyal→street AND 2 street→green.",
     "combo_with": "organizer", "combo_desc": "Also convert 1 loyal→street in every safe house city."},
    {"name": "Print Run",          "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "In every city with your press: convert 2 loyal→street AND 2 street→green.",
     "combo_with": "organizer", "combo_desc": "Also convert 1 loyal→street in every safe house city."},
    {"name": "Print Run",          "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "In every city with your press: convert 2 loyal→street AND 2 street→green.",
     "combo_with": "organizer", "combo_desc": "Also convert 1 loyal→street in every safe house city."},
    {"name": "Inflammatory Article","type": "action", "pool": "propagandist", "rarity": "uncommon",
     "desc": "In every city with your press: convert 5 street→green.",
     "combo_with": "militant", "combo_desc": "Converts 7 street→green per press but +2 suspicion."},
    {"name": "Inflammatory Article","type": "action", "pool": "propagandist", "rarity": "uncommon",
     "desc": "In every city with your press: convert 5 street→green.",
     "combo_with": "militant", "combo_desc": "Converts 7 street→green per press but +2 suspicion."},
    {"name": "Leaflet Drop",      "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Convert 1 street→green in target city AND 1 in an adjacent city. No press needed."},
    {"name": "Leaflet Drop",      "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Convert 1 street→green in target city AND 1 in an adjacent city. No press needed."},
    {"name": "Leaflet Drop",      "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Convert 1 street→green in target city AND 1 in an adjacent city. No press needed."},

    # ── DEFENSE / REACTIVE ──
    {"name": "Counter-Narrative",  "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Remove 2 suspicion from a city. Convert 1 loyal→street anywhere."},
    {"name": "Counter-Narrative",  "type": "action", "pool": "propagandist", "rarity": "common",
     "desc": "Remove 2 suspicion from a city. Convert 1 loyal→street anywhere."},
    {"name": "Hidden Printer",    "type": "action", "pool": "propagandist", "rarity": "uncommon",
     "desc": "Your press in this city can't be censored for 3 rounds. Also convert 1 loyal→street."},
    {"name": "Hidden Printer",    "type": "action", "pool": "propagandist", "rarity": "uncommon",
     "desc": "Your press in this city can't be censored for 3 rounds. Also convert 1 loyal→street."},
    {"name": "Exposé",            "type": "action", "pool": "propagandist", "rarity": "uncommon",
     "desc": "Reveal all govt assets in a city. Remove informant if present.",
     "combo_with": "militant", "combo_desc": "Militants strike exposed garrison."},
    {"name": "Exposé",            "type": "action", "pool": "propagandist", "rarity": "uncommon",
     "desc": "Reveal all govt assets in a city. Remove informant if present.",
     "combo_with": "militant", "combo_desc": "Militants strike exposed garrison."},
    {"name": "Narrative Spin",    "type": "reaction", "pool": "propagandist", "rarity": "common",
     "desc": "REACTION: After violence in city with press, convert 2 street→green."},
    {"name": "Narrative Spin",    "type": "reaction", "pool": "propagandist", "rarity": "common",
     "desc": "REACTION: After violence in city with press, convert 2 street→green."},
    {"name": "Martyrdom Story",   "type": "reaction", "pool": "propagandist", "rarity": "uncommon",
     "desc": "REACTION: When any anarchist arrested, convert 3 street→green in that city."},
    {"name": "Snitch",            "type": "action", "pool": "propagandist", "rarity": "uncommon",
     "desc": "Name another anarchist's building: it's revealed (patrol+infiltrate). +2 writers to your reserve. 1 of their workers arrested. +2 suspicion."},

    # ── WIN CONDITION ──
    {"name": "Call Election",     "type": "action", "pool": "propagandist", "rarity": "rare",
     "desc": "Win election where green > loyal+street. City permanently yours. Each win CASCADES: +N green in every adjacent city (N = elections won).",
     "combo_with": "organizer", "combo_desc": "Also convert 2 street→green in adjacent cities."},
    {"name": "National Broadsheet","type": "action", "pool": "propagandist", "rarity": "legendary",
     "desc": "Convert 1 loyal→street in EVERY city with press. Need 2+ press cities.",
     "combo_with": "all", "combo_desc": "Convert 2 in every city on the entire map."},
]

ORGANIZER_CARDS = [
    # ── BUILD (10 copies — the network IS the deck) ──
    {"name": "Build Safe House",  "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place safe house in a city where you have an organizer. Costs 1 from reserve."},
    {"name": "Build Safe House",  "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place safe house in a city where you have an organizer. Costs 1 from reserve."},
    {"name": "Build Safe House",  "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place safe house in a city where you have an organizer. Costs 1 from reserve."},
    {"name": "Build Safe House",  "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place safe house in a city where you have an organizer. Costs 1 from reserve."},
    {"name": "Build Safe House",  "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place safe house in a city where you have an organizer. Costs 1 from reserve."},
    {"name": "Lay Underground Rail","type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place a rail between two adjacent cities where you have organizer workers. Links them into your network."},
    {"name": "Lay Underground Rail","type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place a rail between two adjacent cities where you have organizer workers. Links them into your network."},
    {"name": "Lay Underground Rail","type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place a rail between two adjacent cities where you have organizer workers. Links them into your network."},
    {"name": "Safehouse Upgrade", "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Fortify one safe house — survives first raid AND grants +1 organizer card draw per round."},
    {"name": "Safehouse Upgrade", "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Fortify one safe house — survives first raid AND grants +1 organizer card draw per round."},

    # ── RECRUIT (10 copies — all scale with safe house count) ──
    {"name": "Recruit Network",   "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Place 3 organizers in target city. +1 per safe house you own (max 6)."},
    {"name": "Recruit Network",   "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Place 3 organizers in target city. +1 per safe house you own (max 6)."},
    {"name": "Recruit Network",   "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Place 3 organizers in target city. +1 per safe house you own (max 6)."},
    {"name": "General Meeting",   "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place 3 organizers in any city. +1 per 2 safe houses. Draw 1 organizer card."},
    {"name": "General Meeting",   "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place 3 organizers in any city. +1 per 2 safe houses. Draw 1 organizer card."},
    {"name": "General Meeting",   "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place 3 organizers in any city. +1 per 2 safe houses. Draw 1 organizer card."},
    {"name": "Trade Union",       "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place 4 organizers in an industrial city. +1 in every adjacent safe-house city."},
    {"name": "Trade Union",       "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place 4 organizers in an industrial city. +1 in every adjacent safe-house city."},
    {"name": "Community Hall",    "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Place 2 organizers in every safe-house city (max 10). Also free 1 prisoner per safe-house city."},
    {"name": "Dispatch Organizers","type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Place 2 organizers from reserve into any city WITHOUT your safe house (expand network)."},

    # ── NETWORK PROPAGANDA (new card, uses existing Underground Press image) ──
    {"name": "Underground Press", "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "In every city with your safe house: convert 1 loyal→street. No press needed.",
     "combo_with": "propagandist", "combo_desc": "Also convert 1 street→green in every safe-house city."},
    {"name": "Underground Press", "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "In every city with your safe house: convert 1 loyal→street. No press needed.",
     "combo_with": "propagandist", "combo_desc": "Also convert 1 street→green in every safe-house city."},

    # ── LOGISTICS (trimmed — movement is no longer the main lever) ──
    {"name": "Safe Passage",      "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Move up to 4 of your workers between adjacent cities. +1 fresh organizer if destination has a safe house.",
     "combo_with": "propagandist", "combo_desc": "Moved workers arrive as green converts."},
    {"name": "Underground Railroad","type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Move up to 3 workers across entire safe house chain (any distance).",
     "combo_with": "militant", "combo_desc": "Move 5 militants across chain."},
    {"name": "Smuggle",           "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Move 1 building between connected safe house cities. No suspicion.",
     "combo_with": "militant", "combo_desc": "Also move all workers from that building."},

    # ── RESCUE + SUPPORT ──
    {"name": "Mutual Aid",        "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Give 1 worker to another anarchist faction in same city. That faction draws 1 card."},
    {"name": "Mutual Aid",        "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Give 1 worker to another anarchist faction in same city. That faction draws 1 card."},
    {"name": "Forge Papers",      "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Free up to 2 prisoners from jail. They return as street population."},
    {"name": "Forge Papers",      "type": "action", "pool": "organizer", "rarity": "common",
     "desc": "Free up to 2 prisoners from jail. They return as street population."},
    {"name": "Evacuation",        "type": "reaction", "pool": "organizer", "rarity": "common",
     "desc": "REACTION: When raided, save 3 workers (move to adjacent safe house city)."},
    {"name": "Evacuation",        "type": "reaction", "pool": "organizer", "rarity": "common",
     "desc": "REACTION: When raided, save 3 workers (move to adjacent safe house city)."},
    {"name": "Snitch",            "type": "action", "pool": "organizer", "rarity": "uncommon",
     "desc": "Name another anarchist's building: it's revealed (patrol+infiltrate). +2 organizers to your reserve. 1 of their workers arrested. +2 suspicion."},

    # ── SPECIAL + WIN ──
    {"name": "General Strike",    "type": "action", "pool": "organizer", "rarity": "rare",
     "desc": "Industrial cities with safe houses: govt loses 1 card draw per city next round."},
    {"name": "Revolution",        "type": "action", "pool": "organizer", "rarity": "legendary",
     "desc": "All cities in your network with 1+ organizer worker rise simultaneously!",
     "combo_with": "militant", "combo_desc": "Also seize 2 extra adjacent cities via militant assault."},
]

MILITANT_CARDS = [
    {"name": "Arms Buildup",      "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Recruit 4 workers from reserve into city with your arms cache. +1 if dynamite."},
    {"name": "Arms Buildup",      "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Recruit 4 workers from reserve into city with your arms cache. +1 if dynamite."},
    {"name": "Arms Buildup",      "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Recruit 4 workers from reserve into city with your arms cache. +1 if dynamite."},
    {"name": "Move Fighters",     "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Move up to 2 militants to an adjacent city."},
    {"name": "Move Fighters",     "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Move up to 2 militants to an adjacent city."},
    {"name": "Sabotage",          "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Destroy 1 garrison. Need 2+ militants. +2 suspicion. 1 destruction pt.",
     "combo_with": "organizer", "combo_desc": "Saboteurs escape: no suspicion."},
    {"name": "Sabotage",          "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Destroy 1 garrison. Need 2+ militants. +2 suspicion. 1 destruction pt.",
     "combo_with": "organizer", "combo_desc": "Saboteurs escape: no suspicion."},
    {"name": "Assassination",     "type": "action", "pool": "militant", "rarity": "uncommon",
     "desc": "Kill 3 loyalists. 2 street→green. +2 suspicion. 1 destruction pt.",
     "combo_with": "propagandist", "combo_desc": "Spun as heroic: 4 street→green, no fear."},
    {"name": "Assassination",     "type": "action", "pool": "militant", "rarity": "uncommon",
     "desc": "Kill 3 loyalists. 2 street→green. +2 suspicion. 1 destruction pt.",
     "combo_with": "propagandist", "combo_desc": "Spun as heroic: 4 street→green, no fear."},
    {"name": "Scatter",           "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Move all your militants from target city to adjacent cities. Hit and run."},
    {"name": "Scatter",           "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Move all your militants from target city to adjacent cities. Hit and run."},
    {"name": "Bombing",           "type": "action", "pool": "militant", "rarity": "rare",
     "desc": "Destroy ANY building. Kill 2 people. +3 suspicion. 2 destruction pts. Need 2+ militants."},
    {"name": "Bombing",           "type": "action", "pool": "militant", "rarity": "rare",
     "desc": "Destroy ANY building. Kill 2 people. +3 suspicion. 2 destruction pts. Need 2+ militants."},
    {"name": "Dynamite Cache",    "type": "action", "pool": "militant", "rarity": "uncommon",
     "desc": "Upgrade arms cache — bombing/sabotage from this city costs 1 less suspicion."},
    {"name": "False Flag",        "type": "action", "pool": "militant", "rarity": "rare",
     "desc": "Violent action framed on govt. No suspicion, convert 2 loyal→green instead."},
    {"name": "Propaganda of the Deed","type": "action", "pool": "militant", "rarity": "rare",
     "desc": "Kill 4 people. Each kill radicalizes 1 street→green. +5 suspicion. 3 destruction pts.",
     "combo_with": "propagandist", "combo_desc": "Framed as revolution: 4 MORE street→green."},
    {"name": "Reprisal",          "type": "reaction", "pool": "militant", "rarity": "common",
     "desc": "REACTION: After raid, kill 2 loyalists in that city. 1 destruction pt."},
    {"name": "Reprisal",          "type": "reaction", "pool": "militant", "rarity": "common",
     "desc": "REACTION: After raid, kill 2 loyalists in that city. 1 destruction pt."},
    {"name": "Martyr's Bomb",     "type": "reaction", "pool": "militant", "rarity": "rare",
     "desc": "REACTION: When arrested, 1 explodes. Kill 2 loyalists + destroy 1 building. 1 destruction pt."},
    {"name": "Snitch",            "type": "action", "pool": "militant", "rarity": "uncommon",
     "desc": "Name another anarchist's building: it's revealed (patrol+infiltrate). +2 fighters to your reserve. 1 of their workers arrested. +2 suspicion."},
    {"name": "Insurrection",      "type": "action", "pool": "militant", "rarity": "legendary",
     "desc": "SEIZE a city. Need 5+ militants & no garrison. Battle loyalists.",
     "combo_with": "organizer", "combo_desc": "Reinforcements from connected safe house cities."},
    {"name": "Build Arms Cache",  "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Place arms cache in city with 2+ of your workers."},
    {"name": "Recruit Fighters",  "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Place 3 workers from reserve into any city. +1 if arms cache."},
    {"name": "Recruit Fighters",  "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Place 3 workers from reserve into any city. +1 if arms cache."},
    {"name": "Dispatch Fighters", "type": "action", "pool": "militant", "rarity": "common",
     "desc": "Place 2 fighters from reserve into any city WITHOUT your arms cache (spread threat)."},
]

GOVT_CARDS = [
    {"name": "Patrol",            "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Investigate a city. Reveals if anarchists are present."},
    {"name": "Patrol",            "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Investigate a city. Reveals if anarchists are present."},
    {"name": "Patrol",            "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Investigate a city. Reveals if anarchists are present."},
    {"name": "Propaganda Poster", "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Convert 3 street→loyal in a city. +1 if garrison present."},
    {"name": "Propaganda Poster", "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Convert 3 street→loyal in a city. +1 if garrison present."},
    {"name": "Patriotic Rally",   "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Convert 3 street→loyal. If garrison present, +1 garrison stack."},
    {"name": "Patriotic Rally",   "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Convert 3 street→loyal. If garrison present, +1 garrison stack."},
    {"name": "Bread Subsidies",   "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Convert 2 green→street. Win back sympathizers."},
    {"name": "Bread Subsidies",   "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Convert 2 green→street. Win back sympathizers."},
    {"name": "Garrison",          "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Place a garrison. +1 street→loyal. Blocks insurrection."},
    {"name": "Garrison",          "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Place a garrison. +1 street→loyal. Blocks insurrection."},
    {"name": "Garrison",          "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Place a garrison. +1 street→loyal. Blocks insurrection."},
    {"name": "Infiltrate",        "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Full intel on patrolled city. See all workers, buildings."},
    {"name": "Infiltrate",        "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Full intel on patrolled city. See all workers, buildings."},
    {"name": "Raid",              "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Destroy 1 building OR arrest 3 workers. Need patrol/infiltrate."},
    {"name": "Raid",              "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Destroy 1 building OR arrest 3 workers. Need patrol/infiltrate."},
    {"name": "Raid",              "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Destroy 1 building OR arrest 3 workers. Need patrol/infiltrate."},
    {"name": "Telegraph",         "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Patrol 3 adjacent cities at once. Fast intel sweep."},
    {"name": "Curfew",            "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Block all movement in/out of a city for 2 rounds."},
    {"name": "Censorship",        "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Shut down press buildings in a city for 2 rounds."},
    {"name": "Bounty",            "type": "action", "pool": "govt", "rarity": "uncommon",
     "desc": "Post bounty on a city. Any anarchist can snitch for 2 free workers."},
    {"name": "Mass Arrest",       "type": "action", "pool": "govt", "rarity": "rare",
     "desc": "Arrest ALL workers in a city. Need 3+ suspicion. Resets suspicion."},
    {"name": "Show Trial",        "type": "action", "pool": "govt", "rarity": "rare",
     "desc": "Execute 1 prisoner. 2 green→street. If 4+ green, 2 radicalize instead."},
    {"name": "Informant",         "type": "action", "pool": "govt", "rarity": "rare",
     "desc": "Turn prisoner into informant. Ongoing intel in that city."},
    {"name": "Agent Provocateur", "type": "action", "pool": "govt", "rarity": "rare",
     "desc": "Place hidden agent. Next anarchist action there auto +3 suspicion."},
    {"name": "Crackdown",         "type": "action", "pool": "govt", "rarity": "legendary",
     "desc": "Destroy ALL buildings + arrest ALL in a city. But 3 loyal defect."},
    {"name": "Martial Law",       "type": "action", "pool": "govt", "rarity": "legendary",
     "desc": "Shut down a region (city + neighbors). No actions 1 round. 2 loyal→green each city."},
    {"name": "Deploy Agents",     "type": "action", "pool": "govt", "rarity": "common",
     "desc": "Free Patrol on any city (no AP cost mechanic yet — stand-in intel card)."},
]

# Card pools — each faction draws ONLY from their own pool.
# Reaction cards are excluded: the runtime has no trigger mechanism for them yet,
# so they would just clog hands. Definitions above are kept for the printable card
# sheet and in case trigger handlers get wired up later.
CARD_POOLS = {
    "propagandist": [dict(c) for c in PRESS_CARDS if c.get("type") != "reaction"],
    "organizer":    [dict(c) for c in ORGANIZER_CARDS if c.get("type") != "reaction"],
    "militant":     [dict(c) for c in MILITANT_CARDS if c.get("type") != "reaction"],
    "govt":         [dict(c) for c in GOVT_CARDS if c.get("type") != "reaction"],
}

# ── EVENT DECK ──

EVENT_DECK = [
    {"name": "General Strike",      "desc": "Workers stop in industrial cities. Street +2 in each industrial city.",
     "effect": "general_strike"},
    {"name": "Dreyfus Affair",      "desc": "Political scandal! 2 loyal→street in every city.",
     "effect": "crisis"},
    {"name": "World's Fair",        "desc": "Paris booms. Govt gets +3 loyal in Paris.",
     "effect": "fair"},
    {"name": "Army Mutiny",         "desc": "Military unrest. No raids this round. All garrisons -1.",
     "effect": "mutiny"},
    {"name": "Foreign Solidarity",  "desc": "International support. Each anarchist draws 1 extra card.",
     "effect": "solidarity"},
    {"name": "Police Scandal",      "desc": "Corruption exposed! 1 garrison removed from every city.",
     "effect": "police_scandal"},
    {"name": "Foreign Arms Shipment", "desc": "Arms arrive at ports. Whoever controls a port gets 2 free militants.",
     "effect": "arms_shipment"},
    {"name": "Railway Strike",      "desc": "No movement between cities this round.",
     "effect": "rail_strike"},
    {"name": "Colonial War",        "desc": "Conscription! 2 street drafted from every city.",
     "effect": "colonial_war"},
    {"name": "Amnesty Debate",      "desc": "All prisoners released.",
     "effect": "amnesty"},
    {"name": "Church Scandal",      "desc": "Faith shaken. 2 loyal→street in every city.",
     "effect": "church_scandal"},
    {"name": "Harvest Failure",     "desc": "Food crisis. 2 loyal→green in every city (people blame govt).",
     "effect": "harvest_failure"},
]


# ── CITY STATE ──

class CityState:
    def __init__(self, name, population):
        self.name = name
        self.population = population
        self.street = population
        self.loyal = 0
        self.green = 0
        self.dead = 0

        # Workers placed by each anarchist faction (hidden from govt)
        self.workers = {"propagandist": 0, "organizer": 0, "militant": 0}

        # Buildings per faction
        self.buildings = {"propagandist": [], "organizer": [], "militant": []}

        # Government structures
        self.garrison = 0
        self.suspicion = 0
        self.patrolled = False
        self.infiltrated = False

        # Jail
        self.jail = []

        # Flag system: who controls this city
        self.flag = "govt"           # "govt", "neutral", or anarchist role name
        self.flag_owner = "govt"     # faction that owns the flag

        # Seizure / conversion
        self.seized_by = None
        self.shadow_controller = None
        self.converted_by = None

        # Status effects
        self.curfew_rounds = 0
        self.censored_rounds = 0
        self.informant = None
        self.bombed = False
        self.agent_provocateur = False

    @property
    def total_anarchist_workers(self):
        return sum(self.workers.values())

    @property
    def total_buildings(self):
        return sum(len(bl) for bl in self.buildings.values())

    def get_buildings_of_type(self, role, btype):
        return [b for b in self.buildings[role] if b["type"] == btype]

    def count_role_building_type(self, role, btype):
        return len([b for b in self.buildings[role] if b["type"] == btype])

    def dominant_faction(self):
        """Which anarchist faction has most presence (workers + buildings)."""
        scores = {}
        for role in ANARCHIST_ROLES:
            scores[role] = self.workers[role] * 2 + len(self.buildings[role]) * 3
        if not any(scores.values()):
            return None
        best = max(scores, key=scores.get)
        return best if scores[best] > 0 else None

    def update_flag(self):
        """Recalculate who controls this city. Returns True if flag changed."""
        old_flag = self.flag

        # Seized cities stay seized
        if self.seized_by:
            self.flag = self.seized_by
            self.flag_owner = self.seized_by
            return old_flag != self.flag

        # Calculate anarchist vs loyalist strength
        anarchist_strength = self.green + self.total_anarchist_workers
        govt_strength = self.loyal + self.garrison * 3

        if anarchist_strength > govt_strength and anarchist_strength > 0:
            dom = self.dominant_faction()
            self.flag = dom or "neutral"
            self.flag_owner = dom or "neutral"
        elif govt_strength > anarchist_strength:
            self.flag = "govt"
            self.flag_owner = "govt"
        else:
            self.flag = "neutral"
            self.flag_owner = "neutral"

        return old_flag != self.flag

    def apply_drift(self):
        """Population drift each round. Returns description of what changed."""
        changes = []
        anarchist_presence = self.green + self.total_anarchist_workers
        govt_presence = self.loyal + self.garrison * 3

        # Loyalists waver where anarchists are strong
        if anarchist_presence > govt_presence and self.loyal > 0:
            convert = min(1, self.loyal)
            self.loyal -= convert
            self.street += convert
            if convert:
                changes.append(f"-{convert} loyal")

        # Green flee where govt is strong (and no anarchist buildings protect them)
        if govt_presence > anarchist_presence and self.green > 0 and self.total_buildings == 0:
            convert = min(1, self.green)
            self.green -= convert
            self.street += convert
            if convert:
                changes.append(f"-{convert} green")

        # Street people drift toward whoever is stronger
        if self.street > 0:
            if anarchist_presence > govt_presence + 2:
                convert = min(1, self.street)
                self.street -= convert
                self.green += convert
                if convert:
                    changes.append(f"+{convert} green")
            elif govt_presence > anarchist_presence + 2:
                convert = min(1, self.street)
                self.street -= convert
                self.loyal += convert
                if convert:
                    changes.append(f"+{convert} loyal")

        return changes

    def to_dict(self, viewer_role):
        city_type = REGIONS[self.name].get("city_type", "industrial")
        d = {
            "name": self.name,
            "population": self.population,
            "street": self.street,
            "loyal": self.loyal,
            "green": self.green,
            "dead": self.dead,
            "jail": len(self.jail),
            "flag": self.flag,
            "flag_owner": self.flag_owner,
            "garrison": self.garrison,
            "suspicion": self.suspicion,
            "curfew": self.curfew_rounds > 0,
            "censored": self.censored_rounds > 0,
            "seized_by": self.seized_by,
            "city_type": city_type,
            "city_type_icon": CITY_TYPE_ICONS.get(city_type, ""),
            "controller": self.flag,  # compat
            "dominant_faction": self.dominant_faction(),
        }

        if viewer_role in ANARCHIST_ROLES:
            d["workers"] = dict(self.workers)
            d["buildings"] = {
                role: [{"type": b["type"], "staffed": b["staffed"], "disabled": b.get("disabled", 0)}
                       for b in blist]
                for role, blist in self.buildings.items()
            }
            d["total_workers"] = self.total_anarchist_workers
        else:
            d["workers"] = None
            d["buildings"] = None
            d["total_workers"] = None
            accounted = self.street + self.loyal + self.green + self.dead + len(self.jail)
            d["missing"] = self.population - accounted
            # Govt can only see suspicion if they've investigated
            if self.patrolled or self.infiltrated:
                d["suspicion"] = self.suspicion
            else:
                d["suspicion"] = 0  # hidden
            # Bombing reveals anarchist presence (explosions are loud)
            if self.bombed:
                d["bombed"] = True
                d["has_anarchist_presence"] = self.total_anarchist_workers > 0 or self.total_buildings > 0
            if self.patrolled:
                d["patrolled"] = True
                # Safe houses hide organizer workers from patrol
                safe_houses = self.count_role_building_type("organizer", "safe_house")
                hidden = self.workers.get("organizer", 0) if safe_houses > 0 else 0
                visible = self.total_anarchist_workers - hidden + self.total_buildings
                d["has_anarchist_presence"] = visible > 0
            if self.infiltrated:
                d["infiltrated"] = True
                d["intel_workers"] = dict(self.workers)
                d["intel_buildings"] = {
                    role: [{"type": b["type"], "staffed": b["staffed"]} for b in blist]
                    for role, blist in self.buildings.items()
                }
            if self.informant:
                d["has_informant"] = True
                d["informant_faction"] = self.informant
            if self.agent_provocateur:
                d["agent_provocateur"] = True

        return d


# ── GAME STATE ──

class GameState:
    def __init__(self):
        self.round_num = 0
        self.phase = "waiting"
        self.turn_index = 0
        self.current_role = TURN_ORDER[0]
        self.ap_remaining = AP_PER_TURN

        # Worker reserves
        self.reserves = {r: WORKER_RESERVE for r in ANARCHIST_ROLES}

        # Cities
        self.cities = {}
        for name, data in REGIONS.items():
            city = CityState(name, data["pop"])
            starting_loyal = data.get("loyal", 3)
            city.street -= starting_loyal
            city.loyal = starting_loyal
            city.garrison = 1  # Every city starts with 1 garrison
            city.flag = "govt"
            city.flag_owner = "govt"
            self.cities[name] = city

        # Card pools (shared pools, drawn based on territory)
        self.pools = {}
        for pool_name, cards in CARD_POOLS.items():
            pool = [dict(c) for c in cards]
            random.shuffle(pool)
            self.pools[pool_name] = pool
        self.pool_discards = {k: [] for k in CARD_POOLS}

        # Hands and discards (per player)
        self.hands = {r: [] for r in ROLES}
        self.discards = {r: [] for r in ROLES}

        # Build phase tracking
        self.build_phase_done = {r: False for r in ROLES}

        # Cooperation system
        self.pending_combo = None
        self.combo_counter = 0

        # Bounty system
        self.active_bounty = None
        self.snitch_log = []

        # Government intel
        self.patrolled_cities = set()
        self.infiltrated_cities = set()

        # Event system
        self.event_deck = [dict(e) for e in EVENT_DECK]
        random.shuffle(self.event_deck)
        self.current_event = None
        self.no_raids_this_round = False
        self.no_movement_this_round = False
        self.general_strike_penalty = 0

        # Curfews
        self.curfews = {}

        # Discard tracking
        self.discards_this_turn = {r: 0 for r in ROLES}
        self.max_discards_per_turn = 1

        # New win condition trackers
        self.elections_won = set()  # Cities won by election (Press)
        self.revolution_cities = 0  # Cities affected by last revolution (Organizer)
        self.destruction_points = 0  # Militant destruction score

        # Underground Rail network — edges between adjacent cities
        # Stored as set of frozenset({cityA, cityB})
        self.rails = set()

        # UI state
        self.last_played = None
        self.feed = []
        self.total_dead = 0
        self._granted_building_cities = set()

    # ── CORE METHODS ──

    def add_feed(self, role, msg):
        self.feed.append({"round": self.round_num, "role": role, "msg": msg})
        if len(self.feed) > 60:
            self.feed = self.feed[-60:]

    def draw_from_pool(self, pool_name, count=1):
        """Draw cards from a shared pool. Returns list of cards.

        When the pool empties, reshuffle from the role's discard pile (cards
        played this game). Falls back to a fresh copy of CARD_POOLS if even
        discards are empty — guarantees a faction can never run out of cards.
        """
        pool = self.pools[pool_name]
        pool_discard = self.pool_discards[pool_name]
        role_discard = self.discards.get(pool_name, [])
        drawn = []
        for _ in range(count):
            if not pool:
                # 1) prefer pool-level discards (when callers maintain them)
                if pool_discard:
                    pool.extend(pool_discard)
                    pool_discard.clear()
                # 2) pull in per-role discards (what the sim + app_mp actually populate)
                if role_discard:
                    pool.extend(role_discard)
                    role_discard.clear()
                # 3) last resort — reshuffle a fresh copy of the pool so
                #    factions (especially govt) are never permanently dry.
                if not pool and pool_name in CARD_POOLS:
                    pool.extend(dict(c) for c in CARD_POOLS[pool_name])
                random.shuffle(pool)
                self.pools[pool_name] = pool
            if pool:
                drawn.append(pool.pop())
        return drawn

    def _draw(self, role, count=1):
        """Draw cards for a specific role from their faction pool."""
        if role == "govt":
            cards = self.draw_from_pool("govt", count)
        else:
            cards = self.draw_from_pool(role, count)
        for c in cards:
            if len(self.hands[role]) < HAND_LIMIT:
                self.hands[role].append(c)
        return len(cards)

    def draw_territory_cards(self, role):
        """Draw cards based on cities this role controls. Each faction draws only their own cards.
        Every faction also receives at most 1 Dispatch card per round (only if they don't
        already have one in hand) so they always have a way to expand if stuck."""
        # ── DISPATCH cards — max 1 per turn, only if none in hand ──
        DISPATCH_CARD_BY_ROLE = {
            "propagandist": {"name": "Dispatch Writers", "type": "action", "pool": "propagandist", "rarity": "common",
                             "desc": "Place 2 writers from reserve into any city WITHOUT your press (expand reach)."},
            "organizer":    {"name": "Dispatch Organizers","type": "action", "pool": "organizer", "rarity": "common",
                             "desc": "Place 2 organizers from reserve into any city WITHOUT your safe house (expand network)."},
            "militant":     {"name": "Dispatch Fighters", "type": "action", "pool": "militant", "rarity": "common",
                             "desc": "Place 2 fighters from reserve into any city WITHOUT your arms cache (spread threat)."},
            "govt":         {"name": "Deploy Agents",     "type": "action", "pool": "govt", "rarity": "common",
                             "desc": "Free Patrol on any city."},
        }
        # Count relevant buildings (faction must own ≥1 building to get a dispatch)
        if role == "govt":
            building_count = sum(c.garrison for c in self.cities.values())
        else:
            building_count = sum(len(c.buildings[role]) for c in self.cities.values())
        dispatch_template = DISPATCH_CARD_BY_ROLE.get(role)
        if dispatch_template and building_count > 0:
            existing_dispatch = sum(1 for c in self.hands[role] if c["name"] == dispatch_template["name"])
            # Hard cap: at most 1 Dispatch in hand at any time, add at most 1 per round
            if existing_dispatch == 0 and len(self.hands[role]) < HAND_LIMIT:
                self.hands[role].append(dict(dispatch_template))

        if role == "govt":
            loyal_cities = sum(1 for c in self.cities.values() if c.flag == "govt")
            # Baseline floor of 2 — pool now reshuffles from discards, so govt
            # never actually runs out even without a higher draw count.
            draw_count = max(2, loyal_cities)
            # General strike penalty
            if self.general_strike_penalty > 0:
                draw_count = max(1, draw_count - self.general_strike_penalty)
                self.general_strike_penalty = 0  # Reset after applying
            cards = self.draw_from_pool("govt", draw_count)
            for card in cards:
                if len(self.hands[role]) < HAND_LIMIT:
                    self.hands[role].append(card)
            return len(cards)

        # Anarchist: 1 card per controlled city, always from own pool
        controlled = sum(1 for c in self.cities.values()
                        if c.flag == role or (c.curfew_rounds <= 0 and c.flag_owner == role))
        draw_count = max(1, controlled)  # minimum 1 card per round

        # Organizer bonus: network size
        if role == "organizer":
            chain_len = self._longest_safe_house_chain()
            if chain_len >= 3:
                draw_count += min(2, chain_len - 2)

        cards = self.draw_from_pool(role, draw_count)
        for c in cards:
            if len(self.hands[role]) < HAND_LIMIT:
                self.hands[role].append(c)
        return len(cards)

    def draw_event(self):
        if self.event_deck:
            self.current_event = self.event_deck.pop()
            self.apply_event(self.current_event)
        else:
            self.current_event = None

    def apply_event(self, event):
        e = event["effect"]
        if e == "general_strike":
            for name, data in REGIONS.items():
                if data.get("city_type") == "industrial":
                    c = self.cities[name]
                    c.street += 2  # workers flood streets
                    c.loyal = max(0, c.loyal - 1)
        elif e == "crisis":
            for c in self.cities.values():
                convert = min(2, c.loyal)
                c.loyal -= convert
                c.street += convert
        elif e == "fair":
            p = self.cities["Paris"]
            convert = min(3, p.street)
            p.street -= convert
            p.loyal += convert
        elif e == "mutiny":
            self.no_raids_this_round = True
            for c in self.cities.values():
                c.garrison = max(0, c.garrison - 1)
        elif e == "solidarity":
            for r in ANARCHIST_ROLES:
                cards = self.draw_from_pool(r, 1)
                for c in cards:
                    if len(self.hands[r]) < HAND_LIMIT:
                        self.hands[r].append(c)
        elif e == "police_scandal":
            for c in self.cities.values():
                c.garrison = max(0, c.garrison - 1)
        elif e == "arms_shipment":
            for name, data in REGIONS.items():
                if data.get("city_type") == "port":
                    city = self.cities[name]
                    if city.flag in ANARCHIST_ROLES:
                        # Controller gets 2 free militants
                        city.workers["militant"] += 2
                        self.add_feed(city.flag, f"Arms shipment claimed in {name}! +2 militants")
        elif e == "rail_strike":
            self.no_movement_this_round = True
        elif e == "colonial_war":
            for c in self.cities.values():
                drafted = min(2, c.street)
                c.street -= drafted
                c.dead += drafted
                self.total_dead += drafted
        elif e == "amnesty":
            for c in self.cities.values():
                for j in c.jail:
                    c.street += 1
                c.jail = []
        elif e == "church_scandal":
            for c in self.cities.values():
                convert = min(2, c.loyal)
                c.loyal -= convert
                c.street += convert
        elif e == "harvest_failure":
            for c in self.cities.values():
                convert = min(2, c.loyal)
                c.loyal -= convert
                c.green += convert
        self.add_feed("event", f"EVENT: {event['name']} — {event['desc']}")

    # ── TURN MANAGEMENT ──

    def start_round(self):
        """Begin a new round."""
        self.round_num += 1
        self.turn_index = 0
        self.current_role = TURN_ORDER[0]
        self.ap_remaining = AP_PER_TURN
        self.discards_this_turn = {r: 0 for r in ROLES}
        self.no_raids_this_round = False
        self.no_movement_this_round = False

        if self.round_num == 1:
            self.phase = "build"
            self.build_phase_done = {r: False for r in ROLES}
        else:
            self.phase = "action"

            # ── Passive building income ──
            # Staffed press buildings generate +1 propagandist reserve each
            press_income = 0
            for c in self.cities.values():
                press_income += sum(
                    1 for b in c.get_buildings_of_type("propagandist", "press")
                    if b["staffed"] >= STAFF_REQUIRED["press"] and c.censored_rounds <= 0
                )
            if press_income > 0:
                self.reserves["propagandist"] = self.reserves.get("propagandist", 0) + press_income
                self.add_feed("propagandist", f"🗞️ Press income: +{press_income} reserve worker(s)")

            # Staffed arms caches generate +1 militant reserve each
            arms_income = 0
            for c in self.cities.values():
                arms_income += sum(
                    1 for b in c.get_buildings_of_type("militant", "arms_cache")
                    if b["staffed"] >= STAFF_REQUIRED["arms_cache"]
                )
            if arms_income > 0:
                self.reserves["militant"] = self.reserves.get("militant", 0) + arms_income
                self.add_feed("militant", f"💣 Arms cache income: +{arms_income} reserve worker(s)")

            # Staffed safe houses generate +1 organizer reserve worker each (per round)
            # Fortified safe houses ALSO grant +1 organizer card draw per round (max +2).
            sh_income = 0
            fortified_draw = 0
            for c in self.cities.values():
                for b in c.get_buildings_of_type("organizer", "safe_house"):
                    if b["staffed"] >= STAFF_REQUIRED["safe_house"]:
                        sh_income += 1
                        if b.get("fortified"):
                            fortified_draw += 1
            if sh_income > 0:
                self.reserves["organizer"] = self.reserves.get("organizer", 0) + sh_income
                self.add_feed("organizer", f"🏠 Safe house income: +{sh_income} reserve worker(s)")
            if fortified_draw > 0:
                bonus = min(2, fortified_draw)
                extra = self._draw("organizer", bonus)
                self.add_feed("organizer", f"🏰 Fortified network: +{extra} organizer card(s)")

            # Each garrison converts +1 street→loyal per round
            garrison_income = 0
            for c in self.cities.values():
                if c.garrison > 0 and c.street > 0:
                    conv = min(c.garrison, c.street)
                    c.street -= conv
                    c.loyal += conv
                    garrison_income += conv
            if garrison_income > 0:
                self.add_feed("govt", f"🛡️ Garrison income: {garrison_income} street→loyal")

            # Population drift in every city
            for name, city in self.cities.items():
                city.apply_drift()

            # Update all flags
            flag_changes = []
            for name, city in self.cities.items():
                old_flag = city.flag
                city.update_flag()
                if city.flag != old_flag:
                    new_name = FACTION_NAMES.get(city.flag, city.flag)
                    flag_changes.append(f"{name} → {new_name}")
            if flag_changes:
                self.add_feed("system", f"🏴 FLAGS CHANGE: {', '.join(flag_changes)}")

            # Grant free building card when anarchist flags a city
            for name, city in self.cities.items():
                if city.flag in ANARCHIST_ROLES and name not in self._granted_building_cities:
                    self._granted_building_cities.add(name)
                    bldg_role = city.flag
                    bldg_cards = {
                        "propagandist": {"name": "Build Press", "type": "action", "pool": "propagandist", "rarity": "common",
                                         "desc": "Place a press in a city with 2+ of your workers."},
                        "organizer": {"name": "Build Safe House", "type": "action", "pool": "organizer", "rarity": "common",
                                      "desc": "Place safe house in city with 2+ of your workers."},
                        "militant": {"name": "Build Arms Cache", "type": "action", "pool": "militant", "rarity": "common",
                                     "desc": "Place arms cache in city with 2+ of your workers."},
                    }
                    if bldg_role in bldg_cards and len(self.hands[bldg_role]) < HAND_LIMIT:
                        self.hands[bldg_role].append(bldg_cards[bldg_role])
                        self.add_feed(bldg_role, f"City controlled! Free building card for {name}!")

            # Territory-based card income
            for role in ROLES:
                self.draw_territory_cards(role)

            # Auto-deal special cards when conditions are met
            # Press: auto-deal Call Election when city has green > loyal+street
            for city_name, city in self.cities.items():
                if city_name not in self.elections_won:
                    if city.green > city.loyal + city.street:
                        # Check if Press already has Call Election in hand
                        has_election = any(c["name"] == "Call Election" for c in self.hands["propagandist"])
                        if not has_election:
                            self.hands["propagandist"].append({
                                "name": "Call Election", "type": "action", "pool": "propagandist",
                                "desc": "Win an election in a city where sympathizers outnumber loyalists+uncommitted.",
                                "combo_with": "organizer", "combo_desc": "Also convert 2 street→green in adjacent cities.",
                                "rarity": "rare",
                            })
                            self.add_feed("propagandist", f"Election possible in {city_name}!")
                            break  # Only one per round

            # Organizer: auto-deal Revolution when 3+ connected safe houses with 2+ workers
            safe_cities = [n for n, c in self.cities.items()
                           if c.count_role_building_type("organizer", "safe_house") > 0
                           and c.workers["organizer"] >= 2]
            if len(safe_cities) >= 3:
                has_rev = any(c["name"] == "Revolution" for c in self.hands["organizer"])
                if not has_rev:
                    self.hands["organizer"].append({
                        "name": "Revolution", "type": "action", "pool": "organizer",
                        "desc": "ALL cities in your safe house network with 2+ organizer workers rise simultaneously!",
                        "combo_with": "militant", "combo_desc": "Only need 1 organizer worker per city.",
                        "rarity": "legendary",
                    })
                    self.add_feed("organizer", f"Revolution conditions met! ({len(safe_cities)} cities ready)")

            # Organizer: auto-deal Forge Papers when 3+ organizers are jailed anywhere.
            # "Place build → kick off → get our people out of jail" — the jailbreak loop.
            orgs_jailed = sum(
                1 for c in self.cities.values()
                for prisoner in c.jail
                if prisoner["role"] == "organizer"
            )
            if orgs_jailed >= 3:
                has_forge = any(c["name"] == "Forge Papers" for c in self.hands["organizer"])
                if not has_forge and len(self.hands["organizer"]) < HAND_LIMIT:
                    self.hands["organizer"].append({
                        "name": "Forge Papers", "type": "action", "pool": "organizer",
                        "desc": "Free up to 2 prisoners from jail. They return as street population.",
                        "rarity": "common",
                    })
                    self.add_feed("organizer", f"🗝️ {orgs_jailed} organizers jailed — Forge Papers rushed to hand")

            # Govt bonus: martial law at 8+ destruction gives extra cards
            if self.destruction_points >= 8:
                martial_cards = self.draw_from_pool("govt", 2)
                for c in martial_cards:
                    if len(self.hands["govt"]) < HAND_LIMIT:
                        self.hands["govt"].append(c)
                self.add_feed("govt", "MARTIAL LAW: +2 bonus cards")

            # Draw event
            self.draw_event()

            # Process jail releases (2 round sentences)
            for c in self.cities.values():
                remaining = []
                for j in c.jail:
                    if self.round_num - j["turn"] >= 2:
                        c.street += 1
                    else:
                        remaining.append(j)
                c.jail = remaining

            # Tick curfews
            expired = []
            for city_name, rounds in self.curfews.items():
                self.curfews[city_name] = rounds - 1
                if self.curfews[city_name] <= 0:
                    expired.append(city_name)
                    self.cities[city_name].curfew_rounds = 0
            for city_name in expired:
                del self.curfews[city_name]

            # Tick censorship
            for c in self.cities.values():
                if c.censored_rounds > 0:
                    c.censored_rounds -= 1

            # Censored cities lose green (propaganda suppressed)
            for c in self.cities.values():
                if c.censored_rounds > 0 and c.green > 0:
                    decay = min(1, c.green)
                    c.green -= decay
                    c.street += decay

        self.add_feed("system", f"══ Round {self.round_num} begins ══")

    def place_hq(self, role, city_name):
        """Build phase: place HQ + auto-staff + auto-recruit 2 workers."""
        if role not in ANARCHIST_ROLES:
            return False, "Government doesn't place HQ"
        if self.build_phase_done.get(role):
            return False, "Already placed your HQ"
        if city_name not in self.cities:
            return False, "Invalid city"
        btype = {"propagandist": "press", "organizer": "safe_house", "militant": "arms_cache"}[role]
        ok, msg = self.place_building(role, city_name, btype)
        if not ok:
            return False, msg
        self.staff_building(role, city_name, btype)
        self.staff_building(role, city_name, btype)
        for _ in range(2):
            if self.reserves[role] > 0:
                self.reserves[role] -= 1
                self.cities[city_name].workers[role] += 1
        self.cities[city_name].update_flag()
        self.add_feed(role, f"Established HQ in {city_name}!")
        self.build_phase_done[role] = True
        return True, "ok"

    def finish_build_phase(self, role):
        """Mark a player as done with build phase."""
        self.build_phase_done[role] = True
        if all(self.build_phase_done.values()):
            self.phase = "action"
            self.turn_index = 0
            self.current_role = TURN_ORDER[0]
            self.ap_remaining = AP_PER_TURN
            # Deal starting hands
            for r in ROLES:
                if r == "govt":
                    cards = self.draw_from_pool("govt", STARTING_HAND)
                else:
                    cards = self.draw_from_pool(r, STARTING_HAND)
                for c in cards:
                    self.hands[r].append(c)
            self.add_feed("system", "Build phase complete — action phase begins")
            return True
        return False

    def advance_turn(self):
        """Advance to next player's turn. Returns (winner, reason) or (None, None)."""
        self.ap_remaining -= 1
        if self.ap_remaining > 0:
            return None, None

        winner, reason = self.check_win()
        if winner:
            return winner, reason

        self.turn_index = (self.turn_index + 1) % len(TURN_ORDER)
        self.current_role = TURN_ORDER[self.turn_index]
        self.ap_remaining = GOVT_AP_PER_TURN if self.current_role == "govt" else AP_PER_TURN
        self.discards_this_turn[self.current_role] = 0

        if self.turn_index == 0:
            self.start_round()

        return None, None

    def check_win(self):
        """Check asymmetric victory conditions."""
        if self.round_num < 3:
            return None, None

        # Press primary: won elections in N cities
        if len(self.elections_won) >= PRESS_WIN_ELECTIONS:
            return "propagandist", f"The Press won {len(self.elections_won)} elections! Democracy prevails!"

        # Press alt: 5+ press buildings across distinct cities + 2 elections ("Mass Press")
        press_cities = sum(1 for c in self.cities.values()
                           if c.count_role_building_type("propagandist", "press") > 0)
        if press_cities >= PRESS_WIN_ALT_PRESSES and len(self.elections_won) >= PRESS_WIN_ALT_ELECTIONS:
            return "propagandist", f"Mass Press! {press_cities} press cities + {len(self.elections_won)} elections — the narrative is ours!"

        # Organizer primary: Network Revolution — 6+ cities rose in the last Revolution
        if self.revolution_cities >= ORGANIZER_WIN_NETWORK:
            return "organizer", f"NETWORK REVOLUTION! {self.revolution_cities} cities rose simultaneously!"

        # Organizer alt: Full Network — connected network covers all cities
        network_size = len(self._get_network_cities())
        if network_size >= ORGANIZER_WIN_FULL_NETWORK:
            return "organizer", f"FULL NETWORK — {network_size} cities linked. The country is one underground."

        # Militant: destruction threshold
        if self.destruction_points >= MILITANT_WIN_DESTRUCTION:
            return "militant", f"The Militants destroyed everything! {self.destruction_points} destruction points!"

        # Govt: jailed N anarchists
        total_jailed = sum(len(c.jail) for c in self.cities.values())
        if total_jailed >= GOVT_WIN_JAILED:
            return "govt", f"The Government jailed {total_jailed} anarchists! Order restored!"

        # Govt alt-win: eliminated a faction
        for faction in ANARCHIST_ROLES:
            has_buildings = any(c.buildings[faction] for c in self.cities.values())
            has_workers = any(c.workers[faction] > 0 for c in self.cities.values())
            if not has_buildings and not has_workers and self.reserves.get(faction, 0) == 0:
                return "govt", f"The Government eliminated {FACTION_NAMES[faction]}!"

        return None, None

    # ── NETWORK HELPERS (safe houses + underground rails) ──

    def _network_nodes(self):
        """Cities that are part of the organizer network:
        have a safe house, OR are an endpoint of a rail."""
        nodes = set(n for n, c in self.cities.items()
                    if c.count_role_building_type("organizer", "safe_house") > 0)
        for pair in self.rails:
            for city in pair:
                nodes.add(city)
        return nodes

    def _network_neighbors(self, city, nodes=None):
        """Adjacent cities connected via the network (adjacency among nodes OR a rail link)."""
        if nodes is None:
            nodes = self._network_nodes()
        out = set()
        # Map-adjacent neighbors (only if both are in the network)
        for nb in REGIONS[city]["neighbors"]:
            if nb in nodes:
                out.add(nb)
        # Rail-linked neighbors (both endpoints are implicitly in the network)
        for pair in self.rails:
            if city in pair:
                for other in pair:
                    if other != city:
                        out.add(other)
        return out

    def _get_network_cities(self):
        """Largest connected component of the organizer network."""
        nodes = self._network_nodes()
        if not nodes:
            return []
        best = []
        unvisited = set(nodes)
        while unvisited:
            start = next(iter(unvisited))
            visited = set()
            queue = [start]
            while queue:
                cur = queue.pop(0)
                if cur in visited:
                    continue
                visited.add(cur)
                for nb in self._network_neighbors(cur, nodes):
                    if nb not in visited:
                        queue.append(nb)
            unvisited -= visited
            if len(visited) > len(best):
                best = list(visited)
        return best

    def _longest_safe_house_chain(self):
        """Back-compat: returns size of largest network component."""
        return len(self._get_network_cities())

    def _has_safe_house_chain(self, from_city, to_city):
        """True if from_city and to_city are in the same network component
        (via safe houses and/or rails)."""
        nodes = self._network_nodes()
        if from_city not in nodes and to_city not in nodes:
            return False
        # BFS
        if from_city == to_city:
            return True
        visited = set()
        queue = [from_city]
        if from_city not in nodes:
            # Starting city isn't in network; can't chain
            return False
        while queue:
            cur = queue.pop(0)
            if cur == to_city:
                return True
            if cur in visited:
                continue
            visited.add(cur)
            for nb in self._network_neighbors(cur, nodes):
                if nb not in visited:
                    queue.append(nb)
        return False

    def _get_safe_house_chain_cities(self):
        """Back-compat alias: returns cities in the largest network component."""
        return self._get_network_cities()

    # ── RAIL PLACEMENT ──

    def place_rail(self, city_a, city_b):
        """Place an underground rail between two adjacent cities."""
        if city_a == city_b:
            return False, "Cannot lay rail to same city"
        if city_a not in REGIONS or city_b not in REGIONS:
            return False, "Unknown city"
        if city_b not in REGIONS[city_a]["neighbors"]:
            return False, "Cities must be adjacent"
        pair = frozenset({city_a, city_b})
        if pair in self.rails:
            return False, "Rail already exists here"
        # Need organizer presence in both
        ca = self.cities[city_a]
        cb = self.cities[city_b]
        if ca.workers["organizer"] < RAIL_COST_WORKERS or cb.workers["organizer"] < RAIL_COST_WORKERS:
            return False, f"Need {RAIL_COST_WORKERS}+ organizer worker in each endpoint city"
        self.rails.add(pair)
        return True, "ok"

    # ── BUILDING OPERATIONS ──

    def can_build(self, role, city_name, btype):
        city = self.cities[city_name]
        current = city.count_role_building_type(role, btype)
        max_allowed = MAX_PER_CITY.get(btype, 2)
        if current >= max_allowed:
            return False, f"Max {max_allowed} {btype} per city"
        cost = BUILDING_COST.get(btype, 2)
        if self.reserves[role] < cost:
            return False, f"Need {cost} workers in reserve (have {self.reserves[role]})"
        # Press can build in cities adjacent to elected cities
        if role == "propagandist" and btype == "press":
            adjacent_to_elected = any(
                city_name in REGIONS[ec]["neighbors"]
                for ec in self.elections_won
                if ec in REGIONS
            )
            if adjacent_to_elected:
                return True, "ok"
        return True, "ok"

    def place_building(self, role, city_name, btype):
        ok, msg = self.can_build(role, city_name, btype)
        if not ok:
            return False, msg
        city = self.cities[city_name]
        cost = BUILDING_COST.get(btype, 2)
        self.reserves[role] -= cost
        city.buildings[role].append({"type": btype, "staffed": 0, "disabled": 0})
        city.update_flag()
        self.add_feed(role, f"Built {btype.replace('_', ' ')} in {city_name}")
        return True, "ok"

    def staff_building(self, role, city_name, btype, count=1):
        city = self.cities[city_name]
        buildings = city.get_buildings_of_type(role, btype)
        if not buildings:
            return False, f"No {btype} here"
        staff_needed = STAFF_REQUIRED.get(btype, 1)
        for b in buildings:
            space = staff_needed - b["staffed"]
            if space > 0:
                actual = min(count, space, self.reserves[role])
                if actual <= 0:
                    return False, "No workers in reserve"
                self.reserves[role] -= actual
                b["staffed"] += actual
                city.workers[role] += actual
                city.update_flag()
                return True, f"Staffed {actual} workers"
        return False, "All buildings fully staffed"

    def recruit_worker(self, role, city_name):
        city = self.cities[city_name]
        if not city.buildings[role]:
            return False, "No building in this city"
        if self.reserves[role] <= 0:
            return False, "No workers in reserve"
        self.reserves[role] -= 1
        city.workers[role] += 1
        city.update_flag()
        return True, "ok"

    def destroy_building(self, city_name, role, btype=None):
        city = self.cities[city_name]
        buildings = city.buildings[role]
        if not buildings:
            return False, "No buildings to destroy"
        target = None
        for i, b in enumerate(buildings):
            if btype is None or b["type"] == btype:
                target = (i, b)
                break
        if not target:
            return False, f"No {btype} found"
        idx, bldg = target
        jailed = bldg["staffed"]
        for _ in range(jailed):
            city.jail.append({"role": role, "turn": self.round_num})
        city.workers[role] = max(0, city.workers[role] - jailed)
        destroyed_type = bldg["type"]
        buildings.pop(idx)
        city.update_flag()

        # Anarchist building destroyed → grant a replacement Build card so they can rebuild
        if role in ANARCHIST_ROLES:
            replacement_cards = {
                "propagandist": {"name": "Build Press", "type": "action", "pool": "propagandist", "rarity": "common",
                                 "desc": "Place a press in a city with 2+ of your workers."},
                "organizer":    {"name": "Build Safe House", "type": "action", "pool": "organizer", "rarity": "common",
                                 "desc": "Place safe house in a city where you have an organizer. Costs 1 from reserve."},
                "militant":     {"name": "Build Arms Cache", "type": "action", "pool": "militant", "rarity": "common",
                                 "desc": "Place arms cache in city with 2+ of your workers."},
            }
            if len(self.hands[role]) < HAND_LIMIT:
                self.hands[role].append(replacement_cards[role])
                self.add_feed(role, f"{destroyed_type.replace('_', ' ').title()} lost in {city_name} — rebuild card granted.")

        return True, f"Destroyed {destroyed_type} ({jailed} jailed)"

    # ── CARD EXECUTION ──

    def execute_card(self, role, card_name, target_city, extra=None):
        """Execute a card. Returns (success, message, combo_request)."""
        city = self.cities.get(target_city) if target_city else None
        extra = extra or {}
        combo_request = None
        self.last_played = {"role": role, "card_name": card_name, "target_city": target_city}

        # Agent provocateur: auto-add suspicion when anarchists act
        if city and city.agent_provocateur and role in ANARCHIST_ROLES:
            city.suspicion = min(5, city.suspicion + 3)
            city.agent_provocateur = False  # One-time trap
            self.add_feed("govt", f"Agent provocateur triggered in {target_city}! +3 suspicion")

        # ── PRESS CARDS ──

        if card_name == "Print Run":
            # Runs in EVERY staffed press city (if you have 2+, spreads automatically)
            press_cities = [n for n, c in self.cities.items()
                            if any(p["staffed"] >= STAFF_REQUIRED["press"] for p in c.get_buildings_of_type("propagandist", "press"))
                            and c.censored_rounds <= 0]
            if not press_cities:
                return False, "Need a staffed, uncensored press", None
            total_loyal = 0
            total_green = 0
            for cname in press_cities:
                c = self.cities[cname]
                conv_loyal = min(2, c.loyal)
                c.loyal -= conv_loyal
                c.street += conv_loyal
                conv_green = min(2, c.street)
                c.street -= conv_green
                c.green += conv_green
                c.update_flag()
                total_loyal += conv_loyal
                total_green += conv_green
            if len(press_cities) >= 2:
                self.add_feed(role, f"Print Run across {len(press_cities)} presses: {total_loyal} shaken, {total_green} radicalized")
            else:
                self.add_feed(role, f"Print Run in {press_cities[0]}: {total_loyal} shaken, {total_green} radicalized")
            combo_request = {"combo_with": "organizer"}
            return True, "ok", combo_request

        elif card_name == "Inflammatory Article":
            # Runs in EVERY staffed press city (auto-spreads if you have 2+)
            press_cities = [n for n, c in self.cities.items()
                            if any(p["staffed"] >= STAFF_REQUIRED["press"] for p in c.get_buildings_of_type("propagandist", "press"))
                            and c.censored_rounds <= 0]
            if not press_cities:
                return False, "Need a staffed, uncensored press", None
            total = 0
            for cname in press_cities:
                c = self.cities[cname]
                conv = min(5, c.street)
                c.street -= conv
                c.green += conv
                c.update_flag()
                total += conv
            if len(press_cities) >= 2:
                self.add_feed(role, f"Inflammatory Article across {len(press_cities)} presses: {total} radicalized!")
            else:
                self.add_feed(role, f"Inflammatory Article in {press_cities[0]}: {total} radicalized!")
            combo_request = {"combo_with": "militant"}
            return True, "ok", combo_request

        elif card_name == "Counter-Narrative":
            if not city:
                return False, "Choose a city", None
            removed = min(2, city.suspicion)
            city.suspicion -= removed
            # Convert 1 loyal→street in the target city (crack the govt line)
            converted = 0
            if city.loyal > 0:
                city.loyal -= 1
                city.street += 1
                converted = 1
            city.update_flag()
            self.add_feed(role, f"Counter-Narrative in {target_city}: -{removed} suspicion, {converted} loyal→street")
            return True, "ok", None

        elif card_name == "Recruit Writers":
            if not city:
                return False, "Choose a city", None
            # 3 workers, +1 bonus if the target city has one of our presses
            base = 3
            has_press = bool(city.get_buildings_of_type("propagandist", "press"))
            target_amt = base + (1 if has_press else 0)
            placed = min(target_amt, self.reserves.get("propagandist", 0))
            if placed <= 0:
                return False, "No reserve workers", None
            self.reserves["propagandist"] -= placed
            city.workers["propagandist"] += placed
            city.update_flag()
            bonus_msg = " (+press bonus)" if has_press and placed >= base + 1 else ""
            self.add_feed(role, f"Recruited {placed} writers in {target_city}{bonus_msg}")
            return True, "ok", None

        elif card_name == "Dispatch Writers":
            if not city:
                return False, "Choose a city without your press", None
            if city.count_role_building_type("propagandist", "press") > 0:
                return False, "Must target a city without your press", None
            placed = min(2, self.reserves.get("propagandist", 0))
            if placed <= 0:
                return False, "No reserve workers", None
            self.reserves["propagandist"] -= placed
            city.workers["propagandist"] += placed
            city.update_flag()
            self.add_feed(role, f"Dispatch Writers → {target_city}: +{placed}")
            return True, "ok", None

        elif card_name == "Leaflet Drop":
            if not city:
                return False, "Choose a city", None
            conv1 = min(1, city.street)
            city.street -= conv1
            city.green += conv1
            # Also 1 in adjacent city
            adj_conv = 0
            for nb_name in REGIONS.get(target_city, {}).get("neighbors", []):
                nb = self.cities[nb_name]
                if nb.street > 0:
                    nb.street -= 1
                    nb.green += 1
                    adj_conv += 1
                    break
            self.add_feed(role, f"Leaflet Drop in {target_city}: +{conv1} green, +{adj_conv} in neighbor")
            return True, "ok", None

        elif card_name == "Narrative Spin":
            # Reaction card — handled differently
            return False, "Reaction cards are played automatically", None

        elif card_name == "Martyrdom Story":
            return False, "Reaction cards are played automatically", None

        elif card_name == "National Broadsheet":
            # Any press counts (staffed OR not), as long as it's not censored.
            # Lowered threshold 3→2 — Press struggled to ever reach 3.
            press_cities = [n for n, c in self.cities.items()
                           if c.get_buildings_of_type("propagandist", "press") and c.censored_rounds <= 0]
            if len(press_cities) < 2:
                return False, f"Need press in 2+ uncensored cities (have {len(press_cities)})", None
            total = 0
            for cname in press_cities:
                c = self.cities[cname]
                conv = min(2, c.loyal)  # was 1; now scales with the weight of 2+ presses
                c.loyal -= conv
                c.street += conv
                total += conv
            self.add_feed(role, f"National Broadsheet through {len(press_cities)} presses! {total} loyalists shaken!")
            combo_request = {"combo_with": "all"}
            return True, "ok", combo_request

        elif card_name == "Exposé":
            if not city:
                return False, "Choose a city", None
            revealed = []
            if city.garrison > 0:
                revealed.append(f"garrison ({city.garrison})")
            if city.informant:
                revealed.append(f"informant ({FACTION_NAMES.get(city.informant, '')})")
                city.informant = None
            self.add_feed(role, f"Exposé in {target_city}: {', '.join(revealed) if revealed else 'nothing found'}")
            combo_request = {"combo_with": "militant"}
            return True, "ok", combo_request

        elif card_name == "Move Workers" and role == "propagandist":
            if not city:
                return False, "Choose destination city", None
            from_city = extra.get("from_city")
            if not from_city:
                # Auto-find adjacent city with our workers
                for nb in REGIONS.get(target_city, {}).get("neighbors", []):
                    if self.cities[nb].workers.get("propagandist", 0) > 0:
                        from_city = nb
                        break
            if not from_city:
                return False, "No workers in adjacent city", None
            if target_city not in REGIONS.get(from_city, {}).get("neighbors", []):
                return False, "Cities must be adjacent", None
            fc = self.cities[from_city]
            moved = min(3, fc.workers.get("propagandist", 0))
            if moved == 0:
                return False, "No workers to move", None
            fc.workers["propagandist"] -= moved
            city.workers["propagandist"] += moved
            # Press-arrival bonus: +1 fresh worker from reserve if destination has a press
            bonus = 0
            if city.get_buildings_of_type("propagandist", "press") and self.reserves.get("propagandist", 0) > 0:
                bonus = 1
                self.reserves["propagandist"] -= 1
                city.workers["propagandist"] += 1
            fc.update_flag()
            city.update_flag()
            extra_msg = f" (+{bonus} recruit joined the press)" if bonus else ""
            self.add_feed(role, f"Moved {moved} workers {from_city}→{target_city}{extra_msg}")
            return True, "ok", None

        elif card_name == "Hidden Printer":
            # Former "Underground Press" (Press). Image reassigned to Organizer.
            if not city:
                return False, "Choose a city", None
            presses = city.get_buildings_of_type("propagandist", "press")
            if not presses:
                return False, "No press here", None
            city.censored_rounds = -3  # Negative = immune to censorship for 3 rounds
            converted = min(1, city.loyal)
            city.loyal -= converted
            city.street += converted
            self.add_feed(role, f"Hidden Printer in {target_city}: censor-proof! +{converted} street")
            return True, "ok", None

        elif card_name == "Underground Press":
            # Organizer card — network-wide propaganda without needing a press.
            sh_cities = [n for n, c in self.cities.items()
                         if c.count_role_building_type("organizer", "safe_house") > 0]
            if not sh_cities:
                return False, "Need at least 1 safe house", None
            total = 0
            for cname in sh_cities:
                c = self.cities[cname]
                if c.loyal > 0:
                    c.loyal -= 1
                    c.street += 1
                    total += 1
            self.add_feed(role, f"UNDERGROUND PRESS runs through {len(sh_cities)} safe houses! {total} loyalists shaken")
            combo_request = {"combo_with": "propagandist"}
            return True, "ok", combo_request

        elif card_name == "Build Press":
            if not city:
                return False, "Choose a city", None
            if city.workers.get("propagandist", 0) < 2:
                return False, "Need 2+ propagandist workers here", None
            ok, msg = self.place_building("propagandist", target_city, "press")
            if ok:
                # Auto-staff from the workers already in the city (they're the
                # ones who built it). Don't pull from reserves — the city had
                # the required workers, so use them.
                b = city.buildings["propagandist"][-1]
                b["staffed"] = STAFF_REQUIRED["press"]
            return ok, msg, None

        elif card_name == "Call Election":
            if not city:
                return False, "Choose a city", None
            if target_city in self.elections_won:
                return False, "Already won election here", None
            if city.green <= city.loyal + city.street:
                return False, f"Need sympathizers ({city.green}) > loyalists+uncommitted ({city.loyal + city.street})", None
            # Win the election
            self.elections_won.add(target_city)
            city.flag = "propagandist"
            city.flag_owner = "propagandist"
            city.seized_by = None  # Elections override seizure
            # ── CASCADE: each existing election makes the next one bigger ──
            # spread = 1 + elections_already_won (so 1st win = 2 green, 2nd = 3, 3rd = 4, 4th = 5)
            spread_amount = 1 + len(self.elections_won)  # elections_won already includes this one
            total_spread = 0
            for nb_name in REGIONS.get(target_city, {}).get("neighbors", []):
                nb_city = self.cities[nb_name]
                spread = min(spread_amount, nb_city.street)
                nb_city.street -= spread
                nb_city.green += spread
                total_spread += spread
            # MOMENTUM BONUSES:
            # - Every election: +2 writers to reserve (campaign donations roll in)
            # - 2nd+ election: draw 1 extra press card (momentum)
            # - 3rd+ election: +1 loyal→street in every city with your press (national mood shift)
            elections_total = len(self.elections_won)
            self.reserves["propagandist"] = min(WORKER_RESERVE, self.reserves.get("propagandist", 0) + 2)
            if elections_total >= 2:
                self._draw("propagandist", 1)
            national_mood = 0
            if elections_total >= 3:
                for cname2, c2 in self.cities.items():
                    if c2.get_buildings_of_type("propagandist", "press") and c2.loyal > 0:
                        c2.loyal -= 1
                        c2.street += 1
                        national_mood += 1
            msg = (
                f"ELECTION #{elections_total} WON in {target_city}! "
                f"+{total_spread} green across neighbors, +2 writers"
            )
            if elections_total >= 2:
                msg += ", +1 card"
            if national_mood > 0:
                msg += f", {national_mood} national mood shift"
            self.add_feed(role, msg)
            combo_request = {"combo_with": "organizer"}
            return True, "ok", combo_request

        # ── ORGANIZER CARDS ──

        elif card_name == "Safe Passage":
            from_city = extra.get("from_city")
            to_city = extra.get("to_city")
            if self.no_movement_this_round:
                return False, "Railway strike — no movement", None
            # Auto-resolve from/to based on what the player clicked.
            if not from_city or not to_city:
                # Default: target is destination; pull workers from an adjacent city
                # that has our organizers.
                to_city = target_city
                from_city = None
                for nb in REGIONS.get(target_city, {}).get("neighbors", []):
                    if self.cities[nb].workers.get("organizer", 0) > 0:
                        from_city = nb
                        break
                # Fallback: no adjacent source has organizers. If the target city
                # has our organizers, push them outward to the first neighbor.
                if not from_city and city and city.workers.get("organizer", 0) > 0:
                    neighbors = REGIONS.get(target_city, {}).get("neighbors", [])
                    if neighbors:
                        from_city = target_city
                        to_city = neighbors[0]
                if not from_city or not to_city:
                    return False, "No organizer workers in or adjacent to this city", None
            if self.curfews.get(from_city) or self.curfews.get(to_city):
                return False, "Curfew blocks movement", None
            if to_city not in REGIONS.get(from_city, {}).get("neighbors", []):
                return False, "Cities must be adjacent", None
            fc = self.cities[from_city]
            tc = self.cities[to_city]
            move_role = extra.get("move_role", role)
            if move_role not in ANARCHIST_ROLES:
                move_role = role
            moved = min(4, fc.workers.get(move_role, 0))
            if moved == 0:
                return False, f"No {FACTION_NAMES.get(move_role, move_role)} workers to move", None
            fc.workers[move_role] -= moved
            tc.workers[move_role] += moved
            # Safe house arrival bonus: +1 fresh organizer from reserve if destination has safe house
            bonus = 0
            if tc.get_buildings_of_type("organizer", "safe_house") and self.reserves.get("organizer", 0) > 0:
                bonus = 1
                self.reserves["organizer"] -= 1
                tc.workers["organizer"] += 1
            fc.update_flag()
            tc.update_flag()
            bonus_msg = " (+1 safe house bonus)" if bonus else ""
            self.add_feed(role, f"Safe Passage: {moved} moved {from_city}→{to_city or target_city}{bonus_msg}")
            combo_request = {"combo_with": "propagandist"}
            return True, "ok", combo_request

        elif card_name == "Underground Railroad":
            if not target_city:
                return False, "Choose destination", None
            from_city = extra.get("from_city")
            if not from_city:
                return False, "Choose origin city", None
            if self.no_movement_this_round:
                return False, "Railway strike", None
            if not self._has_safe_house_chain(from_city, target_city):
                return False, "No safe house chain between cities", None
            fc = self.cities[from_city]
            move_role = extra.get("move_role", "organizer")
            moved = min(2, fc.workers.get(move_role, 0))
            fc.workers[move_role] -= moved
            self.cities[target_city].workers[move_role] += moved
            fc.update_flag()
            self.cities[target_city].update_flag()
            self.add_feed(role, f"Underground Railroad: {moved} moved {from_city}→{target_city}")
            combo_request = {"combo_with": "militant"}
            return True, "ok", combo_request

        elif card_name == "Build Safe House":
            if not city:
                return False, "Choose a city", None
            if city.workers["organizer"] <= 0 and not city.buildings["organizer"]:
                return False, "Need organizer presence", None
            ok, msg = self.place_building("organizer", target_city, "safe_house")
            if ok:
                # Auto-staff from city workers present (not reserves).
                b = city.buildings["organizer"][-1]
                b["staffed"] = min(STAFF_REQUIRED["safe_house"], city.workers["organizer"])
            return ok, msg, None

        elif card_name == "Smuggle":
            from_city = extra.get("from_city")
            if not from_city or not target_city:
                return False, "Choose origin and destination", None
            fc = self.cities.get(from_city)
            tc = self.cities.get(target_city)
            if not fc or not tc:
                return False, "Invalid cities", None
            if from_city == target_city:
                return False, "Origin and destination must differ", None
            if not self._has_safe_house_chain(from_city, target_city):
                return False, "Cities must be connected via your safe house chain or rails", None
            move_role = extra.get("move_role", "organizer")
            if not fc.buildings.get(move_role):
                return False, f"No building to move in {from_city}", None
            bldg = fc.buildings[move_role][0]
            fc.buildings[move_role].remove(bldg)
            fc.workers[move_role] = max(0, fc.workers[move_role] - bldg["staffed"])
            tc.buildings[move_role].append(bldg)
            tc.workers[move_role] += bldg["staffed"]
            fc.update_flag()
            tc.update_flag()
            self.add_feed(role, f"Smuggled {bldg['type']} from {from_city} to {target_city}")
            combo_request = {"combo_with": "militant"}
            return True, "ok", combo_request

        elif card_name == "Forge Papers":
            if not city:
                return False, "Choose a city", None
            if not city.jail:
                return False, "No prisoners here", None
            freed = min(2, len(city.jail))
            for _ in range(freed):
                if city.jail:
                    city.jail.pop(0)
                    city.street += 1
            self.add_feed(role, f"Forge Papers: freed {freed} prisoners in {target_city}")
            return True, "ok", None

        elif card_name == "Recruit Network":
            if not city:
                return False, "Choose a city", None
            # Place 3 in target city; +1 per safe house you own (max 6 total)
            safe_house_count = sum(
                1 for c in self.cities.values()
                if c.count_role_building_type("organizer", "safe_house") > 0
            )
            target_amt = min(6, 3 + safe_house_count)
            placed = min(target_amt, self.reserves.get("organizer", 0))
            if placed <= 0:
                return False, "No reserve workers", None
            self.reserves["organizer"] -= placed
            city.workers["organizer"] += placed
            city.update_flag()
            bonus_msg = f" (+{safe_house_count} safe house bonus)" if safe_house_count > 0 else ""
            self.add_feed(role, f"Recruit Network in {target_city}: +{placed} organizers{bonus_msg}")
            return True, "ok", None

        elif card_name == "Mutual Aid":
            if not city:
                return False, "Choose a city", None
            if city.workers.get("organizer", 0) <= 0:
                return False, "Need organizer workers here", None
            target_role = extra.get("target_role")
            if target_role not in ANARCHIST_ROLES or target_role == "organizer":
                # Auto-pick: give to whichever anarchist faction is present
                target_role = None
                for ar in ANARCHIST_ROLES:
                    if ar != "organizer" and city.workers.get(ar, 0) > 0:
                        target_role = ar
                        break
                if not target_role:
                    return False, "No allied faction present in city", None
            city.workers["organizer"] -= 1
            city.workers[target_role] += 1
            # Target faction draws 1 card
            self._draw(target_role, 1)
            city.update_flag()
            self.add_feed(role, f"Mutual Aid in {target_city}: gave worker to {FACTION_NAMES[target_role]}")
            return True, "ok", None

        elif card_name == "Safehouse Upgrade":
            if not city:
                return False, "Choose a city", None
            safe_houses = city.get_buildings_of_type("organizer", "safe_house")
            if not safe_houses:
                return False, "No safe house here", None
            target_sh = next((b for b in safe_houses if not b.get("fortified")), None)
            if not target_sh:
                return False, "All safe houses here are already fortified", None
            target_sh["fortified"] = True
            self.add_feed(role, f"Safe house fortified in {target_city}")
            return True, "ok", None

        elif card_name == "General Strike":
            affected = 0
            for name, c in self.cities.items():
                if REGIONS[name].get("city_type") == "industrial" and c.count_role_building_type("organizer", "safe_house") > 0:
                    affected += 1
            if affected == 0:
                return False, "No industrial cities with safe houses", None
            self.general_strike_penalty = affected  # Govt loses this many draws next round
            self.add_feed(role, f"GENERAL STRIKE! Govt loses {affected} card draws next round!")
            return True, "ok", None

        elif card_name == "Revolution":
            # Network-Revolution: every city in the largest network component with
            # 1+ organizer worker simultaneously rises.
            #
            # Graduated effects — partial uprisings still MATTER narratively:
            #   2 cities   → unrest: convert 1 loyal→street in each rose city
            #   3-5 cities → partial revolution: stronger conversion, scares garrisons
            #   6+ cities  → full revolution (win condition)
            network = self._get_network_cities()
            if not network:
                return False, "No network exists — need safe houses or rails", None
            ready = [n for n in network if self.cities[n].workers["organizer"] >= 1]
            if len(ready) < 2:
                return False, f"Need 2+ connected cities with 1+ organizer (have {len(ready)})", None
            self.revolution_cities = len(ready)
            # Conversion scales with the size of the uprising
            if len(ready) >= 6:
                flee = 3  # full revolution — loyalists rout
            elif len(ready) >= 3:
                flee = 2  # partial revolution
            else:
                flee = 1  # unrest / symbolic rising
            freed_total = 0
            for cname in ready:
                c = self.cities[cname]
                c.seized_by = "organizer"
                c.flag = "organizer"
                c.flag_owner = "organizer"
                fled = min(flee, c.loyal)
                c.loyal -= fled
                c.street += fled
                # Partial+ revolutions also shake the garrison: troops desert / redeploy
                if len(ready) >= 3 and c.garrison > 0:
                    c.garrison = max(0, c.garrison - 1)
                # Jailbreak: every organizer in this rose city's jail goes free (street).
                # Non-organizer prisoners also get out on 3+ uprisings (solidarity).
                remaining_jail = []
                for prisoner in c.jail:
                    if prisoner["role"] == "organizer" or len(ready) >= 3:
                        c.street += 1
                        freed_total += 1
                    else:
                        remaining_jail.append(prisoner)
                c.jail = remaining_jail
                c.update_flag()
            if len(ready) >= 6:
                tag = "REVOLUTION"
            elif len(ready) >= 3:
                tag = "PARTIAL REVOLUTION"
            else:
                tag = "UNREST"
            jail_msg = f" — {freed_total} freed from jail" if freed_total else ""
            self.add_feed(role, f"{tag}! {len(ready)} cities rise simultaneously!{jail_msg}")
            combo_request = {"combo_with": "militant"}
            return True, "ok", combo_request

        elif card_name == "Dispatch Organizers":
            if not city:
                return False, "Choose a city without your safe house", None
            if city.count_role_building_type("organizer", "safe_house") > 0:
                return False, "Must target a city without your safe house", None
            placed = min(2, self.reserves.get("organizer", 0))
            if placed <= 0:
                return False, "No reserve workers", None
            self.reserves["organizer"] -= placed
            city.workers["organizer"] += placed
            city.update_flag()
            self.add_feed(role, f"Dispatch Organizers → {target_city}: +{placed}")
            return True, "ok", None

        elif card_name == "Lay Underground Rail":
            a = extra.get("from_city") or target_city
            b = extra.get("to_city")
            if not a or not b:
                # Auto-pick: if target_city has organizer workers, find an adjacent
                # city with organizer workers to link it to.
                a = target_city
                ca = self.cities.get(a) if a else None
                if not ca or ca.workers.get("organizer", 0) < RAIL_COST_WORKERS:
                    return False, "Choose target city with your organizer presence", None
                for nb in REGIONS.get(a, {}).get("neighbors", []):
                    if self.cities[nb].workers.get("organizer", 0) >= RAIL_COST_WORKERS:
                        pair = frozenset({a, nb})
                        if pair not in self.rails:
                            b = nb
                            break
                if not b:
                    return False, "No adjacent city with your organizer presence", None
            ok, msg = self.place_rail(a, b)
            if ok:
                self.add_feed(role, f"Underground Rail laid: {a} ↔ {b}")
                return True, "ok", None
            return False, msg, None

        elif card_name == "Trade Union":
            if not city:
                return False, "Choose an industrial city", None
            if REGIONS.get(target_city, {}).get("city_type") != "industrial":
                return False, "Trade Union only works in industrial cities", None
            # Place 4 in target city, +1 in each adjacent safe-house city
            placed_main = min(4, self.reserves.get("organizer", 0))
            if placed_main <= 0:
                return False, "No reserve workers", None
            self.reserves["organizer"] -= placed_main
            city.workers["organizer"] += placed_main
            city.update_flag()
            adj_bonus = 0
            for nb_name in REGIONS.get(target_city, {}).get("neighbors", []):
                nb = self.cities[nb_name]
                if nb.count_role_building_type("organizer", "safe_house") > 0:
                    if self.reserves.get("organizer", 0) > 0:
                        self.reserves["organizer"] -= 1
                        nb.workers["organizer"] += 1
                        nb.update_flag()
                        adj_bonus += 1
            bonus_msg = f" (+{adj_bonus} in adjacent safe-house cities)" if adj_bonus else ""
            self.add_feed(role, f"Trade Union in {target_city}: +{placed_main} organizers{bonus_msg}")
            return True, "ok", None

        elif card_name == "Community Hall":
            sh_cities = [n for n, c in self.cities.items()
                         if c.count_role_building_type("organizer", "safe_house") > 0]
            if not sh_cities:
                return False, "Need at least 1 safe house", None
            # Place 2 organizers in every SH city (cap 10) + free 1 prisoner per SH city
            placed = 0
            freed = 0
            for cname in sh_cities:
                if placed >= 10:
                    break
                c = self.cities[cname]
                give = min(2, self.reserves.get("organizer", 0), 10 - placed)
                if give > 0:
                    self.reserves["organizer"] -= give
                    c.workers["organizer"] += give
                    placed += give
                # Free 1 organizer prisoner from this city's jail
                for i, prisoner in enumerate(c.jail):
                    if prisoner == "organizer":
                        c.jail.pop(i)
                        c.street += 1
                        freed += 1
                        break
                c.update_flag()
            if placed <= 0 and freed <= 0:
                return False, "No reserve workers and no prisoners to free", None
            msg = f"Community Hall: +{placed} organizers across {len(sh_cities)} safe houses"
            if freed > 0:
                msg += f", {freed} prisoner(s) freed"
            self.add_feed(role, msg)
            return True, "ok", None

        elif card_name == "General Meeting":
            if not city:
                return False, "Choose a city", None
            # Place 3 + 1 per 2 safe houses; draw 1 card
            safe_house_count = sum(
                1 for c in self.cities.values()
                if c.count_role_building_type("organizer", "safe_house") > 0
            )
            sh_bonus = safe_house_count // 2
            want = 3 + sh_bonus
            placed = min(want, self.reserves.get("organizer", 0))
            if placed <= 0:
                return False, "No reserve workers", None
            self.reserves["organizer"] -= placed
            city.workers["organizer"] += placed
            city.update_flag()
            self._draw(role, 1)
            bonus_msg = f" (+{sh_bonus} from {safe_house_count} safe houses)" if sh_bonus else ""
            self.add_feed(role, f"General Meeting in {target_city}: +{placed} organizers{bonus_msg}, +1 card")
            return True, "ok", None

        elif card_name == "Evacuation":
            return False, "Reaction cards are played automatically", None

        # ── MILITANT CARDS ──

        elif card_name == "Sabotage":
            if not city:
                return False, "Choose a city", None
            min_militants = 1 if self.destruction_points >= 6 else 2
            if city.workers["militant"] < min_militants:
                return False, f"Need {min_militants}+ militants", None
            susp_add = 2
            if city.get_buildings_of_type("militant", "arms_cache") and any(b.get("dynamite") for b in city.get_buildings_of_type("militant", "arms_cache")):
                susp_add = max(0, susp_add - 1)
            if city.garrison > 0:
                city.garrison -= 1
                city.suspicion = min(5, city.suspicion + susp_add)
                self.destruction_points += 2
                self.add_feed(role, f"Sabotage in {target_city}: garrison destroyed! +{susp_add} suspicion")
            else:
                killed = min(2, city.loyal)
                city.loyal -= killed
                city.dead += killed
                self.total_dead += killed
                city.suspicion = min(5, city.suspicion + susp_add)
                self.destruction_points += killed
                self.add_feed(role, f"Sabotage in {target_city}: {killed} loyal killed! +{susp_add} suspicion")
            # Radicalization from violence
            radicalized = min(2, city.street)
            city.street -= radicalized
            city.green += radicalized
            if radicalized:
                self.add_feed("system", f"Violence radicalizes {radicalized} in {target_city}")
            city.update_flag()
            combo_request = {"combo_with": "organizer"}
            return True, "ok", combo_request

        elif card_name == "Assassination":
            if not city:
                return False, "Choose a city", None
            min_militants = 1 if self.destruction_points >= 6 else 2
            if city.workers["militant"] < min_militants:
                return False, f"Need {min_militants}+ militants", None
            killed = min(3, city.loyal)
            city.loyal -= killed
            city.dead += killed
            self.total_dead += killed
            self.destruction_points += killed
            city.suspicion = min(5, city.suspicion + 2)
            # Radicalization: 2 street→green
            radicalized = min(2, city.street)
            city.street -= radicalized
            city.green += radicalized
            self.add_feed(role, f"Assassination in {target_city}: {killed} killed! {radicalized} radicalized, +2 suspicion")
            city.update_flag()
            combo_request = {"combo_with": "propagandist"}
            return True, "ok", combo_request

        elif card_name == "Bombing":
            if not city:
                return False, "Choose a city", None
            min_militants = 1 if self.destruction_points >= 6 else 2
            if city.workers["militant"] < min_militants:
                return False, f"Need {min_militants}+ militants", None
            target_role = extra.get("target_role")
            target_btype = extra.get("target_btype")
            if target_role and target_btype and city.buildings.get(target_role):
                ok, msg = self.destroy_building(target_city, target_role, target_btype)
                if ok:
                    self.destruction_points += 3
                    self.add_feed(role, f"BOMBING in {target_city}: {FACTION_NAMES.get(target_role, target_role)}'s {target_btype} destroyed!")
            else:
                killed = min(2, city.loyal + city.street)
                killed_loyal = min(killed, city.loyal)
                killed_street = killed - killed_loyal
                city.loyal -= killed_loyal
                city.street -= killed_street
                city.dead += killed
                self.total_dead += killed
                self.destruction_points += killed
                self.add_feed(role, f"BOMBING in {target_city}: {killed} killed!")
            city.bombed = True
            bomb_susp = 3
            if city.get_buildings_of_type("militant", "arms_cache") and any(b.get("dynamite") for b in city.get_buildings_of_type("militant", "arms_cache")):
                bomb_susp = max(0, bomb_susp - 1)
            city.suspicion = min(5, city.suspicion + bomb_susp)
            # Radicalization
            radicalized = min(1, city.street)
            city.street -= radicalized
            city.green += radicalized
            city.update_flag()
            return True, "ok", None

        elif card_name == "Insurrection":
            if not city:
                return False, "Choose a city", None
            if city.workers["militant"] < INSURRECTION_FIGHTERS:
                return False, f"Need {INSURRECTION_FIGHTERS}+ militants (have {city.workers['militant']})", None
            if city.garrison > 0:
                return False, "Cannot storm garrisoned city — sabotage garrison first", None
            militants = city.workers["militant"]
            defenders = city.loyal
            if militants > defenders:
                killed_loyal = city.loyal
                city.loyal = 0
                city.dead += killed_loyal
                self.total_dead += killed_loyal
                self.destruction_points += killed_loyal
                losses = max(1, defenders // 2)
                city.workers["militant"] -= min(losses, city.workers["militant"])
                city.seized_by = "militant"
                city.update_flag()
                self.add_feed(role, f"⚔️ INSURRECTION in {target_city}! City seized! {killed_loyal} loyalists killed, {losses} militants lost")
            else:
                losses = militants // 2
                city.workers["militant"] = max(0, city.workers["militant"] - losses)
                city.dead += losses
                self.total_dead += losses
                city.suspicion = 5
                self.add_feed(role, f"Insurrection FAILED in {target_city}! {losses} militants killed")
            combo_request = {"combo_with": "organizer"}
            return True, "ok", combo_request

        elif card_name == "Propaganda of the Deed":
            if not city:
                return False, "Choose a city", None
            min_militants = 1 if self.destruction_points >= 6 else 2
            if city.workers["militant"] < min_militants:
                return False, f"Need {min_militants}+ militants", None
            killed = min(4, city.loyal + city.street)
            killed_loyal = min(killed, city.loyal)
            killed_street = killed - killed_loyal
            city.loyal -= killed_loyal
            city.street -= killed_street
            city.dead += killed
            self.total_dead += killed
            self.destruction_points += killed
            # Every kill radicalizes
            radicalized = min(killed, city.street)
            city.street -= radicalized
            city.green += radicalized
            city.suspicion = 5
            self.add_feed(role, f"PROPAGANDA OF THE DEED in {target_city}: {killed} killed, {radicalized} radicalized! Max suspicion!")
            city.update_flag()
            combo_request = {"combo_with": "propagandist"}
            return True, "ok", combo_request

        elif card_name == "Arms Buildup":
            if not city:
                return False, "Choose a city", None
            if not city.get_buildings_of_type("militant", "arms_cache"):
                return False, "Need arms cache here", None
            base = 4
            # Dynamite cache bonus
            has_dynamite = any(b.get("dynamite") for b in city.get_buildings_of_type("militant", "arms_cache"))
            target_amt = base + (1 if has_dynamite else 0)
            placed = min(target_amt, self.reserves.get("militant", 0))
            self.reserves["militant"] -= placed
            city.workers["militant"] += placed
            city.update_flag()
            bonus_msg = " (+dynamite)" if has_dynamite and placed > base else ""
            self.add_feed(role, f"Arms Buildup in {target_city}: +{placed} fighters{bonus_msg}")
            return placed > 0, "ok" if placed > 0 else "No reserve workers", None

        elif card_name == "Recruit Fighters":
            if not city:
                return False, "Choose a city", None
            # No arms cache required — recruit anywhere
            base = 3
            has_cache = bool(city.get_buildings_of_type("militant", "arms_cache"))
            target_amt = base + (1 if has_cache else 0)
            placed = min(target_amt, self.reserves.get("militant", 0))
            self.reserves["militant"] -= placed
            city.workers["militant"] += placed
            city.update_flag()
            bonus_msg = " (+arms cache)" if has_cache and placed > base else ""
            self.add_feed(role, f"Recruited {placed} fighters in {target_city}{bonus_msg}")
            return placed > 0, "ok" if placed > 0 else "No reserve workers", None

        elif card_name == "Dispatch Fighters":
            if not city:
                return False, "Choose a city without your arms cache", None
            if city.count_role_building_type("militant", "arms_cache") > 0:
                return False, "Must target a city without your arms cache", None
            placed = min(2, self.reserves.get("militant", 0))
            if placed <= 0:
                return False, "No reserve workers", None
            self.reserves["militant"] -= placed
            city.workers["militant"] += placed
            city.update_flag()
            self.add_feed(role, f"Dispatch Fighters → {target_city}: +{placed}")
            return True, "ok", None

        elif card_name == "Move Fighters":
            if not city:
                return False, "Choose destination city", None
            from_city = extra.get("from_city")
            if not from_city:
                for nb in REGIONS.get(target_city, {}).get("neighbors", []):
                    if self.cities[nb].workers.get("militant", 0) > 0:
                        from_city = nb
                        break
            if not from_city:
                return False, "No militants in adjacent city", None
            if target_city not in REGIONS.get(from_city, {}).get("neighbors", []):
                return False, "Cities must be adjacent", None
            fc = self.cities[from_city]
            moved = min(2, fc.workers.get("militant", 0))
            if moved == 0:
                return False, "No militants to move", None
            fc.workers["militant"] -= moved
            city.workers["militant"] += moved
            fc.update_flag()
            city.update_flag()
            self.add_feed(role, f"Moved {moved} fighters {from_city}→{target_city}")
            return True, "ok", None

        elif card_name == "Scatter":
            if not city:
                return False, "Choose a city", None
            militants = city.workers.get("militant", 0)
            if militants == 0:
                return False, "No militants here", None
            neighbors = REGIONS.get(target_city, {}).get("neighbors", [])
            if not neighbors:
                return False, "No adjacent cities", None
            city.workers["militant"] = 0
            per_city = max(1, militants // len(neighbors))
            remaining = militants
            for nb_name in neighbors:
                give = min(per_city, remaining)
                self.cities[nb_name].workers["militant"] += give
                self.cities[nb_name].update_flag()
                remaining -= give
            # Any leftover to first neighbor
            if remaining > 0:
                self.cities[neighbors[0]].workers["militant"] += remaining
                self.cities[neighbors[0]].update_flag()
            city.update_flag()
            self.add_feed(role, f"Scatter! {militants} militants flee {target_city}")
            return True, "ok", None

        elif card_name == "Dynamite Cache":
            if not city:
                return False, "Choose a city", None
            caches = city.get_buildings_of_type("militant", "arms_cache")
            if not caches:
                return False, "No arms cache here", None
            caches[0]["dynamite"] = True
            self.add_feed(role, f"Dynamite Cache installed in {target_city}")
            return True, "ok", None

        elif card_name == "False Flag":
            if not city:
                return False, "Choose a city", None
            min_militants = 1 if self.destruction_points >= 6 else 2
            if city.workers["militant"] < min_militants:
                return False, f"Need {min_militants}+ militants", None
            # Violent action pinned on govt — no kills, no suspicion, just radicalization
            converted = min(2, city.loyal)
            city.loyal -= converted
            city.green += converted
            city.update_flag()
            self.add_feed(role, f"FALSE FLAG in {target_city}: blamed on govt — {converted} loyal→green, no suspicion")
            return True, "ok", None

        elif card_name == "Martyr's Bomb":
            return False, "Reaction cards are played automatically", None

        elif card_name == "Build Arms Cache":
            if not city:
                return False, "Choose a city", None
            if city.workers.get("militant", 0) < 2:
                return False, "Need 2+ militant workers here", None
            ok, msg = self.place_building("militant", target_city, "arms_cache")
            if ok:
                # Auto-staff from city workers (the 2 required to build it).
                b = city.buildings["militant"][-1]
                b["staffed"] = STAFF_REQUIRED["arms_cache"]
            return ok, msg, None

        elif card_name == "Reprisal":
            return False, "Reaction cards are played automatically", None

        # ── GOVERNMENT CARDS ──

        elif card_name == "Patrol":
            if not city:
                return False, "Choose a city", None
            city.patrolled = True
            self.patrolled_cities.add(target_city)
            has_presence = city.total_anarchist_workers > 0 or city.total_buildings > 0
            if has_presence:
                self.add_feed(role, f"Patrol {target_city}: ⚠️ Anarchist activity detected!")
            else:
                self.add_feed(role, f"Patrol {target_city}: all clear")
            return True, "ok", None

        elif card_name == "Propaganda Poster":
            if not city:
                return False, "Choose a city", None
            base = 3
            has_garrison = city.garrison > 0
            amt = base + (1 if has_garrison else 0)
            converted = min(amt, city.street)
            city.street -= converted
            city.loyal += converted
            city.update_flag()
            bonus_msg = " (+garrison)" if has_garrison and converted > base else ""
            self.add_feed(role, f"Propaganda Poster in {target_city}: {converted} rally to the flag{bonus_msg}")
            return True, "ok", None

        elif card_name == "Infiltrate":
            if not city:
                return False, "Choose a city", None
            if not city.patrolled:
                return False, "Must patrol first", None
            city.infiltrated = True
            self.infiltrated_cities.add(target_city)
            self.add_feed(role, f"Infiltration in {target_city}: full intelligence gathered")
            return True, "ok", None

        elif card_name == "Raid":
            if not city:
                return False, "Choose a city", None
            if self.no_raids_this_round:
                return False, "Military mutiny — no raids this round", None
            if not city.infiltrated and not city.patrolled:
                return False, "Need intel first (Patrol or Infiltrate)", None
            target_role = extra.get("target_role")
            if target_role and target_role in ANARCHIST_ROLES and city.buildings[target_role]:
                bldg = city.buildings[target_role][0]
                if bldg.get("fortified"):
                    bldg["fortified"] = False
                    self.add_feed(role, f"Raid blocked! Fortified safe house in {target_city} absorbs the hit")
                    return True, "ok", None
                ok, msg = self.destroy_building(target_city, target_role, bldg["type"])
                if ok:
                    self.add_feed(role, f"RAID in {target_city}: {FACTION_NAMES[target_role]}'s {bldg['type']} destroyed!")
                return True, "ok", None
            # Default: arrest workers
            arrested = 0
            for ar in ANARCHIST_ROLES:
                take = min(3, city.workers[ar])
                city.workers[ar] -= take
                for _ in range(take):
                    city.jail.append({"role": ar, "turn": self.round_num})
                arrested += take
            city.update_flag()
            self.add_feed(role, f"RAID in {target_city}: {arrested} arrested!")
            return True, "ok", None

        elif card_name == "Mass Arrest":
            if not city:
                return False, "Choose a city", None
            if city.suspicion < 3:
                return False, f"Need 3+ suspicion (have {city.suspicion})", None
            arrested = 0
            for ar in ANARCHIST_ROLES:
                take = city.workers[ar]
                city.workers[ar] = 0
                for _ in range(take):
                    city.jail.append({"role": ar, "turn": self.round_num})
                arrested += take
            city.suspicion = 0
            city.update_flag()
            self.add_feed(role, f"MASS ARREST in {target_city}: {arrested} swept up!")
            return True, "ok", None

        elif card_name == "Garrison":
            if not city:
                return False, "Choose a city", None
            city.garrison += 1
            # Bonus: convert 1 street→loyal when reinforcing
            converted = min(1, city.street)
            city.street -= converted
            city.loyal += converted
            city.update_flag()
            bonus_msg = f", +{converted} loyal" if converted else ""
            self.add_feed(role, f"Garrison reinforced in {target_city} (now {city.garrison}){bonus_msg}")
            return True, "ok", None

        elif card_name == "Crackdown":
            if not city:
                return False, "Choose a city", None
            arrested = 0
            for ar in ANARCHIST_ROLES:
                take = city.workers[ar]
                city.workers[ar] = 0
                for _ in range(take):
                    city.jail.append({"role": ar, "turn": self.round_num})
                arrested += take
                city.buildings[ar] = []
            defect = min(3, city.loyal)
            city.loyal -= defect
            city.street += defect
            city.update_flag()
            self.add_feed(role, f"CRACKDOWN in {target_city}: {arrested} arrested, all buildings razed, {defect} loyalists defect!")
            return True, "ok", None

        elif card_name == "Patriotic Rally":
            if not city:
                return False, "Choose a city", None
            converted = min(3, city.street)
            city.street -= converted
            city.loyal += converted
            # Garrison bonus: rally reinforces garrison
            bonus_msg = ""
            if city.garrison > 0:
                city.garrison += 1
                bonus_msg = f", garrison +1 (now {city.garrison})"
            city.update_flag()
            self.add_feed(role, f"Patriotic Rally in {target_city}: {converted} rally to the flag{bonus_msg}!")
            return True, "ok", None

        elif card_name == "Curfew":
            if not city:
                return False, "Choose a city", None
            city.curfew_rounds = 2
            self.curfews[target_city] = 2
            self.add_feed(role, f"CURFEW in {target_city}: movement blocked for 2 rounds")
            return True, "ok", None

        elif card_name == "Bread Subsidies":
            if not city:
                return False, "Choose a city", None
            converted = min(2, city.green)
            city.green -= converted
            city.street += converted
            city.update_flag()
            self.add_feed(role, f"Bread Subsidies in {target_city}: {converted} sympathizers bought back")
            return True, "ok", None

        elif card_name == "Show Trial":
            if not city:
                return False, "Choose a city", None
            if not city.jail:
                return False, "No prisoners", None
            city.jail.pop(0)
            city.dead += 1
            self.total_dead += 1
            scared = min(2, city.green)
            city.green -= scared
            city.street += scared
            self.add_feed(role, f"SHOW TRIAL in {target_city}: prisoner executed, {scared} intimidated")
            if city.green >= 4:
                angry = min(2, city.street)
                city.street -= angry
                city.green += angry
                self.add_feed("system", f"Show Trial backfires! {angry} more radicalized!")
            return True, "ok", None

        elif card_name == "Informant":
            if not city:
                return False, "Choose a city", None
            if not city.jail:
                return False, "No prisoners to turn", None
            prisoner = city.jail.pop(0)
            city.informant = prisoner["role"]
            city.street += 1
            self.add_feed(role, f"Turned informant in {target_city}")
            return True, "ok", None

        elif card_name == "Snitch":
            # Anarchist rat card: reveal another anarchist's building, snitch gets
            # 2 reserve workers and the target loses 1 to jail. Fuels govt intel.
            if role not in ANARCHIST_ROLES:
                return False, "Anarchists only", None
            if not city:
                return False, "Choose a city", None
            target_role = extra.get("target_role")
            if not target_role or target_role == role or target_role not in ANARCHIST_ROLES:
                # Auto-pick: any other anarchist with a building in this city
                target_role = None
                for r in ANARCHIST_ROLES:
                    if r != role and city.buildings.get(r):
                        target_role = r
                        break
            if not target_role or not city.buildings.get(target_role):
                return False, "No other anarchist building here to snitch on", None
            # Reveal the city
            city.patrolled = True
            city.infiltrated = True
            self.patrolled_cities.add(target_city)
            self.infiltrated_cities.add(target_city)
            # Snitch reward: 2 reserve workers
            self.reserves[role] = min(WORKER_RESERVE, self.reserves[role] + 2)
            # Target loses 1 worker → jail
            arrested = 0
            if city.workers.get(target_role, 0) > 0:
                city.workers[target_role] -= 1
                city.jail.append({"role": target_role, "turn": self.round_num})
                arrested = 1
            # Govt gains suspicion on this city
            city.suspicion = min(5, city.suspicion + 2)
            # Log the rat
            self.snitch_log.append({
                "from": target_role, "about": role,
                "card": "Snitch", "city": target_city, "round": self.round_num,
            })
            city.update_flag()
            self.add_feed(role, f"[SECRET] Snitched on {FACTION_NAMES[target_role]} in {target_city}")
            self.add_feed("govt", f"Intelligence received: {FACTION_NAMES[target_role]} building in {target_city} — {arrested} arrested")
            return True, "ok", None

        elif card_name == "Bounty":
            if not target_city:
                return False, "Choose a city", None
            self.active_bounty = {"city": target_city, "reward": 2, "round": self.round_num}
            self.add_feed(role, f"BOUNTY posted in {target_city}: information wanted!")
            return True, "ok", None

        elif card_name == "Telegraph":
            if not city:
                return False, "Choose a city", None
            city.patrolled = True
            self.patrolled_cities.add(target_city)
            patrolled_count = 1
            for nb_name in REGIONS.get(target_city, {}).get("neighbors", []):
                nb = self.cities[nb_name]
                nb.patrolled = True
                self.patrolled_cities.add(nb_name)
                patrolled_count += 1
                if patrolled_count >= 3:
                    break
            self.add_feed(role, f"Telegraph sweep: {patrolled_count} cities patrolled!")
            return True, "ok", None

        elif card_name == "Agent Provocateur":
            if not city:
                return False, "Choose a city", None
            city.agent_provocateur = True
            self.add_feed(role, f"Agent planted in {target_city}")
            return True, "ok", None

        elif card_name == "Censorship":
            if not city:
                return False, "Choose a city", None
            if not city.get_buildings_of_type("propagandist", "press"):
                return False, "No press to censor", None
            city.censored_rounds = 2
            self.add_feed(role, f"CENSORSHIP in {target_city}: press shut down 2 rounds")
            return True, "ok", None

        elif card_name == "Deploy Agents":
            if not city:
                return False, "Choose a city", None
            city.patrolled = True
            self.patrolled_cities.add(target_city)
            has_presence = city.total_anarchist_workers > 0 or city.total_buildings > 0
            if has_presence:
                self.add_feed(role, f"Deploy Agents in {target_city}: ⚠️ Anarchist activity detected!")
            else:
                self.add_feed(role, f"Deploy Agents in {target_city}: clear")
            return True, "ok", None

        elif card_name == "Martial Law":
            if not city:
                return False, "Choose a city", None
            targets = [target_city] + REGIONS.get(target_city, {}).get("neighbors", [])
            for cn in targets:
                c = self.cities[cn]
                self.curfews[cn] = 1
                c.curfew_rounds = 1
                defect = min(2, c.loyal)
                c.loyal -= defect
                c.green += defect
                c.update_flag()
            self.add_feed(role, f"MARTIAL LAW! {len(targets)} cities locked down!")
            return True, "ok", None

        return False, f"Unknown card: {card_name}", None

    # ── COOPERATION SYSTEM ──

    def request_combo(self, from_role, to_role, card_name, city_name):
        self.combo_counter += 1
        self.pending_combo = {
            "id": self.combo_counter,
            "from": from_role,
            "to": to_role,
            "card": card_name,
            "city": city_name,
        }
        return self.combo_counter

    def resolve_combo(self, combo_id, response):
        if not self.pending_combo or self.pending_combo["id"] != combo_id:
            return False, "No pending combo"
        combo = self.pending_combo
        self.pending_combo = None
        from_role = combo["from"]
        to_role = combo["to"]
        card_name = combo["card"]
        city_name = combo["city"]

        if response == "agree":
            return self._apply_combo(from_role, to_role, card_name, city_name)
        elif response == "snitch":
            return self._apply_snitch(from_role, to_role, card_name, city_name)
        else:
            self.add_feed(to_role, f"Denied cooperation with {FACTION_NAMES[from_role]}")
            return True, "denied"

    def _apply_combo(self, from_role, to_role, card_name, city_name):
        city = self.cities.get(city_name) if city_name else None

        if card_name == "Print Run" and to_role == "organizer":
            total = 0
            for c in self.cities.values():
                if c.count_role_building_type("organizer", "safe_house") > 0 and c.loyal > 0:
                    c.loyal -= 1
                    c.street += 1
                    total += 1
            self.add_feed("system", f"COMBO: Print Run through network! {total} loyalists shaken!")

        elif card_name == "Inflammatory Article" and to_role == "militant":
            if city:
                extra = min(2, city.street)
                city.street -= extra
                city.green += extra
                city.suspicion = min(5, city.suspicion + 2)
                self.add_feed("system", f"COMBO: Article + Militant backing! +{extra} extra green, +2 heat")

        elif card_name == "Sabotage" and to_role == "organizer":
            if city:
                city.suspicion = max(0, city.suspicion - 2)
                self.add_feed("system", f"COMBO: Saboteurs escape through network! Suspicion reduced")

        elif card_name == "Assassination" and to_role == "propagandist":
            if city:
                converted = min(4, city.street)
                city.street -= converted
                city.green += converted
                self.add_feed("system", f"COMBO: Assassination spun as heroism! {converted} radicalized!")

        elif card_name == "Insurrection" and to_role == "organizer":
            if city:
                reinforcements = 0
                for nb_name in REGIONS[city_name]["neighbors"]:
                    nb = self.cities[nb_name]
                    if nb.count_role_building_type("organizer", "safe_house") > 0:
                        move = min(2, nb.workers["militant"])
                        nb.workers["militant"] -= move
                        city.workers["militant"] += move
                        reinforcements += move
                self.add_feed("system", f"COMBO: {reinforcements} militant reinforcements arrive!")

        elif card_name == "Propaganda of the Deed" and to_role == "propagandist":
            if city:
                converted = min(4, city.street)
                city.street -= converted
                city.green += converted
                self.add_feed("system", f"COMBO: Terror spun as revolution! {converted} more radicalized!")

        elif card_name == "Safe Passage" and to_role == "propagandist":
            if city:
                converted = min(2, city.street)
                city.street -= converted
                city.green += converted
                self.add_feed("system", f"COMBO: Transported workers arrive radicalized! +{converted} green")

        elif card_name == "Underground Railroad" and to_role == "militant":
            self.add_feed("system", f"COMBO: Militant battalion moved through underground railroad!")

        elif card_name == "Smuggle" and to_role == "militant":
            self.add_feed("system", f"COMBO: Building smuggled with full crew — no suspicion!")

        elif card_name == "Underground Press" and to_role == "propagandist":
            # Press amplifies the Organizer's network propaganda
            total = 0
            for cn, c in self.cities.items():
                if c.count_role_building_type("organizer", "safe_house") > 0 and c.street > 0:
                    c.street -= 1
                    c.green += 1
                    total += 1
            self.add_feed("system", f"COMBO: Press amplifies the underground! +{total} green in safe-house cities")

        elif card_name == "Call Election" and to_role == "organizer":
            if city_name:
                # Convert 2 street->green in adjacent cities
                total = 0
                for nb in REGIONS.get(city_name, {}).get("neighbors", []):
                    nb_city = self.cities[nb]
                    conv = min(2, nb_city.street)
                    nb_city.street -= conv
                    nb_city.green += conv
                    total += conv
                self.add_feed("system", f"COMBO: Election momentum! {total} radicalized in adjacent cities!")

        elif card_name == "Revolution" and to_role == "militant":
            # Only need 1 organizer worker per city (already resolved, but we can seize more)
            safe_cities = [n for n, c in self.cities.items()
                           if c.count_role_building_type("organizer", "safe_house") > 0
                           and c.workers["organizer"] >= 1 and c.seized_by != "organizer"]
            extra_seized = 0
            for cname in safe_cities:
                c = self.cities[cname]
                c.seized_by = "organizer"
                c.flag = "organizer"
                c.flag_owner = "organizer"
                extra_seized += 1
            if extra_seized:
                self.revolution_cities += extra_seized
                self.add_feed("system", f"COMBO: Militant backing! {extra_seized} more cities join the revolution!")

        elif card_name == "Exposé" and to_role == "militant":
            if city and city.garrison > 0:
                city.garrison -= 1
                self.add_feed("system", f"COMBO: Militants strike exposed garrison!")

        elif card_name == "National Broadsheet":
            total = 0
            for c in self.cities.values():
                conv = min(2, c.loyal)
                c.loyal -= conv
                c.street += conv
                total += conv
            self.add_feed("system", f"COMBO: Full support broadsheet! {total} loyalists shaken everywhere!")

        return True, "combo applied"

    def _apply_snitch(self, from_role, to_role, card_name, city_name):
        self.snitch_log.append({
            "from": to_role, "about": from_role,
            "card": card_name, "city": city_name, "round": self.round_num,
        })
        if city_name:
            city = self.cities[city_name]
            city.patrolled = True
            city.infiltrated = True
            self.patrolled_cities.add(city_name)
            self.infiltrated_cities.add(city_name)
        # Snitch gets 2 free reserve workers back
        if to_role in ANARCHIST_ROLES:
            self.reserves[to_role] = min(WORKER_RESERVE, self.reserves[to_role] + 2)
        self.add_feed(to_role, f"[SECRET] Snitched on {FACTION_NAMES[from_role]} to the government")
        self.add_feed("govt", f"Intelligence received about {FACTION_NAMES[from_role]} in {city_name}")
        return True, "snitched"

    def handle_bounty_response(self, from_role, info_city, info_role):
        if not self.active_bounty:
            return False, "No active bounty"
        city = self.cities.get(info_city)
        if not city:
            return False, "Invalid city"
        city.patrolled = True
        city.infiltrated = True
        self.patrolled_cities.add(info_city)
        self.infiltrated_cities.add(info_city)
        # Bounty reward: 2 free reserve workers
        if from_role in ANARCHIST_ROLES:
            self.reserves[from_role] = min(WORKER_RESERVE, self.reserves[from_role] + 2)
        self.add_feed(from_role, f"[SECRET] Claimed bounty on {FACTION_NAMES[info_role]} in {info_city}")
        self.active_bounty = None
        return True, "bounty claimed"

    # ── WIN PROGRESS ──

    def get_win_progress(self):
        """Return progress toward each faction's win condition."""
        elections = len(self.elections_won)
        destruction = self.destruction_points
        total_jailed = sum(len(c.jail) for c in self.cities.values())

        # Organizer progress: cities in the connected network with 1+ worker
        network = self._get_network_cities()
        ready_network = [n for n in network if self.cities[n].workers["organizer"] >= 1]
        ready_count = len(ready_network)
        network_size = len(network)

        return {
            "propagandist": {"current": elections, "target": PRESS_WIN_ELECTIONS,
                             "label": f"{elections}/{PRESS_WIN_ELECTIONS} elections"},
            "organizer": {"current": ready_count, "target": ORGANIZER_WIN_NETWORK,
                          "label": f"{ready_count}/{ORGANIZER_WIN_NETWORK} network cities (ready)",
                          "network_size": network_size,
                          "network_cities": network},
            "militant": {"current": destruction, "target": MILITANT_WIN_DESTRUCTION,
                         "label": f"{destruction}/{MILITANT_WIN_DESTRUCTION} destruction"},
            "govt": {"current": total_jailed, "target": GOVT_WIN_JAILED,
                     "label": f"{total_jailed}/{GOVT_WIN_JAILED} jailed"},
        }

    # ── SERIALIZATION ──

    def to_dict(self, viewer_role):
        cities = {n: c.to_dict(viewer_role) for n, c in self.cities.items()}
        hand = []
        if viewer_role in self.hands:
            for i, c in enumerate(self.hands[viewer_role]):
                hand.append({
                    "index": i, "name": c["name"], "type": c["type"],
                    "desc": c["desc"],
                    "combo_with": c.get("combo_with"),
                    "pool": c.get("pool"),
                    "rarity": c.get("rarity", "common"),
                })

        hand_sizes = {r: len(self.hands[r]) for r in ROLES}
        win_progress = self.get_win_progress()

        # Territory count per player
        territory = {r: sum(1 for c in self.cities.values() if c.flag == r) for r in ROLES}

        return {
            "round": self.round_num,
            "phase": self.phase,
            "current_role": self.current_role,
            "viewer_role": viewer_role,
            "is_your_turn": self.current_role == viewer_role,
            "ap_remaining": self.ap_remaining if self.current_role == viewer_role else 0,
            "hand": hand,
            "hand_sizes": hand_sizes,
            "cities": cities,
            "regions": {n: {"x": d["x"], "y": d["y"], "neighbors": d["neighbors"],
                            "city_type": d.get("city_type", "industrial"),
                            "coastal": d.get("coastal", False)}
                        for n, d in REGIONS.items()},
            "win_progress": win_progress,
            "territory": territory,
            "reserves": dict(self.reserves) if viewer_role in ANARCHIST_ROLES else None,
            "total_dead": self.total_dead,
            "feed": self.feed[-30:],
            "faction_names": FACTION_NAMES,
            "faction_colors": FACTION_COLORS,
            "turn_order": TURN_ORDER,
            "current_event": self.current_event,
            "last_played": self.last_played,
            "build_phase_done": dict(self.build_phase_done) if self.phase == "build" else {},
            "needs_hq": self.phase == "build" and viewer_role in ANARCHIST_ROLES and not self.build_phase_done.get(viewer_role, False),
            "pending_combo": self.pending_combo if self.pending_combo and self.pending_combo.get("to") == viewer_role else None,
            "active_bounty": self.active_bounty,
            "curfews": dict(self.curfews),
            "can_discard": (self.discards_this_turn.get(viewer_role, 0) < self.max_discards_per_turn) if self.current_role == viewer_role else False,
            "discards_remaining": max(0, self.max_discards_per_turn - self.discards_this_turn.get(viewer_role, 0)) if self.current_role == viewer_role else 0,
            "no_raids_this_round": self.no_raids_this_round,
            "bounty_active": self.active_bounty is not None,
            "bounty_city": self.active_bounty["city"] if self.active_bounty else None,
            "safe_house_chain": self._get_safe_house_chain_cities() if viewer_role == "organizer" else [],
            "network_cities": self._get_network_cities(),
            "rails": [list(pair) for pair in self.rails],
            "elections_won": list(self.elections_won),
        }


# ── BOT AI ──

def bot_decide(state, role):
    """Bot AI for filling empty slots."""
    if state.phase == "build":
        type_pref = {"propagandist": "cultural", "organizer": "port", "militant": "industrial"}
        preferred = [n for n, d in REGIONS.items() if d.get("city_type") == type_pref.get(role)]
        if not preferred:
            preferred = list(REGIONS.keys())
        random.shuffle(preferred)
        return "place_hq", {"city": preferred[0]}

    hand = state.hands[role]
    if not hand:
        return "pass", {}

    # Govt AI: patrol -> infiltrate -> raid cycle
    if role == "govt":
        return _govt_bot(state, hand)

    # Anarchist AI: prioritize by role
    return _anarchist_bot(state, role, hand)


def _govt_bot(state, hand):
    """Government bot: systematic patrol->infiltrate->raid."""
    cities = list(REGIONS.keys())
    random.shuffle(cities)

    for i, card in enumerate(hand):
        if card["type"] == "reaction":
            continue
        name = card["name"]

        # Patriotic Rally -- play anywhere with street people
        if name == "Patriotic Rally":
            for cn in cities:
                if state.cities[cn].street >= 2:
                    return "card", {"card_index": i, "target_city": cn}

        # Garrison -- play in cities without garrison
        if name == "Garrison":
            for cn in cities:
                if state.cities[cn].garrison == 0:
                    return "card", {"card_index": i, "target_city": cn}

        # Patrol -- target unpatrolled cities, prefer ones with high suspicion
        if name == "Patrol":
            targets = [(cn, state.cities[cn].suspicion) for cn in cities if not state.cities[cn].patrolled]
            targets.sort(key=lambda x: -x[1])
            if targets:
                return "card", {"card_index": i, "target_city": targets[0][0]}
            # Patrol any city
            return "card", {"card_index": i, "target_city": cities[0]}

        # Infiltrate -- target patrolled cities
        if name == "Infiltrate":
            for cn in cities:
                if state.cities[cn].patrolled and not state.cities[cn].infiltrated:
                    return "card", {"card_index": i, "target_city": cn}

        # Raid -- target cities with intel
        if name == "Raid" and not state.no_raids_this_round:
            for cn in cities:
                c = state.cities[cn]
                if c.infiltrated or c.patrolled:
                    # Target anarchist buildings if we can see them
                    for ar in ANARCHIST_ROLES:
                        if c.buildings.get(ar):
                            return "card", {"card_index": i, "target_city": cn, "extra": {"target_role": ar}}
                    return "card", {"card_index": i, "target_city": cn}

        # Mass Arrest -- target high suspicion
        if name == "Mass Arrest":
            for cn in cities:
                if state.cities[cn].suspicion >= 3:
                    return "card", {"card_index": i, "target_city": cn}

        # Bread Subsidies -- target cities with green
        if name == "Bread Subsidies":
            for cn in cities:
                if state.cities[cn].green >= 2:
                    return "card", {"card_index": i, "target_city": cn}

        # Curfew -- target cities with lots of anarchist activity
        if name == "Curfew":
            for cn in cities:
                c = state.cities[cn]
                if c.suspicion >= 3:
                    return "card", {"card_index": i, "target_city": cn}

        # Censorship -- target cities with press buildings (if infiltrated)
        if name == "Censorship":
            for cn in cities:
                c = state.cities[cn]
                if c.infiltrated and c.get_buildings_of_type("propagandist", "press"):
                    return "card", {"card_index": i, "target_city": cn}
            # Even without intel, target cities flagged non-govt
            for cn in cities:
                if state.cities[cn].flag == "propagandist":
                    return "card", {"card_index": i, "target_city": cn}

        # Crackdown -- last resort on high-value targets
        if name == "Crackdown":
            for cn in cities:
                c = state.cities[cn]
                if c.infiltrated and c.total_anarchist_workers >= 4:
                    return "card", {"card_index": i, "target_city": cn}

        # Show Trial, Informant, Bounty -- play on cities with prisoners
        if name in ("Show Trial", "Informant"):
            for cn in cities:
                if state.cities[cn].jail:
                    return "card", {"card_index": i, "target_city": cn}

        if name == "Bounty":
            for cn in cities:
                if state.cities[cn].suspicion >= 2:
                    return "card", {"card_index": i, "target_city": cn}

        # Propaganda Poster -- play anywhere with street people
        if name == "Propaganda Poster":
            for cn in cities:
                if state.cities[cn].street >= 2:
                    return "card", {"card_index": i, "target_city": cn}

        # Telegraph -- patrol multiple cities at once
        if name == "Telegraph":
            targets = [(cn, state.cities[cn].suspicion) for cn in cities if not state.cities[cn].patrolled]
            targets.sort(key=lambda x: -x[1])
            if targets:
                return "card", {"card_index": i, "target_city": targets[0][0]}

        # Agent Provocateur -- plant in suspicious cities
        if name == "Agent Provocateur":
            for cn in cities:
                c = state.cities[cn]
                if c.suspicion >= 2 and not c.agent_provocateur:
                    return "card", {"card_index": i, "target_city": cn}
            # Plant in anarchist-controlled cities
            for cn in cities:
                if state.cities[cn].flag in ANARCHIST_ROLES and not state.cities[cn].agent_provocateur:
                    return "card", {"card_index": i, "target_city": cn}

        # Martial Law -- use on high-threat regions
        if name == "Martial Law":
            for cn in cities:
                c = state.cities[cn]
                if c.flag in ANARCHIST_ROLES and c.total_anarchist_workers >= 3:
                    return "card", {"card_index": i, "target_city": cn}

        # Deploy Agents -- patrol unpatrolled cities, prefer ones with activity
        if name == "Deploy Agents":
            for cn in cities:
                c = state.cities[cn]
                if not c.patrolled and c.total_anarchist_workers > 0:
                    return "card", {"card_index": i, "target_city": cn}
            for cn in cities:
                if not state.cities[cn].patrolled:
                    return "card", {"card_index": i, "target_city": cn}
            return "card", {"card_index": i, "target_city": cities[0]}

    return "pass", {}


def _anarchist_bot(state, role, hand):
    """Anarchist bot: build up then attack."""
    cities = list(REGIONS.keys())
    random.shuffle(cities)

    # Find cities where we have presence
    my_cities = [cn for cn in cities if state.cities[cn].workers.get(role, 0) > 0 or state.cities[cn].buildings.get(role)]
    other_cities = [cn for cn in cities if cn not in my_cities]

    for i, card in enumerate(hand):
        if card["type"] == "reaction":
            continue
        # Only play cards from our pool (or universal)
        if card.get("pool") and card["pool"] != role:
            continue

        name = card["name"]

        # -- PRESS BOT --
        if role == "propagandist":
            if name == "Call Election":
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.green > c.loyal + c.street and cn not in state.elections_won:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Print Run":
                # Only requires 1+ loyal now (card converts min(2,loyal))
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.get_buildings_of_type("propagandist", "press") and c.loyal >= 1 and c.censored_rounds <= 0:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Inflammatory Article":
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.get_buildings_of_type("propagandist", "press") and c.street >= 1 and c.censored_rounds <= 0:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Counter-Narrative":
                for cn in my_cities:
                    if state.cities[cn].suspicion >= 2:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Exposé":
                for cn in cities:
                    if state.cities[cn].garrison > 0:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "National Broadsheet":
                # Only play when the prereq is actually met (2+ uncensored press cities)
                press_cities = [cn for cn, c in state.cities.items()
                                if c.get_buildings_of_type("propagandist", "press") and c.censored_rounds <= 0]
                if len(press_cities) >= 2:
                    return "card", {"card_index": i, "target_city": press_cities[0]}

            if name == "Leaflet Drop":
                for cn in cities:
                    if state.cities[cn].street >= 1:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Move Workers" and role == "propagandist":
                # Move to cities without presence
                for cn in my_cities:
                    for nb in REGIONS[cn]["neighbors"]:
                        if state.cities[nb].workers.get("propagandist", 0) == 0:
                            return "card", {"card_index": i, "target_city": nb}

            if name == "Hidden Printer":
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.get_buildings_of_type("propagandist", "press") and (c.suspicion >= 2 or c.censored_rounds > 0):
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Build Press":
                # Core priority — build everywhere we can
                for cn in my_cities:
                    c = state.cities[cn]
                    if (c.workers.get("propagandist", 0) >= 2
                            and not c.get_buildings_of_type("propagandist", "press")):
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Recruit Writers" and state.reserves.get("propagandist", 0) > 0:
                # PRIORITY 1: top up a city that has exactly 1 writer (ready for Build Press)
                for cn in cities:
                    c = state.cities[cn]
                    if (c.workers.get("propagandist", 0) == 1
                            and not c.get_buildings_of_type("propagandist", "press")):
                        return "card", {"card_index": i, "target_city": cn}
                # PRIORITY 2: stack a city where we already have a press
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.get_buildings_of_type("propagandist", "press"):
                        return "card", {"card_index": i, "target_city": cn}
                if my_cities:
                    return "card", {"card_index": i, "target_city": my_cities[0]}
                if cities:
                    return "card", {"card_index": i, "target_city": cities[0]}

            if name == "Dispatch Writers" and state.reserves.get("propagandist", 0) > 0:
                # Seed a fresh city — 2 writers means Build Press is ready next turn
                for cn in cities:
                    c = state.cities[cn]
                    if (not c.get_buildings_of_type("propagandist", "press")
                            and c.workers.get("propagandist", 0) == 0):
                        return "card", {"card_index": i, "target_city": cn}
                # Fall back: expand to any pressless city
                for cn in cities:
                    if not state.cities[cn].get_buildings_of_type("propagandist", "press"):
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Snitch" and state.reserves.get("propagandist", 0) < 2:
                # Last-resort rat when writers run out
                for cn in cities:
                    c = state.cities[cn]
                    for tr in ANARCHIST_ROLES:
                        if tr != "propagandist" and c.buildings.get(tr):
                            return "card", {"card_index": i, "target_city": cn,
                                            "extra": {"target_role": tr}}

        # -- ORGANIZER BOT --
        elif role == "organizer":
            # Helpers: who's in the network, who's adjacent to it
            sh_cities = [cn for cn in cities
                         if state.cities[cn].count_role_building_type("organizer", "safe_house") > 0]
            network_cities = set(state._get_network_cities())
            # Cities adjacent to our network (priority targets for spreading)
            adjacent_to_network = set()
            for ncn in network_cities:
                for nb in REGIONS[ncn]["neighbors"]:
                    if nb not in network_cities:
                        adjacent_to_network.add(nb)

            if name == "Revolution":
                # Win condition check: 3+ ready network cities triggers network revolution
                ready = [n for n in network_cities if state.cities[n].workers["organizer"] >= 1]
                if len(ready) >= 3:
                    return "card", {"card_index": i, "target_city": ready[0]}

            if name == "Build Safe House":
                # PRIORITY 1: build in an adjacent-to-network city to EXTEND network
                # (these cities MUST have an organizer worker already)
                if state.reserves.get("organizer", 0) > 0:
                    for cn in adjacent_to_network:
                        c = state.cities[cn]
                        if (c.workers.get("organizer", 0) > 0
                                and c.count_role_building_type("organizer", "safe_house") == 0):
                            return "card", {"card_index": i, "target_city": cn}
                    # PRIORITY 2: any city we occupy WITHOUT a safe house yet
                    for cn in my_cities:
                        c = state.cities[cn]
                        if (c.workers.get("organizer", 0) > 0
                                and c.count_role_building_type("organizer", "safe_house") == 0):
                            return "card", {"card_index": i, "target_city": cn}
                    # PRIORITY 3 (fallback): stack a 2nd safe house in an existing SH city
                    # Only if we have <2 safe-house cities total (avoid wasting cards late)
                    if len(sh_cities) < 2:
                        for cn in my_cities:
                            c = state.cities[cn]
                            if c.workers.get("organizer", 0) > 0:
                                return "card", {"card_index": i, "target_city": cn}

            if name == "Lay Underground Rail":
                # Rails require: (1) adjacent cities, (2) 1+ organizer worker at each endpoint,
                # (3) pair not already railed.
                def can_rail(a, b):
                    if a == b or b not in REGIONS[a]["neighbors"]:
                        return False
                    if state.cities[a].workers.get("organizer", 0) < 1:
                        return False
                    if state.cities[b].workers.get("organizer", 0) < 1:
                        return False
                    return frozenset({a, b}) not in state.rails

                # PRIORITY 1: shortcut between two safe-house cities (expands network)
                for a in sh_cities:
                    for nb in REGIONS[a]["neighbors"]:
                        if nb in sh_cities and can_rail(a, nb):
                            return "card", {"card_index": i, "target_city": a,
                                            "extra": {"from_city": a, "to_city": nb}}
                # PRIORITY 2: safe-house city ↔ any occupied adjacent city (extends net)
                for a in sh_cities:
                    for nb in REGIONS[a]["neighbors"]:
                        if can_rail(a, nb):
                            return "card", {"card_index": i, "target_city": a,
                                            "extra": {"from_city": a, "to_city": nb}}
                # PRIORITY 3: any two adjacent occupied cities
                for cn in my_cities:
                    for nb in REGIONS[cn]["neighbors"]:
                        if can_rail(cn, nb):
                            return "card", {"card_index": i, "target_city": cn,
                                            "extra": {"from_city": cn, "to_city": nb}}

            if name == "Forge Papers":
                for cn in cities:
                    if state.cities[cn].jail:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Safehouse Upgrade":
                for cn in my_cities:
                    c = state.cities[cn]
                    shs = c.get_buildings_of_type("organizer", "safe_house")
                    if shs and not any(b.get("fortified") for b in shs):
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Dispatch Organizers" and state.reserves.get("organizer", 0) > 0:
                # PRIORITY 1: adjacent-to-network city without our workers (sets up
                # next Build Safe House to extend the network)
                for cn in adjacent_to_network:
                    if state.cities[cn].workers.get("organizer", 0) == 0:
                        return "card", {"card_index": i, "target_city": cn}
                # PRIORITY 2: any city without safe house (general expansion)
                for cn in cities:
                    if state.cities[cn].count_role_building_type("organizer", "safe_house") == 0:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Recruit Network" and state.reserves.get("organizer", 0) > 0:
                # PRIORITY 1: adjacent-to-network empty city (prep for Build Safe House)
                for cn in adjacent_to_network:
                    if state.cities[cn].workers.get("organizer", 0) == 0:
                        return "card", {"card_index": i, "target_city": cn}
                # PRIORITY 2: existing safe-house city (get worker bonus + reinforce)
                for cn in sh_cities:
                    return "card", {"card_index": i, "target_city": cn}
                # PRIORITY 3: any of our cities
                if my_cities:
                    return "card", {"card_index": i, "target_city": my_cities[0]}

            if name == "Safe Passage":
                # PRIORITY: move into an adjacent-to-network empty city (extend network)
                for cn in my_cities:
                    for nb in REGIONS[cn]["neighbors"]:
                        if (nb in adjacent_to_network
                                and state.cities[nb].workers.get("organizer", 0) == 0):
                            return "card", {"card_index": i, "target_city": nb}
                # Fallback: any adjacent empty city
                for cn in my_cities:
                    for nb in REGIONS[cn]["neighbors"]:
                        if state.cities[nb].workers.get("organizer", 0) == 0:
                            return "card", {"card_index": i, "target_city": nb}
                if my_cities:
                    nbs = REGIONS[my_cities[0]]["neighbors"]
                    if nbs:
                        return "card", {"card_index": i, "target_city": nbs[0]}

            if name == "Underground Railroad":
                # Move workers across our chain into an empty network city that
                # could anchor a new safe house.
                if len(network_cities) >= 2:
                    # Pick a source with spare workers, dest with 0 workers
                    source = None
                    for cn in network_cities:
                        if state.cities[cn].workers.get("organizer", 0) >= 2:
                            source = cn
                            break
                    if source:
                        for dest in network_cities:
                            if dest != source and state.cities[dest].workers.get("organizer", 0) == 0:
                                return "card", {"card_index": i, "target_city": dest,
                                                "extra": {"from_city": source, "to_city": dest}}

            if name == "Smuggle":
                # Move a safe-house building from a heavily-stacked city to an
                # unbuilt city in the network. Rarely optimal; conservative play.
                if len(sh_cities) >= 2:
                    # Only smuggle if a city has 2+ safe houses (redundant stock)
                    for cn in sh_cities:
                        shs = state.cities[cn].count_role_building_type("organizer", "safe_house")
                        if shs >= 2:
                            for dest in adjacent_to_network:
                                if state.cities[dest].count_role_building_type("organizer", "safe_house") == 0:
                                    return "card", {"card_index": i, "target_city": dest,
                                                    "extra": {"from_city": cn, "move_role": "organizer"}}

            if name == "Trade Union" and state.reserves.get("organizer", 0) > 0:
                # Industrial city, prefer one with a safe house
                industrials = [cn for cn in cities if REGIONS[cn].get("city_type") == "industrial"]
                with_sh = [cn for cn in industrials
                           if state.cities[cn].count_role_building_type("organizer", "safe_house") > 0]
                if with_sh:
                    return "card", {"card_index": i, "target_city": with_sh[0]}
                if industrials:
                    return "card", {"card_index": i, "target_city": industrials[0]}

            if name == "Community Hall" and state.reserves.get("organizer", 0) > 0:
                if sh_cities:
                    return "card", {"card_index": i, "target_city": sh_cities[0]}
                # Fallback: fan-out places 4 in target city
                if my_cities:
                    return "card", {"card_index": i, "target_city": my_cities[0]}

            if name == "General Meeting" and state.reserves.get("organizer", 0) > 0:
                # Reinforce our weakest occupied city
                if my_cities:
                    my_cities_sorted = sorted(my_cities,
                                              key=lambda cn: state.cities[cn].workers.get("organizer", 0))
                    return "card", {"card_index": i, "target_city": my_cities_sorted[0]}
                if cities:
                    return "card", {"card_index": i, "target_city": cities[0]}

            if name == "Mutual Aid":
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers.get("organizer", 0) > 0:
                        for ar in ANARCHIST_ROLES:
                            if ar != "organizer" and c.workers.get(ar, 0) > 0:
                                return "card", {"card_index": i, "target_city": cn}

            if name == "General Strike":
                industrial_sh = sum(1 for n, c in state.cities.items()
                                    if REGIONS[n].get("city_type") == "industrial"
                                    and c.count_role_building_type("organizer", "safe_house") > 0)
                if industrial_sh >= 2:
                    return "card", {"card_index": i, "target_city": my_cities[0] if my_cities else cities[0]}

            if name == "Underground Press":
                # Play whenever you have ≥2 safe houses with ≥1 loyal city in the network.
                if len(sh_cities) >= 2:
                    target = next(
                        (cn for cn in sh_cities if state.cities[cn].loyal > 0),
                        sh_cities[0],
                    )
                    return "card", {"card_index": i, "target_city": target}

            if name == "Snitch" and state.reserves.get("organizer", 0) < 2:
                # Desperate organizer rats out an ally for recruits
                for cn in cities:
                    c = state.cities[cn]
                    for tr in ANARCHIST_ROLES:
                        if tr != "organizer" and c.buildings.get(tr):
                            return "card", {"card_index": i, "target_city": cn,
                                            "extra": {"target_role": tr}}

        # -- MILITANT BOT --
        elif role == "militant":
            if name == "Arms Buildup":
                for cn in my_cities:
                    if state.cities[cn].get_buildings_of_type("militant", "arms_cache") and state.reserves.get("militant", 0) > 0:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Recruit Fighters":
                if state.reserves.get("militant", 0) > 0:
                    # Prefer arms cache city, else any of our cities, else any city
                    for cn in my_cities:
                        if state.cities[cn].get_buildings_of_type("militant", "arms_cache"):
                            return "card", {"card_index": i, "target_city": cn}
                    if my_cities:
                        return "card", {"card_index": i, "target_city": my_cities[0]}
                    if cities:
                        return "card", {"card_index": i, "target_city": cities[0]}

            if name == "Sabotage":
                min_m = 1 if state.destruction_points >= 6 else 2
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers["militant"] >= min_m and c.garrison > 0:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Assassination":
                min_m = 1 if state.destruction_points >= 6 else 2
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers["militant"] >= min_m and c.loyal >= 2:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Bombing":
                min_m = 1 if state.destruction_points >= 6 else 2
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers["militant"] >= min_m:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Propaganda of the Deed":
                min_m = 1 if state.destruction_points >= 6 else 2
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers["militant"] >= min_m and (c.loyal + c.street) >= 3:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Insurrection":
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers["militant"] >= INSURRECTION_FIGHTERS and c.garrison == 0:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Move Fighters":
                for cn in my_cities:
                    for nb in REGIONS[cn]["neighbors"]:
                        if state.cities[nb].workers.get("militant", 0) == 0:
                            return "card", {"card_index": i, "target_city": nb}

            if name == "Scatter":
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers.get("militant", 0) >= 3 and c.suspicion >= 3:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Dynamite Cache":
                for cn in my_cities:
                    c = state.cities[cn]
                    caches = c.get_buildings_of_type("militant", "arms_cache")
                    if caches and not any(b.get("dynamite") for b in caches):
                        return "card", {"card_index": i, "target_city": cn}

            if name == "False Flag":
                min_m = 1 if state.destruction_points >= 6 else 2
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers["militant"] >= min_m and c.loyal >= 2:
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Build Arms Cache":
                for cn in my_cities:
                    c = state.cities[cn]
                    if c.workers.get("militant", 0) >= 2 and not c.get_buildings_of_type("militant", "arms_cache"):
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Dispatch Fighters" and state.reserves.get("militant", 0) > 0:
                # Target a city without our arms cache — extend threat
                for cn in cities:
                    if not state.cities[cn].get_buildings_of_type("militant", "arms_cache"):
                        return "card", {"card_index": i, "target_city": cn}

            if name == "Snitch" and state.reserves.get("militant", 0) < 2:
                # Cornered militant trades an ally for fighters
                for cn in cities:
                    c = state.cities[cn]
                    for tr in ANARCHIST_ROLES:
                        if tr != "militant" and c.buildings.get(tr):
                            return "card", {"card_index": i, "target_city": cn,
                                            "extra": {"target_role": tr}}

    return "pass", {}
