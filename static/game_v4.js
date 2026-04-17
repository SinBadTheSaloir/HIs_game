/* ─── La Propagande par le Fait v4 ─── */

let STATE = null;
let SELECTED_CITY = null;
let PENDING_CARD = null;  // {index, card, needsCity, needsExtra}
let REACTION_TRIGGER = null;

// ─── API ───

async function api(url, body = null) {
    const opts = body
        ? { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body) }
        : { method: "GET" };
    const res = await fetch(url, opts);
    return res.json();
}

// ─── START ───

async function startGame() {
    const data = await api("/api/new_game", {});
    if (data.ok) {
        STATE = data.state;
        document.getElementById("start-screen").style.display = "none";
        document.getElementById("game-screen").style.display = "block";
        render();
    }
}

// ─── RENDER ───

function render() {
    if (!STATE) return;

    // Top bar
    document.getElementById("turn-num").textContent = STATE.turn;
    document.getElementById("a-points").textContent = STATE.anarchist_points;
    document.getElementById("g-points").textContent = STATE.govt_points;
    document.getElementById("total-dead").textContent = STATE.total_dead;

    // Count cities
    let aCities = 0, gCities = 0;
    for (const city of Object.values(STATE.cities)) {
        if (city.controller === "anarchist") aCities++;
        else gCities++;
    }
    document.getElementById("a-cities").textContent = aCities;
    document.getElementById("g-cities").textContent = gCities;

    // Commune banner
    const cb = document.getElementById("commune-banner");
    cb.style.display = STATE.commune_declared ? "block" : "none";
    if (STATE.commune_declared) {
        cb.textContent = `THE COMMUNE IS DECLARED — HELD ${STATE.commune_turns_held}/2 TURNS`;
    }

    renderMap();
    renderHand();
    renderLog();

    if (SELECTED_CITY) {
        renderCityDetail(SELECTED_CITY);
    }

    // Check game over
    if (STATE.phase === "game_over") {
        showGameOver();
    }
}

function renderMap() {
    const container = document.getElementById("map-container");
    container.innerHTML = "";

    const cities = STATE.cities;
    const regions = STATE.regions;

    // Draw connections first
    const drawn = new Set();
    for (const [name, rdata] of Object.entries(regions)) {
        for (const neighbor of rdata.neighbors) {
            const key = [name, neighbor].sort().join("-");
            if (drawn.has(key)) continue;
            drawn.add(key);

            const x1 = rdata.x * 100;
            const y1 = (1 - rdata.y) * 100;
            const nr = regions[neighbor];
            const x2 = nr.x * 100;
            const y2 = (1 - nr.y) * 100;

            const line = document.createElement("div");
            line.className = "city-connection";
            const dx = x2 - x1;
            const dy = y2 - y1;
            const len = Math.sqrt(dx * dx + dy * dy);
            const angle = Math.atan2(dy, dx) * 180 / Math.PI;
            line.style.left = x1 + "%";
            line.style.top = y1 + "%";
            line.style.width = len + "%";
            line.style.transform = `rotate(${angle}deg)`;
            container.appendChild(line);
        }
    }

    // Draw cities
    for (const [name, cdata] of Object.entries(cities)) {
        const rdata = regions[name];
        const node = document.createElement("div");
        node.className = "city-node";
        if (cdata.controller === "anarchist") node.classList.add("anarchist-controlled");
        else node.classList.add("govt-controlled");
        if (SELECTED_CITY === name) node.classList.add("selected");

        node.style.left = (rdata.x * 100) + "%";
        node.style.top = ((1 - rdata.y) * 100) + "%";
        node.onclick = () => selectCity(name);

        // Bubble
        const bubble = document.createElement("div");
        bubble.className = "city-bubble";

        const label = document.createElement("div");
        label.className = "city-label";
        label.textContent = name.toUpperCase();

        const pop = document.createElement("div");
        pop.className = "city-pop";
        const alive = cdata.total_alive;
        pop.textContent = `${alive} alive / ${cdata.dead} dead`;

        // Mini bars
        const bars = document.createElement("div");
        bars.className = "city-mini-bars";

        const total = cdata.street + cdata.loyal + (cdata.underground || 0) + cdata.jail + cdata.dead;
        if (total > 0) {
            addBar(bars, "street", cdata.street, total);
            addBar(bars, "loyal", cdata.loyal, total);
            if (cdata.underground !== null) {
                addBar(bars, "underground", cdata.underground, total);
            } else if (cdata.missing > 0) {
                addBar(bars, "underground", cdata.missing, total);  // show as unknown
            }
            addBar(bars, "jail", cdata.jail, total);
            addBar(bars, "dead", cdata.dead, total);
        }

        // Suspicion glow
        const susp = cdata.suspicion || 0;
        if (susp >= 2) {
            bubble.style.boxShadow = `0 0 ${susp * 4}px rgba(201, 180, 88, ${susp * 0.15})`;
        }
        if (cdata.safe_house) {
            bubble.style.boxShadow = `0 0 12px rgba(90, 170, 90, 0.4)`;
        }

        bubble.appendChild(label);
        bubble.appendChild(pop);
        bubble.appendChild(bars);
        node.appendChild(bubble);
        container.appendChild(node);
    }
}

