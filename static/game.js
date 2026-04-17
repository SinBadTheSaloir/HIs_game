/* La Propagande par le Fait — Frontend Game Logic */

let gameState = null;
let selectedCardIdx = null;
let targetMode = null;  // null, or {card_index, targets_needed, valid_regions, prompt, collected: [], two_phase, prompt2}
let previousRegions = null;  // for AI change detection
let buyMode = false;  // true when player is picking a region to buy a unit
let moveMode = false; // true when player is picking regions to move a unit

// ─── INIT ───

document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('pick-anarchist').addEventListener('click', () => startGame('anarchist'));
    document.getElementById('pick-govt').addEventListener('click', () => startGame('govt'));
});

async function startGame(side) {
    const res = await fetch('/api/new_game', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({side})
    });
    gameState = await res.json();
    document.getElementById('side-picker').style.display = 'none';
    document.getElementById('game-container').classList.add('active');
    render();
}

// ─── API CALLS ───

async function placeStartingCell(region) {
    const res = await fetch('/api/place_cell', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({region})
    });
    const data = await res.json();
    if (data.error) {
        showToast(data.error);
        return;
    }
    gameState = data;
    render();
}

async function getCardInfo(cardIndex) {
    const res = await fetch('/api/card_info', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({card_index: cardIndex})
    });
    return await res.json();
}

async function playCard(cardIndex, targets) {
    const cardEl = document.querySelectorAll('.card')[cardIndex];
    const cardName = gameState.hand[cardIndex]?.name || '';
    const cardEffect = gameState.hand[cardIndex]?.effect || '';

    // Animate card flying out
    if (cardEl) {
        cardEl.classList.add('card-playing');
        await sleep(300);
    }

    const prevState = gameState ? JSON.parse(JSON.stringify(gameState)) : null;

    const res = await fetch('/api/play_card', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({card_index: cardIndex, targets})
    });
    const data = await res.json();
    if (data.error) {
        showToast(data.error, 'error');
        clearModes();
        return;
    }
    previousRegions = prevState ? prevState.regions : null;
    gameState = data;
    clearModes();
    render();

    // Animate affected regions
    if (targets.length > 0) {
        targets.forEach(t => animateRegion(t, cardEffect));
    }

    // Floating score popups
    if (prevState) {
        const aDiff = gameState.anarchist_points - prevState.anarchist_points;
        const gDiff = gameState.govt_points - prevState.govt_points;
        if (aDiff > 0) floatingText(`+${aDiff} pts`, '#ff4444');
        if (gDiff > 0) floatingText(`+${gDiff} pts`, '#4488cc');
        if (aDiff < 0) floatingText(`${aDiff} pts`, '#ff4444');
    }

    // Show card name toast
    showToast(`Played: ${cardName}`, 'success');
}

// ─── BUY UNIT ───

function toggleBuyMode() {
    if (buyMode) {
        clearModes();
        render();
        return;
    }
    if (!gameState.can_buy) {
        showToast(`Not enough food! Need ${gameState.buy_cost}`);
        return;
    }

    // Clear other modes first, then set buyMode
    targetMode = null;
    selectedCardIdx = null;
    moveMode = false;
    buyMode = true;

    // Set up target selection for buying
    const side = gameState.side;
    let validRegions;
    let prompt;
    if (side === 'anarchist') {
        validRegions = Object.keys(gameState.regions).filter(r => {
            const reg = gameState.regions[r];
            const totalCells = (reg.hidden_cells || 0) + reg.revealed_cells;
            return !reg.curfew && !reg.martial_law && totalCells < 3;
        });
        prompt = `Recruit cell (${gameState.buy_cost} food) — click a region`;
    } else {
        validRegions = Object.keys(gameState.regions).filter(r => {
            const reg = gameState.regions[r];
            return reg.owner === 'govt' && reg.garrison < 4;
        });
        prompt = `Deploy garrison (${gameState.buy_cost} food) — click a region`;
    }

    if (validRegions.length === 0) {
        showToast('No valid regions!');
        buyMode = false;
        return;
    }

    targetMode = {
        card_index: -1,
        targets_needed: 1,
        valid_regions: validRegions,
        prompt: prompt,
        prompt2: prompt,
        collected: [],
        two_phase: false,
    };
    render();
}

async function buyUnit(region) {
    const prevFood = gameState.food;
    const res = await fetch('/api/buy_unit', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({region})
    });
    const data = await res.json();
    if (data.error) {
        showToast(data.error, 'error');
        return;
    }
    gameState = data;
    clearModes();
    render();

    // Animate
    animateRegion(region, gameState.side === 'anarchist' ? 'place_cell' : 'add_garrison');
    const label = gameState.side === 'anarchist' ? 'Cell recruited!' : 'Garrison deployed!';
    showToast(label, 'success');
    floatingTextAt(region, `-${prevFood - gameState.food} food`, '#ffcc00');
}

// ─── MOVE UNIT (free action, 1 per turn) ───

function toggleMoveMode() {
    if (moveMode) {
        clearModes();
        render();
        return;
    }
    if (!gameState.can_move) {
        showToast('Already moved this turn (1 per turn)');
        return;
    }

    targetMode = null;
    selectedCardIdx = null;
    buyMode = false;
    moveMode = true;

    const side = gameState.side;
    let validRegions;
    let prompt;
    if (side === 'anarchist') {
        validRegions = Object.keys(gameState.regions).filter(r => {
            const reg = gameState.regions[r];
            return (reg.hidden_cells || 0) >= 1;
        });
        prompt = 'Move cell FROM — click source region';
    } else {
        validRegions = Object.keys(gameState.regions).filter(r => {
            const reg = gameState.regions[r];
            return reg.garrison >= 2;  // must leave at least 1 behind
        });
        prompt = 'Move garrison FROM — click source region';
    }

    if (validRegions.length === 0) {
        showToast('No units to move!');
        moveMode = false;
        return;
    }

    targetMode = {
        card_index: -2,  // sentinel for move mode
        targets_needed: 2,
        valid_regions: validRegions,
        prompt: prompt,
        prompt2: 'Move TO — click adjacent region',
        collected: [],
        two_phase: true,
    };
    render();
}

async function moveUnit(from, to) {
    const res = await fetch('/api/move_unit', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({from_region: from, to_region: to})
    });
    const data = await res.json();
    if (data.error) {
        showToast(data.error, 'error');
        return;
    }
    gameState = data;
    clearModes();
    render();

    animateRegion(to, gameState.side === 'anarchist' ? 'place_cell' : 'add_garrison');
    showToast(`Moved unit from ${from} to ${to}`, 'success');
}

// ─── END TURN ───

async function endTurn() {
    const btn = document.getElementById('end-turn-btn');
    btn.disabled = true;
    btn.textContent = 'AI thinking...';
    btn.classList.add('thinking');

    const prevState = gameState ? JSON.parse(JSON.stringify(gameState)) : null;
    previousRegions = prevState ? prevState.regions : null;

    showTurnBanner('OPPONENT\'S TURN');

    const res = await fetch('/api/end_turn', {method: 'POST'});
    const data = await res.json();
    if (data.error) {
        showToast(data.error, 'error');
        btn.disabled = false;
        btn.textContent = 'End Turn';
        btn.classList.remove('thinking');
        return;
    }
    gameState = data;
    clearModes();

    await sleep(600);

    // Show AI actions one by one in a feed
    const actions = gameState.ai_actions || [];
    if (actions.length > 0) {
        showAIFeed(actions);
        render();
        highlightAIChanges();

        const feedTime = Math.min(actions.length * 500 + 800, 6000);
        await sleep(feedTime);
        hideAIFeed();
    } else {
        render();
        highlightAIChanges();
    }

    // Score change popups
    if (prevState) {
        const aDiff = gameState.anarchist_points - prevState.anarchist_points;
        const gDiff = gameState.govt_points - prevState.govt_points;
        if (aDiff !== 0) floatingText(`${aDiff > 0 ? '+' : ''}${aDiff} Anarchist`, '#ff4444');
        if (gDiff !== 0) floatingText(`${gDiff > 0 ? '+' : ''}${gDiff} Government`, '#4488cc');
    }

    await sleep(300);
    showTurnBanner('YOUR TURN');
    await sleep(800);

    btn.disabled = false;
    btn.textContent = 'End Turn';
    btn.classList.remove('thinking');
}

// ─── CARD CLICK HANDLING ───