function addBar(parent, cls, count, total) {
    if (count <= 0) return;
    const bar = document.createElement("div");
    bar.className = "mini-bar " + cls;
    bar.style.width = Math.max(3, (count / total) * 50) + "px";
    parent.appendChild(bar);
}

function selectCity(name) {
    SELECTED_CITY = name;

    // If we're waiting for a city target for a card, confirm it
    if (PENDING_CARD && PENDING_CARD.needsCity) {
        document.getElementById("modal-instructions").textContent = `Target: ${name}. Confirm?`;
        PENDING_CARD.targetCity = name;
    }

    render();
    document.getElementById("city-detail").style.display = "block";
}

function renderCityDetail(name) {
    const city = STATE.cities[name];
    if (!city) return;

    document.getElementById("city-name").textContent = name;
    const ctrl = document.getElementById("city-controller");
    ctrl.textContent = city.controller.toUpperCase();
    ctrl.className = city.controller;

    // Tokens
    renderZoneTokens("zone-street", "count-street", city.street, "street");
    renderZoneTokens("zone-loyal", "count-loyal", city.loyal, "loyal");

    if (city.underground !== null) {
        renderZoneTokens("zone-underground", "count-underground", city.underground, "underground", city.radicalized);
    } else {
        // Govt view: show missing as unknown
        const missing = city.missing || 0;
        renderZoneTokens("zone-underground", "count-underground", missing, "unknown");
    }

    renderZoneTokens("zone-jail", "count-jail", city.jail, "jail");

    // Status bars
    const suspicion = city.suspicion || 0;
    const tension = city.tension || 0;
    document.getElementById("bar-suspicion").style.width = (suspicion / 5 * 100) + "%";
    document.getElementById("val-suspicion").textContent = suspicion;
    document.getElementById("bar-tension").style.width = (tension / 3 * 100) + "%";
    document.getElementById("val-tension").textContent = tension;

    // Safe house
    const shBadge = document.getElementById("safe-house-badge");
    shBadge.style.display = city.safe_house ? "block" : "none";

    // Network info
    const netInfo = document.getElementById("network-info");
    if (STATE.regions[name]) {
        let connected = 0;
        for (const nb of STATE.regions[name].neighbors) {
            const nc = STATE.cities[nb];
            if (nc && nc.underground !== null && nc.underground > 0) connected++;
            else if (nc && nc.underground === null && nc.missing > 0) connected++;  // might have underground
        }
        if (connected > 0) {
            netInfo.textContent = `Network: ${connected} connected neighbor${connected > 1 ? 's' : ''} (+${Math.min(connected, 3)} recruitment bonus)`;
        } else {
            netInfo.textContent = "Network: isolated (no bonus)";
        }
    }

    document.getElementById("city-dead-count").textContent = city.dead;
    document.getElementById("dead-by-a").textContent = city.dead_by_anarchist;
    document.getElementById("dead-by-g").textContent = city.dead_by_government;
}