async function onCardClick(cardIndex) {
    if (gameState.phase !== 'play') return;
    if (gameState.cards_played >= gameState.max_cards) {
        showToast('Max cards played this turn. End your turn.');
        return;
    }

    const card = gameState.hand[cardIndex];
    if (card.cost > gameState.food) {
        showToast(`Not enough food! Need ${card.cost}, have ${gameState.food}`);
        return;
    }

    // If same card clicked again, deselect
    if (selectedCardIdx === cardIndex) {
        clearModes();
        render();
        return;
    }

    // Clear other modes
    buyMode = false;
    moveMode = false;
    selectedCardIdx = cardIndex;
    const info = await getCardInfo(cardIndex);

    if (info.targets_needed === 0) {
        await playCard(cardIndex, []);
    } else {
        targetMode = {
            card_index: cardIndex,
            targets_needed: info.targets_needed,
            valid_regions: info.valid_regions,
            prompt: info.prompt,
            prompt2: info.prompt2 || info.prompt,
            collected: [],
            two_phase: info.two_phase || false,
        };
        if (info.valid_regions.length === 0) {
            showToast('No valid targets for this card!');
            clearModes();
            render();
            return;
        }
        render();
    }
}

function onRegionClick(regionName) {
    // Placement phase
    if (gameState.phase === 'placement') {
        placeStartingCell(regionName);
        return;
    }

    // Buy mode
    if (buyMode && targetMode) {
        if (!targetMode.valid_regions.includes(regionName)) {
            showToast(`${regionName} is not a valid target`);
            return;
        }
        buyUnit(regionName);
        return;
    }

    // Move mode
    if (moveMode && targetMode) {
        if (!targetMode.valid_regions.includes(regionName)) {
            showToast(`${regionName} is not a valid target`);
            return;
        }
        targetMode.collected.push(regionName);

        if (targetMode.collected.length === 1) {
            // Update valid regions to adjacent regions for second pick
            const neighbors = gameState.regions[regionName].neighbors;
            if (gameState.side === 'anarchist') {
                targetMode.valid_regions = neighbors.filter(r =>
                    !gameState.regions[r].curfew && !gameState.regions[r].martial_law
                );
            } else {
                targetMode.valid_regions = neighbors.filter(r =>
                    gameState.regions[r].garrison < 4
                );
            }
            targetMode.prompt = targetMode.prompt2;
            render();
            return;
        }

        if (targetMode.collected.length >= 2) {
            moveUnit(targetMode.collected[0], targetMode.collected[1]);
        }
        return;
    }

    // Card target selection
    if (targetMode) {
        if (!targetMode.valid_regions.includes(regionName)) {
            showToast(`${regionName} is not a valid target`);
            return;
        }

        targetMode.collected.push(regionName);

        // Two-phase targeting (comrade_network, move_garrisons)
        if (targetMode.two_phase && targetMode.collected.length === 1) {
            const card = gameState.hand[targetMode.card_index];
            if (card.effect === 'comrade_network') {
                targetMode.valid_regions = Object.keys(gameState.regions).filter(r =>
                    r !== regionName && !gameState.regions[r].curfew
                );
            } else if (card.effect === 'move_garrisons') {
                const neighbors = gameState.regions[regionName].neighbors;
                targetMode.valid_regions = neighbors.filter(r =>
                    gameState.regions[r].garrison < 4
                );
            }
            targetMode.prompt = targetMode.prompt2;
            render();
            return;
        }

        if (targetMode.collected.length >= targetMode.targets_needed) {
            playCard(targetMode.card_index, targetMode.collected);
        } else {
            render();
        }
        return;
    }
}

function clearModes() {
    targetMode = null;
    selectedCardIdx = null;
    buyMode = false;
    moveMode = false;
}

function cancelTargetMode() {
    clearModes();
    render();
}

// ─── RENDER ───

function render() {
    if (!gameState) return;
    renderScoreBar();
    renderMap();
    renderHand();
    renderLog();
    renderGameOver();
    renderPlacementPrompt();
    renderTargetPrompt();
}

function renderScoreBar() {
    const s = gameState;
    document.querySelector('.score-value.anarchist').textContent = s.anarchist_points;
    document.querySelector('.score-value.govt').textContent = s.govt_points;

    const foodEl = document.querySelector('.score-food');
    foodEl.textContent = `${s.food} food`;

    document.querySelector('.turn-info').textContent = `Turn ${s.turn}`;
    document.querySelector('.winning-score').textContent = `First to ${s.winning_score}`;

    const commune = document.getElementById('commune-banner');
    if (s.commune_active) {
        commune.classList.add('active');
        commune.textContent = `PARIS COMMUNE ACTIVE (${s.commune_turns_held}/3 turns)`;
    } else {
        commune.classList.remove('active');
    }

    const ww1 = document.getElementById('ww1-banner');
    if (s.ww1_active) {
        ww1.classList.add('active');
    } else {
        ww1.classList.remove('active');
    }
}