function renderZoneTokens(containerId, countId, count, cls, radicalizedCount = 0) {
    const container = document.getElementById(containerId);
    const counter = document.getElementById(countId);
    container.innerHTML = "";
    counter.textContent = count;

    for (let i = 0; i < count; i++) {
        const t = document.createElement("div");
        t.className = "token " + cls;
        if (cls === "underground" && i < radicalizedCount) {
            t.classList.add("radicalized");
        }
        container.appendChild(t);
    }
}

function renderHand() {
    const container = document.getElementById("hand-cards");
    container.innerHTML = "";

    if (!STATE.hand) return;

    for (let i = 0; i < STATE.hand.length; i++) {
        const card = STATE.hand[i];
        const el = document.createElement("div");
        el.className = "hand-card";

        const canAfford = card.actions <= STATE.actions_remaining;
        const isReaction = card.type === "reaction";
        if (!canAfford && !isReaction) {
            el.classList.add("disabled");
        }

        el.innerHTML = `
            <div class="card-name">${card.name}</div>
            <div class="card-type ${card.type}">${card.type.toUpperCase()}</div>
            <div class="card-desc">${card.desc}</div>
            <div class="card-cost">${card.actions} action${card.actions !== 1 ? 's' : ''}</div>
        `;

        if (canAfford && !isReaction) {
            el.onclick = () => initCardPlay(i, card);
        }

        container.appendChild(el);
    }

    // Update whisper button
    const whisperBtn = document.getElementById("btn-whisper");
    whisperBtn.disabled = STATE.actions_remaining <= 0;
}

function renderLog() {
    const container = document.getElementById("log-entries");
    container.innerHTML = "";
    if (!STATE.log) return;

    for (const entry of STATE.log) {
        const el = document.createElement("div");
        el.className = "log-entry";
        el.innerHTML = `<span class="log-turn">T${entry.turn}</span> ${entry.msg}`;
        container.appendChild(el);
    }
    container.scrollTop = container.scrollHeight;
}

// ─── CARD PLAY ───

function initCardPlay(index, card) {
    PENDING_CARD = {
        index: index,
        card: card,
        needsCity: true,
        targetCity: SELECTED_CITY,
        extra: {},
    };

    // Cards that need special input
    const needsCitySelection = [
        "Underground Press", "Louise Michel Speaks", "Mutual Aid", "War Weariness",
        "Bombing", "Cafe Bomb", "Assassination", "General Strike",
        "Uprising", "Declare the Commune", "Safe House",
        "Patriotic Rally", "Church Support", "Prefect System", "Bread Subsidies",
        "Raid", "Lois Scelerates", "Clemenceau's Iron Fist", "Execute a Prisoner",
        "Reward Poster",
    ];

    // Faure's Tour needs 3 cities
    if (card.name === "Faure's Tour") {
        PENDING_CARD.needsCity = false;
        PENDING_CARD.faureCities = [];
        showFaureModal();
        return;
    }

    // Censorship Bureau needs card selection (show anarchist hand)
    if (card.name === "Censorship Bureau") {
        PENDING_CARD.needsCity = false;
        showCensorshipModal();
        return;
    }

    // Mutual Aid needs extra choice
    if (card.name === "Mutual Aid") {
        showMutualAidModal();
        return;
    }

    // Raid needs question count
    if (card.name === "Raid") {
        showRaidModal();
        return;
    }

    // Conscription doesn't need a city
    if (card.name === "Conscription") {
        PENDING_CARD.needsCity = false;
        showModal(card, "Conscription affects ALL cities. Draft 1 person from each.");
        return;
    }

    if (needsCitySelection.includes(card.name)) {
        let inst = "Select a city on the map, then confirm.";
        if (card.name === "Declare the Commune") inst = "This targets Paris. Confirm?";
        if (card.name === "Declare the Commune") PENDING_CARD.targetCity = "Paris";
        showModal(card, inst);
    } else {
        showModal(card, "Confirm to play this card.");
    }
}