function renderMap() {
    const svg = document.getElementById('map-svg');
    const s = gameState;
    const regions = s.regions;

    const W = 800;
    const H = 550;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    const margin = 80;

    function tx(x) { return margin + x * (W - 2 * margin); }
    function ty(y) { return margin + (1 - y) * (H - 2 * margin); }

    let html = '';

    // France outline
    const franceX = [0.45, 0.55, 0.70, 0.82, 0.85, 0.78, 0.65, 0.58, 0.55, 0.48,
                     0.35, 0.22, 0.10, 0.08, 0.12, 0.18, 0.25, 0.35, 0.45];
    const franceY = [0.95, 0.92, 0.85, 0.70, 0.55, 0.40, 0.22, 0.10, 0.08, 0.10,
                     0.12, 0.15, 0.25, 0.40, 0.55, 0.65, 0.72, 0.82, 0.95];
    let francePoints = franceX.map((x, i) => `${tx(x)},${ty(franceY[i])}`).join(' ');
    html += `<polygon class="france-outline" points="${francePoints}"/>`;

    // Connections
    const drawnEdges = new Set();
    for (const [name, r] of Object.entries(regions)) {
        for (const neighbor of r.neighbors) {
            const edge = [name, neighbor].sort().join('-');
            if (!drawnEdges.has(edge)) {
                drawnEdges.add(edge);
                const nr = regions[neighbor];
                html += `<line class="region-connection" x1="${tx(r.x)}" y1="${ty(r.y)}" x2="${tx(nr.x)}" y2="${ty(nr.y)}"/>`;
            }
        }
    }

    // Regions
    const nodeR = Math.min(W, H) * 0.08;

    for (const [name, r] of Object.entries(regions)) {
        const cx = tx(r.x);
        const cy = ty(r.y);

        let groupClass = 'region-group';
        if (s.phase === 'placement') {
            if (!s.placement_used.includes(name)) {
                groupClass += ' valid-target';
            }
        } else if (targetMode && targetMode.valid_regions.includes(name)) {
            groupClass += ' valid-target';
        }
        if (targetMode && targetMode.collected.includes(name)) {
            groupClass += ' selected-target';
        }

        html += `<g class="${groupClass}" data-region="${name}" onclick="onRegionClick('${name}')">`;

        // Unrest ring
        if (r.unrest >= 2 && r.owner === 'govt') {
            const ringR = nodeR + 10;
            html += `<circle class="unrest-ring" cx="${cx}" cy="${cy}" r="${ringR}" stroke-width="${Math.min(r.unrest * 1.5, 8)}"/>`;
        }

        // Main circle
        let circleClass = 'region-circle';
        if (s.commune_active && name === 'Paris' && r.owner === 'anarchist') {
            circleClass += ' commune';
        } else if (r.owner === 'anarchist') {
            circleClass += ' anarchist';
        } else if (r.paralyzed) {
            circleClass += ' paralyzed';
        } else {
            circleClass += ' govt';
        }

        let extraStyle = '';
        if (r.owner === 'govt' && r.unrest >= 4) {
            extraStyle = 'stroke: #ff3300;';
        } else if (r.owner === 'govt' && r.unrest >= 3) {
            extraStyle = 'stroke: #ff6600;';
        }

        html += `<circle class="${circleClass}" cx="${cx}" cy="${cy}" r="${nodeR}" style="${extraStyle}"/>`;

        // Name
        html += `<text class="region-name" x="${cx}" y="${cy - nodeR * 0.35}">${name}</text>`;

        // Icons row
        let iconY = cy + nodeR * 0.05;

        if (r.garrison > 0) {
            const gStartX = cx - (r.garrison * 7) / 2;
            for (let i = 0; i < r.garrison; i++) {
                html += `<text x="${gStartX + i * 7}" y="${iconY}" fill="#6699cc" font-size="10" text-anchor="middle" pointer-events="none">▪</text>`;
            }
            html += `<text class="icon-label" x="${cx}" y="${iconY + 11}" fill="#aaddff">${r.garrison} troops</text>`;
        }

        if (r.revealed_cells > 0) {
            const aY = r.garrison > 0 ? iconY + 22 : iconY;
            const aStartX = cx - (r.revealed_cells * 7) / 2;
            for (let i = 0; i < r.revealed_cells; i++) {
                html += `<text x="${aStartX + i * 7}" y="${aY}" fill="#ff4444" font-size="10" text-anchor="middle" pointer-events="none">★</text>`;
            }
            html += `<text class="icon-label" x="${cx}" y="${aY + 11}" fill="#ff6666">${r.revealed_cells} cells</text>`;
        }

        if (s.side === 'anarchist' && r.hidden_cells !== null && r.hidden_cells > 0) {
            const hY = cy + nodeR * 0.55;
            html += `<text class="region-hidden" x="${cx}" y="${hY}">${r.hidden_cells} sleeper</text>`;
        }

        html += `<text class="region-food" x="${cx - nodeR * 0.6}" y="${cy - nodeR * 0.55}" font-size="9" fill="#ffcc00" text-anchor="middle" pointer-events="none">⬡${r.food}</text>`;

        if (r.unrest > 0) {
            const uColor = r.unrest >= 4 ? '#ff3300' : '#ff6600';
            html += `<circle cx="${cx + nodeR * 0.65}" cy="${cy - nodeR * 0.65}" r="10" fill="${uColor}" opacity="0.9"/>`;
            html += `<text x="${cx + nodeR * 0.65}" y="${cy - nodeR * 0.61}" fill="#fff" font-size="9" font-weight="bold" text-anchor="middle" pointer-events="none">${r.unrest}</text>`;
        }

        let statusY = cy - nodeR - 6;
        const statusEffects = [];
        if (r.paralyzed) statusEffects.push({text: 'PARALYZED', color: '#ffff00'});
        if (r.curfew) statusEffects.push({text: 'CURFEW', color: '#ffa500'});
        if (r.food_halved) statusEffects.push({text: 'SABOTAGED', color: '#ff6600'});
        if (r.protected && s.side === 'anarchist') statusEffects.push({text: 'PROTECTED', color: '#00ff00'});
        if (r.bread_subsidized) statusEffects.push({text: 'SUBSIDIZED', color: '#00ccff'});
        if (r.martial_law) statusEffects.push({text: 'MARTIAL LAW', color: '#ff0000'});

        statusEffects.forEach(eff => {
            html += `<text class="region-status" x="${cx}" y="${statusY}" fill="${eff.color}">${eff.text}</text>`;
            statusY -= 11;
        });

        if (r.frontline) {
            html += `<text class="region-frontline" x="${cx}" y="${cy + nodeR + 14}">⚔ FRONTLINE</text>`;
        }

        html += '</g>';
    }

    svg.innerHTML = html;
}