function showModal(card, instructions) {
    document.getElementById("modal-card-name").textContent = card.name;
    document.getElementById("modal-card-desc").textContent = card.desc;
    document.getElementById("modal-instructions").textContent = instructions;
    if (PENDING_CARD.targetCity) {
        document.getElementById("modal-instructions").textContent =
            instructions + ` Target: ${PENDING_CARD.targetCity}`;
    }
    document.getElementById("modal-extra").style.display = "none";
    document.getElementById("card-modal").style.display = "flex";
}

function showRaidModal() {
    const card = PENDING_CARD.card;
    document.getElementById("modal-card-name").textContent = card.name;
    document.getElementById("modal-card-desc").textContent = card.desc;

    let inst = "Select a city, then pick how many to question (1-3).";
    if (PENDING_CARD.targetCity) inst += ` Target: ${PENDING_CARD.targetCity}`;
    document.getElementById("modal-instructions").textContent = inst;

    const extraDiv = document.getElementById("modal-extra");
    extraDiv.style.display = "block";
    extraDiv.innerHTML = `
        <label style="color:#8a8a7a;font-size:0.85rem;">
            Question how many?
            <select id="raid-count" style="background:#1a1a25;color:#d4d0c8;border:1px solid #2a2a35;padding:4px 8px;font-family:'Courier New',monospace;">
                <option value="1">1 (safe)</option>
                <option value="2" selected>2 (standard)</option>
                <option value="3">3 (aggressive)</option>
            </select>
        </label>
        <label style="color:#8a8a7a;font-size:0.85rem;display:block;margin-top:8px;">
            <input type="checkbox" id="raid-poster"> Use Reward Poster (if active)
        </label>
    `;
    document.getElementById("card-modal").style.display = "flex";
}

function showMutualAidModal() {
    const card = PENDING_CARD.card;
    document.getElementById("modal-card-name").textContent = card.name;
    document.getElementById("modal-card-desc").textContent = card.desc;
    document.getElementById("modal-instructions").textContent =
        "Select source city on map. Choose action below.";

    const extraDiv = document.getElementById("modal-extra");
    extraDiv.style.display = "block";

    // Get neighbors of selected city
    let neighborOpts = "";
    if (SELECTED_CITY && STATE.regions[SELECTED_CITY]) {
        for (const n of STATE.regions[SELECTED_CITY].neighbors) {
            neighborOpts += `<option value="${n}">${n}</option>`;
        }
    }

    extraDiv.innerHTML = `
        <div style="display:flex;flex-direction:column;gap:8px;">
            <label style="color:#8a8a7a;font-size:0.85rem;">
                <input type="radio" name="aid-action" value="move" checked> Move underground to:
                <select id="aid-dest" style="background:#1a1a25;color:#d4d0c8;border:1px solid #2a2a35;padding:4px;font-family:'Courier New',monospace;">
                    ${neighborOpts}
                </select>
            </label>
            <label style="color:#8a8a7a;font-size:0.85rem;">
                <input type="radio" name="aid-action" value="jailbreak"> Jailbreak (free 1 from jail → underground)
            </label>
        </div>
    `;
    document.getElementById("card-modal").style.display = "flex";
}

function showFaureModal() {
    const card = PENDING_CARD.card;
    document.getElementById("modal-card-name").textContent = card.name;
    document.getElementById("modal-card-desc").textContent = card.desc;
    document.getElementById("modal-instructions").textContent = "Pick up to 3 cities:";

    const extraDiv = document.getElementById("modal-extra");
    extraDiv.style.display = "block";

    let html = '<div style="display:flex;flex-wrap:wrap;gap:6px;">';
    for (const name of Object.keys(STATE.cities)) {
        html += `<label style="color:#8a8a7a;font-size:0.8rem;">
            <input type="checkbox" class="faure-city" value="${name}"> ${name}
        </label>`;
    }
    html += '</div>';
    extraDiv.innerHTML = html;
    document.getElementById("card-modal").style.display = "flex";
}