function renderHand() {
    const handArea = document.getElementById('hand-area');
    const s = gameState;

    if (s.phase === 'placement' || s.phase === 'game_over') {
        handArea.innerHTML = '';
        return;
    }

    let html = `
        <div id="hand-info">
            <span class="cards-label">Your Hand</span>
            <span class="cards-played">${s.cards_played}/${s.max_cards} cards played</span>
            <span class="cards-played" style="color:#ffcc00">${s.food} food</span>
        </div>
    `;

    s.hand.forEach((card, idx) => {
        const disabled = card.cost > s.food || s.cards_played >= s.max_cards;
        const selected = selectedCardIdx === idx;
        const typeClass = card.type === 'attack' ? 'attack-type' : 'influence-type';
        const classes = ['card', typeClass];
        if (disabled) classes.push('disabled');
        if (selected) classes.push('selected');

        html += `
            <div class="${classes.join(' ')}" onclick="onCardClick(${idx})" title="${card.desc}">
                <div class="card-cost">${card.cost}</div>
                <div class="card-hotkey">${idx + 1}</div>
                <div class="card-name">${card.name}</div>
                <div class="card-desc">${card.desc}</div>
                <div class="card-effect">${formatEffect(card.effect, card.value)}</div>
            </div>
        `;
    });

    // Buy button
    const buyLabel = s.side === 'anarchist' ? `Recruit Cell (${s.buy_cost})` : `Deploy Garrison (${s.buy_cost})`;
    const buyDisabled = !s.can_buy ? 'disabled' : '';
    const buyActive = buyMode ? 'active' : '';
    html += `<button id="buy-unit-btn" class="${buyActive}" ${buyDisabled} onclick="toggleBuyMode()">${buyLabel}<span class="hotkey-hint">B</span></button>`;

    // Move button
    const moveLabel = s.side === 'anarchist' ? 'Move Cell' : 'Move Garrison';
    const moveDisabled = !s.can_move ? 'disabled' : '';
    const moveActive = moveMode ? 'active' : '';
    html += `<button id="move-unit-btn" class="${moveActive}" ${moveDisabled} onclick="toggleMoveMode()">${moveLabel}<span class="hotkey-hint">M</span></button>`;

    html += `<button id="end-turn-btn" onclick="endTurn()">End Turn<span class="hotkey-hint">Enter</span></button>`;

    handArea.innerHTML = html;
}

function formatEffect(effect, value) {
    const names = {
        'place_cell': 'Place cell',
        'steal_food': 'Steal food',
        'attack_bonus': 'Attack +' + value,
        'damage_garrison': 'Remove garrison',
        'halve_food': 'Sabotage',
        'paralyze': 'Paralyze region',
        'convert_garrison': 'Convert garrison',
        'remove_frontline': 'Remove frontline',
        'activate_cell': 'Activate cell',
        'free_point': '+1 point',
        'cell_and_point': 'Cell + point',
        'draw_cards': 'Draw ' + value,
        'cell_and_food': 'Cell + food',
        'move_food': '+2 food',
        'food_boost': 'Boost food',
        'protect_cells': 'Protect cells',
        'unrest_boost': '+1 unrest',
        'increase_upkeep': 'Increase upkeep',
        'increase_skim': 'Increase skim',
        'martyrdom': '+' + value + ' pts',
        'block_movement': 'Block movement',
        'insurrection': 'Insurrection!',
        'bread_riot': 'Steal + unrest',
        'comrade_network': 'Move cell',
        'paris_commune': 'Declare Commune!',
        'remove_strongest': 'Assassinate',
        'attack_two_regions': 'Bomb 2 regions',
        'raid_region': 'Raid region',
        'reveal_cells_capped': 'Reveal cells',
        'spy_and_remove': 'Spy & remove',
        'permanent_remove': 'Deport',
        'add_garrison': '+' + value + ' garrison',
        'defense_and_remove': 'Crush & garrison',
        'destroy_all_cells': 'Destroy all cells',
        'block_influence': 'Block influence',
        'reduce_draw': 'Suppress press',
        'recapture': 'Counterattack',
        'reduce_unrest': '-' + value + ' unrest',
        'gain_food': '+' + value + ' food',
        'rural_defense': 'Church support',
        'paris_points': '+' + value + ' pts (Paris)',
        'see_hand': 'See enemy hand',
        'move_garrisons': 'Move garrisons',
        'food_and_garrison': 'Food + garrison',
        'reveal_next_cell': 'Reveal cell',
        'block_placement': 'Curfew',
        'block_solidarity': 'Close borders',
        'execute': 'Execute (+2/-1)',
        'garrison_all': '+1 everywhere',
        'clear_unrest_wide': 'Clear 2 regions',
        'bread_subsidies': 'Bread subsidies',
        'informant': 'Informant',
        'martial_law': 'Martial law',
        'block_attacks': 'Block attacks',
    };
    return names[effect] || effect;
}

function renderLog() {
    const logEl = document.getElementById('log-entries');
    const entries = gameState.log || [];

    let html = '';
    entries.forEach(entry => {
        let cls = 'log-entry';
        if (entry.startsWith('===')) cls += ' separator highlight';
        else if (entry.includes('COMMUNE') || entry.includes('Commune')) cls += ' commune-event';
        else if (entry.includes('ANARCHIST') || entry.includes('Played') && entry.includes('cell')) cls += ' anarchist-action';
        else if (entry.includes('GOVERNMENT') || entry.includes('PATROL')) cls += ' govt-action';
        else if (entry.includes('>>')) cls += ' highlight';
        else if (entry.startsWith('---')) cls += ' separator';

        html += `<div class="${cls}">${escapeHtml(entry)}</div>`;
    });

    logEl.innerHTML = html;
    logEl.scrollTop = logEl.scrollHeight;
}