function showCensorshipModal() {
    const card = PENDING_CARD.card;
    document.getElementById("modal-card-name").textContent = card.name;
    document.getElementById("modal-card-desc").textContent = "You see the anarchist's hand. Pick one to confiscate.";
    document.getElementById("modal-instructions").textContent = "Select a card to discard:";

    const extraDiv = document.getElementById("modal-extra");
    extraDiv.style.display = "block";

    // We don't actually see the anarchist's hand as govt, but since human is anarchist
    // and AI is govt, this card won't appear in human hand normally.
    // If it does appear (future multiplayer), show placeholder
    extraDiv.innerHTML = `
        <select id="censor-index" style="background:#1a1a25;color:#d4d0c8;border:1px solid #2a2a35;padding:4px;font-family:'Courier New',monospace;">
            <option value="0">Card 0</option>
        </select>
    `;
    document.getElementById("card-modal").style.display = "flex";
}

async function confirmCard() {
    if (!PENDING_CARD) return;

    const body = {
        card_index: PENDING_CARD.index,
        target_city: PENDING_CARD.targetCity,
        extra: {},
    };

    // Gather extra inputs
    const card = PENDING_CARD.card;

    if (card.name === "Raid") {
        const countEl = document.getElementById("raid-count");
        const posterEl = document.getElementById("raid-poster");
        body.extra.questions = parseInt(countEl ? countEl.value : 2);
        body.extra.use_poster = posterEl ? posterEl.checked : false;
    }

    if (card.name === "Mutual Aid") {
        const action = document.querySelector('input[name="aid-action"]:checked');
        if (action && action.value === "jailbreak") {
            body.extra.action = "jailbreak";
        } else {
            const dest = document.getElementById("aid-dest");
            body.extra.action = "move";
            body.extra.to = dest ? dest.value : "";
        }
    }

    if (card.name === "Faure's Tour") {
        const checks = document.querySelectorAll(".faure-city:checked");
        body.extra.cities = Array.from(checks).map(c => c.value).slice(0, 3);
        body.target_city = body.extra.cities[0] || null;
    }

    if (card.name === "Conscription") {
        body.target_city = null;
    }

    if (card.name === "Censorship Bureau") {
        const idx = document.getElementById("censor-index");
        body.extra.discard_index = parseInt(idx ? idx.value : 0);
    }

    document.getElementById("card-modal").style.display = "none";

    const data = await api("/api/play_card", body);
    if (data.error) {
        alert(data.error);
        PENDING_CARD = null;
        return;
    }

    STATE = data.state;
    PENDING_CARD = null;

    // Check for reaction triggers
    if (data.await_reaction && data.trigger) {
        REACTION_TRIGGER = data.trigger;
        showReactionModal(data.trigger);
        return;
    }

    // Check for winner
    if (data.winner) {
        STATE._winner = data.winner;
        STATE._reason = data.reason;
        STATE.phase = "game_over";
    }

    render();
}

function cancelCard() {
    PENDING_CARD = null;
    document.getElementById("card-modal").style.display = "none";
}

// ─── REACTIONS ───

function showReactionModal(trigger) {
    document.getElementById("reaction-desc").textContent =
        `Death in ${trigger.city}. Play Martyrdom to radicalize 2 people?`;
    document.getElementById("reaction-modal").style.display = "flex";
}

async function playReaction() {
    if (!REACTION_TRIGGER) return;

    // Find Martyrdom in hand
    const idx = STATE.hand.findIndex(c => c.name === "Martyrdom");
    if (idx < 0) return;

    const data = await api("/api/react", {
        card_index: idx,
        target_city: REACTION_TRIGGER.city,
    });

    document.getElementById("reaction-modal").style.display = "none";
    REACTION_TRIGGER = null;

    if (data.ok) {
        STATE = data.state;
        if (data.winner) {
            STATE._winner = data.winner;
            STATE._reason = data.reason;
            STATE.phase = "game_over";
        }
    }
    render();
}