function renderGameOver() {
    const overlay = document.getElementById('game-over-overlay');
    if (!gameState.winner) {
        overlay.classList.remove('active');
        return;
    }

    const s = gameState;
    const playerWins = s.winner === s.side;
    const title = playerWins ? 'YOU WIN!' : 'YOU LOSE!';

    overlay.innerHTML = `
        <h1 class="${playerWins ? 'win' : 'lose'}">${title}</h1>
        <div class="final-score">
            Anarchist ${s.anarchist_points} pts vs Government ${s.govt_points} pts
        </div>
        <div class="stats-grid">
            <span class="label">Winner:</span><span>${s.winner === 'anarchist' ? 'Anarchist' : 'Government'}</span>
            <span class="label">Turns played:</span><span>${s.turn}</span>
            <span class="label">Cells placed:</span><span>${s.stats.cells_placed}</span>
            <span class="label">Cells destroyed:</span><span>${s.stats.cells_destroyed}</span>
            <span class="label">Food stolen:</span><span>${s.stats.anarchist_food_stolen}</span>
            <span class="label">Raids found:</span><span>${s.stats.raids_found}</span>
            <span class="label">Raids empty:</span><span>${s.stats.raids_empty}</span>
            <span class="label">Paris Commune:</span><span>${s.stats.commune_declared ? 'Yes!' : 'No'}</span>
        </div>
        <button class="play-again-btn" onclick="location.reload()">Play Again</button>
    `;
    overlay.classList.add('active');
}

function renderPlacementPrompt() {
    const el = document.getElementById('placement-prompt');
    if (gameState.phase === 'placement') {
        el.classList.add('active');
        el.innerHTML = `
            Place your starting cells — click a region<br>
            <span class="placement-count">${gameState.placement_remaining} remaining</span>
            ${gameState.placement_used.length > 0 ? '<br><small>Placed in: ' + gameState.placement_used.join(', ') + '</small>' : ''}
        `;
    } else {
        el.classList.remove('active');
    }
}

function renderTargetPrompt() {
    const el = document.getElementById('target-prompt');
    if (targetMode) {
        const remaining = targetMode.targets_needed - targetMode.collected.length;
        let text = targetMode.prompt;
        if (targetMode.collected.length > 0) {
            text += ` (selected: ${targetMode.collected.join(', ')})`;
        }
        if (remaining > 1) {
            text += ` — ${remaining} more needed`;
        }
        el.innerHTML = `${text} <button class="cancel-btn" onclick="cancelTargetMode()">Cancel</button>`;
        el.classList.add('active');
    } else {
        el.classList.remove('active');
    }
}

// ─── UTILITIES & ANIMATIONS ───

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

function highlightAIChanges() {
    if (!previousRegions || !gameState) return;
    for (const name of Object.keys(gameState.regions)) {
        const prev = previousRegions[name];
        const curr = gameState.regions[name];
        if (!prev) continue;

        const ownerChanged = prev.owner !== curr.owner;
        const garrisonChanged = prev.garrison !== curr.garrison;
        const cellsChanged = prev.revealed_cells !== curr.revealed_cells;
        const unrestChanged = prev.unrest !== curr.unrest;
        const tokenChanged = prev.face_down_token !== curr.face_down_token;

        if (ownerChanged || garrisonChanged || cellsChanged || unrestChanged || tokenChanged) {
            const el = document.querySelector(`[data-region="${name}"]`);
            if (!el) continue;

            if (ownerChanged) {
                el.classList.add('region-captured');
                setTimeout(() => el.classList.remove('region-captured'), 1200);
                const who = curr.owner === 'anarchist' ? 'CAPTURED!' : 'RECAPTURED!';
                const color = curr.owner === 'anarchist' ? '#ff4444' : '#4488cc';
                floatingTextAt(name, who, color);
            } else if (cellsChanged || tokenChanged) {
                el.classList.add('region-cell-change');
                setTimeout(() => el.classList.remove('region-cell-change'), 800);
            } else {
                el.classList.add('ai-changed');
                setTimeout(() => el.classList.remove('ai-changed'), 800);
            }
        }
    }
}

function animateRegion(regionName, effect) {
    const el = document.querySelector(`[data-region="${regionName}"]`);
    if (!el) return;

    const attackEffects = ['attack_bonus', 'damage_garrison', 'insurrection', 'raid_region',
        'destroy_all_cells', 'defense_and_remove', 'recapture', 'artillery', 'martial_law'];
    const cellEffects = ['place_cell', 'activate_cell', 'cell_and_point', 'cell_and_food', 'comrade_network'];
    const unrestEffects = ['unrest_boost', 'bread_riot', 'paralyze'];

    if (attackEffects.includes(effect)) {
        el.classList.add('region-attacked');
        setTimeout(() => el.classList.remove('region-attacked'), 600);
    } else if (cellEffects.includes(effect)) {
        el.classList.add('region-cell-placed');
        setTimeout(() => el.classList.remove('region-cell-placed'), 600);
    } else if (unrestEffects.includes(effect)) {
        el.classList.add('region-unrest-up');
        setTimeout(() => el.classList.remove('region-unrest-up'), 600);
    } else {
        el.classList.add('ai-changed');
        setTimeout(() => el.classList.remove('ai-changed'), 600);
    }
}

function floatingText(text, color) {
    const el = document.createElement('div');
    el.className = 'floating-text';
    el.textContent = text;
    el.style.color = color;
    document.body.appendChild(el);
    requestAnimationFrame(() => el.classList.add('float-up'));
    setTimeout(() => el.remove(), 1500);
}

function floatingTextAt(regionName, text, color) {
    const regionEl = document.querySelector(`[data-region="${regionName}"] .region-circle`);
    if (!regionEl) return floatingText(text, color);

    const rect = regionEl.getBoundingClientRect();
    const el = document.createElement('div');
    el.className = 'floating-text-at';
    el.textContent = text;
    el.style.color = color;
    el.style.left = rect.left + rect.width / 2 + 'px';
    el.style.top = rect.top + 'px';
    document.body.appendChild(el);
    requestAnimationFrame(() => el.classList.add('float-up'));
    setTimeout(() => el.remove(), 1500);
}

function showAIFeed(actions) {
    let feed = document.getElementById('ai-feed');
    if (!feed) {
        feed = document.createElement('div');
        feed.id = 'ai-feed';
        document.body.appendChild(feed);
    }

    const opponent = gameState.side === 'anarchist' ? 'Government' : 'Anarchist';
    let html = `<div class="ai-feed-header">${opponent} plays:</div>`;
    html += `<div class="ai-feed-entries">`;
    actions.forEach((a, i) => {
        html += `<div class="ai-feed-entry ${a.type}" style="animation-delay: ${i * 0.4}s">${formatAIAction(a)}</div>`;
    });
    html += `</div>`;
    feed.innerHTML = html;
    feed.classList.add('active');
}

function hideAIFeed() {
    const feed = document.getElementById('ai-feed');
    if (feed) {
        feed.classList.add('fading');
        setTimeout(() => {
            feed.classList.remove('active', 'fading');
        }, 500);
    }
}

function formatAIAction(action) {
    const icons = {
        card: '🃏', capture: '⚑', raid_success: '🔍', patrol: '👁',
        ww1: '💀', draw: '📄', economy: '💰', cell: '⬟',
        commune: '🔥', miss: '✗', steal: '💸', unrest: '📢',
        major: '⚡', info: '•',
    };
    const icon = icons[action.type] || '•';
    return `<span class="ai-icon">${icon}</span> ${escapeHtml(action.text)}`;
}

function showTurnBanner(text) {
    let banner = document.getElementById('turn-banner');
    if (!banner) {
        banner = document.createElement('div');
        banner.id = 'turn-banner';
        document.body.appendChild(banner);
    }
    banner.textContent = text;
    banner.classList.add('active');
    setTimeout(() => banner.classList.remove('active'), 1200);
}

function showToast(msg, type = 'info') {
    let toast = document.getElementById('toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'toast';
        document.body.appendChild(toast);
    }
    toast.textContent = msg;
    toast.className = `toast-${type}`;
    toast.style.opacity = '1';
    setTimeout(() => { toast.style.opacity = '0'; }, 2200);
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    if (!gameState || gameState.phase !== 'play') return;

    const num = parseInt(e.key);
    if (num >= 1 && num <= 9 && num <= (gameState.hand?.length || 0)) {
        onCardClick(num - 1);
        return;
    }

    if (e.key === 'b' || e.key === 'B') {
        toggleBuyMode();
        return;
    }

    if (e.key === 'm' || e.key === 'M') {
        toggleMoveMode();
        return;
    }

    if (e.key === 'Enter' || e.key === ' ') {
        if (!targetMode) {
            e.preventDefault();
            endTurn();
        }
    }

    if (e.key === 'Escape' && targetMode) {
        cancelTargetMode();
    }
});

window.addEventListener('resize', () => {
    if (gameState) renderMap();
});