async function skipReaction() {
    document.getElementById("reaction-modal").style.display = "none";
    REACTION_TRIGGER = null;
    const data = await api("/api/skip_react", {});
    if (data.ok) {
        STATE = data.state;
        if (data.winner) {
            STATE._winner = data.winner;
            STATE._reason = data.reason;
            STATE.phase = "game_over";
        }
    }
    render();
}

// ─── FREE ACTION ───

async function doFreeAction() {
    if (!SELECTED_CITY) {
        alert("Select a city first");
        return;
    }
    const data = await api("/api/free_action", { target_city: SELECTED_CITY });
    if (data.error) {
        alert(data.error);
        return;
    }
    STATE = data.state;
    render();
}

// ─── END TURN ───

async function doEndTurn() {
    const data = await api("/api/end_turn", {});
    if (data.error) {
        alert(data.error);
        return;
    }

    STATE = data.state;

    // Show AI log
    if (data.ai_log && data.ai_log.length > 0) {
        // AI actions already in the game log
    }

    if (data.winner) {
        STATE.phase = "game_over";
        STATE._winner = data.winner;
        STATE._reason = data.reason;
    }

    render();
}

// ─── RAID RESULT ───

function closeRaidModal() {
    document.getElementById("raid-modal").style.display = "none";
}

// ─── GAME OVER ───

function showGameOver() {
    document.getElementById("game-screen").style.display = "none";
    document.getElementById("gameover-screen").style.display = "flex";

    const winner = STATE._winner || (STATE.anarchist_points > STATE.govt_points ? "anarchist" : "govt");
    const reason = STATE._reason || "";

    const title = document.getElementById("gameover-title");
    if (winner === "anarchist") {
        title.textContent = "THE PEOPLE PREVAIL";
        title.className = "anarchist-win";
    } else {
        title.textContent = "ORDER IS MAINTAINED";
        title.className = "govt-win";
    }
    document.getElementById("gameover-reason").textContent = reason;

    // Final score breakdown
    let aFinal = STATE.anarchist_points;
    let gFinal = STATE.govt_points;
    document.getElementById("a-points").textContent = aFinal;
    document.getElementById("g-points").textContent = gFinal;

    // Score
    document.getElementById("toll-anarchist").textContent = STATE.dead_by_anarchist;
    document.getElementById("toll-govt").textContent = STATE.dead_by_government;
    document.getElementById("toll-total").textContent = STATE.total_dead;

    // Survivors
    let totalPop = 0;
    for (const rdata of Object.values(STATE.regions || {})) {
        // We don't have pop in regions from state, calculate from cities
    }
    let survivors = 0;
    const cityTolls = document.getElementById("city-tolls");
    cityTolls.innerHTML = "";
    for (const [name, city] of Object.entries(STATE.cities)) {
        survivors += city.total_alive;
        const el = document.createElement("div");
        el.className = "city-toll";
        el.innerHTML = `<span>${name}</span><span class="ct-dead">${city.dead} dead / ${city.total_alive} alive</span>`;
        cityTolls.appendChild(el);
    }
    document.getElementById("toll-survivors").textContent = survivors;

    // Death log
    const logDiv = document.getElementById("death-log-final");
    logDiv.innerHTML = "";
    if (STATE.death_log) {
        for (const entry of STATE.death_log) {
            const line = document.createElement("div");
            line.textContent = `Turn ${entry.turn}: ${entry.count} killed in ${entry.city} — ${entry.cause} (${entry.side})`;
            logDiv.appendChild(line);
        }
    }
    // Also add full game log
    if (STATE.log) {
        const sep = document.createElement("div");
        sep.textContent = "── Full Game Log ──";
        sep.style.color = "#555";
        sep.style.margin = "8px 0";
        logDiv.appendChild(sep);
        for (const entry of STATE.log) {
            const line = document.createElement("div");
            line.textContent = `T${entry.turn}: ${entry.msg}`;
            logDiv.appendChild(line);
        }
    }
}
