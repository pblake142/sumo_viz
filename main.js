// Main application state
const state = {
    config: null,
    rikishiById: {},
    boutsByDay: {},
    series: [],
    currentDay: 1,
    currentView: 'progress',
    selectedRikishi: null,
    rankFilter: 'all',
    isPlaying: false,
    imageMap: {}
};

// Configuration
const MAX_DAY = 15;
const AVATAR_SIZE = 40;
const margin = { top: 40, right: 40, bottom: 60, left: 60 };

// Initialize the application
async function init() {
    try {
        showLoading(true);
        hideError();
        
        // Load configuration
        state.config = await fetchJson('config.json');
        
        // Update page title
        document.getElementById('basho-name').textContent = state.config.bashoName;
        
        // Load image mappings
        try {
            state.imageMap = await fetchJson('data/rikishiImages.json');
        } catch (e) {
            console.warn('No image map found, using fallback avatars');
            state.imageMap = {};
        }
        
        // Load tournament data
        await loadData();
        
        // Setup event listeners
        setupEventListeners();
        
        // Initial render
        renderVisualization();
        
        showLoading(false);
    } catch (error) {
        console.error('Initialization error:', error);
        showError();
        showLoading(false);
    }
}

// Fetch JSON data
async function fetchJson(url) {
    const response = await fetch(url);
    if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
    }
    return await response.json();
}

// Load tournament data from API
async function loadData() {
    const { apiBaseUrl, currentBashoId, division } = state.config;
    
    // Fetch banzuke (wrestler roster)
    const banzuke = await fetchJson(
        `${apiBaseUrl}/basho/${currentBashoId}/banzuke/${division}`
    );
    
    // Index rikishi by ID
    state.rikishiById = indexRikishi(banzuke);
    
    // Fetch daily torikumi (bouts) for all days
    for (let day = 1; day <= MAX_DAY; day++) {
        try {
            const response = await fetchJson(
                `${apiBaseUrl}/basho/${currentBashoId}/torikumi/${division}/${day}`
            );
            // API returns { torikumi: [...] }, extract the array
            state.boutsByDay[day] = response.torikumi || [];
        } catch (e) {
            console.warn(`No data for day ${day}, tournament may not have started or completed`);
            state.boutsByDay[day] = [];
            // Set current day to the last day with data
            if (day > 1 && state.boutsByDay[day - 1].length > 0) {
                state.currentDay = day - 1;
            }
        }
    }
    
    // Build series data
    state.series = buildRikishiSeries(state.rikishiById, state.boutsByDay);
    
    // Update day slider max to actual tournament progress
    const lastDayWithData = Math.max(1, ...Object.keys(state.boutsByDay)
        .map(d => parseInt(d))
        .filter(d => state.boutsByDay[d].length > 0));
    
    document.getElementById('day-slider').max = lastDayWithData;
    document.getElementById('day-slider').value = lastDayWithData;
    state.currentDay = lastDayWithData;
    document.getElementById('day-value').textContent = state.currentDay;
}

// Index rikishi from banzuke
function indexRikishi(banzuke) {
    const rikishiById = {};
    
    if (banzuke && banzuke.east) {
        banzuke.east.forEach(r => {
            rikishiById[r.rikishiID] = {
                id: r.rikishiID,
                shikona: r.shikonaEn || r.rikishiID,
                rank: r.rank || '',
                heya: r.heya || '',
                side: 'east',
                imageUrl: state.imageMap[r.rikishiID] || null
            };
        });
    }
    
    if (banzuke && banzuke.west) {
        banzuke.west.forEach(r => {
            rikishiById[r.rikishiID] = {
                id: r.rikishiID,
                shikona: r.shikonaEn || r.rikishiID,
                rank: r.rank || '',
                heya: r.heya || '',
                side: 'west',
                imageUrl: state.imageMap[r.rikishiID] || null
            };
        });
    }
    
    return rikishiById;
}

// Build rikishi series with daily records
function buildRikishiSeries(rikishiById, boutsByDay) {
    const series = [];
    
    Object.values(rikishiById).forEach(rikishi => {
        const points = [];
        let wins = 0;
        let losses = 0;
        
        for (let day = 1; day <= MAX_DAY; day++) {
            const bouts = boutsByDay[day] || [];
            const bout = bouts.find(b => 
                b.eastId === rikishi.id || b.westId === rikishi.id
            );
            
            let result = '—';
            if (bout) {
                if (bout.winnerId === rikishi.id) {
                    wins++;
                    result = 'W';
                } else {
                    losses++;
                    result = 'L';
                }
            }
            
            points.push({
                rikishiId: rikishi.id,
                day: day,
                wins: wins,
                losses: losses,
                bout: bout,
                result: result
            });
        }
        
        series.push({
            rikishi: rikishi,
            points: points
        });
    });
    
    return series;
}

// Get rank category
function getRankCategory(rank) {
    if (!rank) return 'maegashira';
    const rankUpper = rank.toUpperCase();
    if (rankUpper.startsWith('Y')) return 'yokozuna';
    if (rankUpper.startsWith('O')) return 'ozeki';
    if (rankUpper.startsWith('S')) return 'sekiwake';
    if (rankUpper.startsWith('K')) return 'komusubi';
    return 'maegashira';
}

// Filter series by rank
function getFilteredSeries() {
    if (state.rankFilter === 'all') {
        return state.series;
    }
    
    return state.series.filter(s => {
        const category = getRankCategory(s.rikishi.rank);
        if (state.rankFilter === 'yokozuna') {
            return category === 'yokozuna';
        } else if (state.rankFilter === 'ozeki') {
            return category === 'yokozuna' || category === 'ozeki';
        } else if (state.rankFilter === 'sanyaku') {
            return ['yokozuna', 'ozeki', 'sekiwake', 'komusubi'].includes(category);
        }
        return true;
    });
}

// Setup event listeners
function setupEventListeners() {
    document.getElementById('view-selector').addEventListener('change', (e) => {
        state.currentView = e.target.value;
        renderVisualization();
    });
    
    document.getElementById('day-slider').addEventListener('input', (e) => {
        state.currentDay = parseInt(e.target.value);
        document.getElementById('day-value').textContent = state.currentDay;
        updateAvatars();
    });
    
    document.getElementById('rank-filter').addEventListener('change', (e) => {
        state.rankFilter = e.target.value;
        renderVisualization();
    });
    
    document.getElementById('play-button').addEventListener('click', toggleAnimation);
    
    document.getElementById('retry-button').addEventListener('click', () => {
        init();
    });
}

// Toggle animation
function toggleAnimation() {
    const button = document.getElementById('play-button');
    state.isPlaying = !state.isPlaying;
    
    if (state.isPlaying) {
        button.textContent = '⏸ Pause';
        button.classList.add('playing');
        playAnimation();
    } else {
        button.textContent = '▶ Play Animation';
        button.classList.remove('playing');
    }
}

// Play animation
function playAnimation() {
    if (!state.isPlaying) return;
    
    const slider = document.getElementById('day-slider');
    const maxDay = parseInt(slider.max);
    
    if (state.currentDay >= maxDay) {
        state.currentDay = 1;
    } else {
        state.currentDay++;
    }
    
    slider.value = state.currentDay;
    document.getElementById('day-value').textContent = state.currentDay;
    updateAvatars();
    
    if (state.currentDay < maxDay) {
        setTimeout(playAnimation, 800);
    } else {
        toggleAnimation();
    }
}

// Render visualization
function renderVisualization() {
    if (state.currentView === 'progress') {
        renderProgressView();
    } else {
        renderRecordSpaceView();
    }
}

// Render progress view (Day vs Win Percentage from .500)
function renderProgressView() {
    const container = document.getElementById('chart-container');
    const width = container.clientWidth - 40;
    const height = 600;
    
    const svg = d3.select('#chart')
        .attr('width', width)
        .attr('height', height);
    
    svg.selectAll('*').remove();
    
    // Create scales
    const xScale = d3.scaleLinear()
        .domain([1, MAX_DAY])
        .range([margin.left, width - margin.right]);
    
    // Y-axis shows games above/below .500 (range from -15 to +15)
    const yScale = d3.scaleLinear()
        .domain([-MAX_DAY, MAX_DAY])
        .range([height - margin.bottom, margin.top]);
    
    // Add grid lines
    const grid = svg.append('g')
        .attr('class', 'grid');
    
    // Horizontal grid lines
    grid.selectAll('line.horizontal')
        .data(d3.range(-MAX_DAY, MAX_DAY + 1, 3))
        .join('line')
        .attr('class', 'horizontal')
        .attr('x1', margin.left)
        .attr('x2', width - margin.right)
        .attr('y1', d => yScale(d))
        .attr('y2', d => yScale(d));
    
    // Vertical grid lines
    grid.selectAll('line.vertical')
        .data(d3.range(1, MAX_DAY + 1))
        .join('line')
        .attr('class', 'vertical')
        .attr('x1', d => xScale(d))
        .attr('x2', d => xScale(d))
        .attr('y1', margin.top)
        .attr('y2', height - margin.bottom);
    
    // Add zero baseline (prominent line)
    svg.append('line')
        .attr('class', 'zero-line')
        .attr('x1', margin.left)
        .attr('x2', width - margin.right)
        .attr('y1', yScale(0))
        .attr('y2', yScale(0))
        .attr('stroke', '#333')
        .attr('stroke-width', 2)
        .attr('stroke-dasharray', '5,5');
    
    // Add axes
    const xAxis = d3.axisBottom(xScale).ticks(MAX_DAY);
    const yAxis = d3.axisLeft(yScale).ticks(10);
    
    svg.append('g')
        .attr('class', 'axis')
        .attr('transform', `translate(0,${height - margin.bottom})`)
        .call(xAxis);
    
    svg.append('g')
        .attr('class', 'axis')
        .attr('transform', `translate(${margin.left},0)`)
        .call(yAxis);
    
    // Add axis labels
    svg.append('text')
        .attr('class', 'axis-label')
        .attr('x', width / 2)
        .attr('y', height - 10)
        .attr('text-anchor', 'middle')
        .style('font-size', '14px')
        .style('fill', '#666')
        .text('Day');
    
    svg.append('text')
        .attr('class', 'axis-label')
        .attr('transform', 'rotate(-90)')
        .attr('x', -height / 2)
        .attr('y', 15)
        .attr('text-anchor', 'middle')
        .style('font-size', '14px')
        .style('fill', '#666')
        .text('Games Above/Below .500');
    
    // Create line generator
    // Calculate games above/below .500: wins - losses
    const line = d3.line()
        .x(d => xScale(d.day))
        .y(d => yScale(d.wins - d.losses));
    
    // Draw lines for each rikishi
    const filteredSeries = getFilteredSeries();
    
    svg.selectAll('.rikishi-line')
        .data(filteredSeries)
        .join('path')
        .attr('class', d => `rikishi-line rank-${getRankCategory(d.rikishi.rank)}`)
        .attr('d', d => line(d.points))
        .attr('data-rikishi-id', d => d.rikishi.id)
        .on('mouseenter', handleLineHover)
        .on('mouseleave', handleLineLeave);
    
    // Store scales for avatar positioning
    state.xScale = xScale;
    state.yScale = yScale;
    
    // Update avatars
    updateAvatars();
}

// Render record space view (Wins vs Losses)
function renderRecordSpaceView() {
    const container = document.getElementById('chart-container');
    const width = container.clientWidth - 40;
    const height = 600;
    
    const svg = d3.select('#chart')
        .attr('width', width)
        .attr('height', height);
    
    svg.selectAll('*').remove();
    
    // Create scales
    const xScale = d3.scaleLinear()
        .domain([0, MAX_DAY])
        .range([margin.left, width - margin.right]);
    
    const yScale = d3.scaleLinear()
        .domain([0, MAX_DAY])
        .range([height - margin.bottom, margin.top]);
    
    // Add grid
    const grid = svg.append('g')
        .attr('class', 'grid');
    
    grid.selectAll('line.horizontal')
        .data(d3.range(0, MAX_DAY + 1))
        .join('line')
        .attr('class', 'horizontal')
        .attr('x1', margin.left)
        .attr('x2', width - margin.right)
        .attr('y1', d => yScale(d))
        .attr('y2', d => yScale(d));
    
    grid.selectAll('line.vertical')
        .data(d3.range(0, MAX_DAY + 1))
        .join('line')
        .attr('class', 'vertical')
        .attr('x1', d => xScale(d))
        .attr('x2', d => xScale(d))
        .attr('y1', margin.top)
        .attr('y2', height - margin.bottom);
    
    // Add axes
    const xAxis = d3.axisBottom(xScale).ticks(MAX_DAY);
    const yAxis = d3.axisLeft(yScale).ticks(MAX_DAY);
    
    svg.append('g')
        .attr('class', 'axis')
        .attr('transform', `translate(0,${height - margin.bottom})`)
        .call(xAxis);
    
    svg.append('g')
        .attr('class', 'axis')
        .attr('transform', `translate(${margin.left},0)`)
        .call(yAxis);
    
    // Add axis labels
    svg.append('text')
        .attr('class', 'axis-label')
        .attr('x', width / 2)
        .attr('y', height - 10)
        .attr('text-anchor', 'middle')
        .style('font-size', '14px')
        .style('fill', '#666')
        .text('Wins');
    
    svg.append('text')
        .attr('class', 'axis-label')
        .attr('transform', 'rotate(-90)')
        .attr('x', -height / 2)
        .attr('y', 15)
        .attr('text-anchor', 'middle')
        .style('font-size', '14px')
        .style('fill', '#666')
        .text('Losses');
    
    // Store scales
    state.xScale = xScale;
    state.yScale = yScale;
    
    // Update avatars
    updateAvatars();
}

// Update avatar positions
function updateAvatars() {
    const container = d3.select('#avatars-container');
    container.selectAll('*').remove();
    
    const filteredSeries = getFilteredSeries();
    
    filteredSeries.forEach(series => {
        const point = series.points[state.currentDay - 1];
        if (!point) return;
        
        let x, y;
        if (state.currentView === 'progress') {
            x = state.xScale(point.day);
            // Position based on games above/below .500
            y = state.yScale(point.wins - point.losses);
        } else {
            x = state.xScale(point.wins);
            y = state.yScale(point.losses);
            
            // Add jitter to avoid overlap
            const jitter = 5;
            x += (Math.random() - 0.5) * jitter;
            y += (Math.random() - 0.5) * jitter;
        }
        
        const avatar = container.append('div')
            .attr('class', 'rikishi-avatar')
            .style('left', `${x - AVATAR_SIZE / 2}px`)
            .style('top', `${y - AVATAR_SIZE / 2}px`)
            .attr('data-rikishi-id', series.rikishi.id)
            .on('click', () => handleAvatarClick(series.rikishi.id))
            .on('mouseenter', function() { handleAvatarHover(series.rikishi.id, this); })
            .on('mouseleave', handleAvatarLeave);
        
        if (series.rikishi.imageUrl) {
            avatar.append('img')
                .attr('src', series.rikishi.imageUrl)
                .attr('alt', series.rikishi.shikona);
        } else {
            // Fallback: show initials
            const initials = series.rikishi.shikona
                .split(' ')
                .map(word => word[0])
                .join('')
                .substring(0, 2)
                .toUpperCase();
            avatar.text(initials);
        }
        
        if (state.selectedRikishi === series.rikishi.id) {
            avatar.classed('selected', true);
        }
    });
}

// Handle line hover
function handleLineHover(event, d) {
    d3.selectAll('.rikishi-line').classed('highlighted', false);
    d3.select(event.currentTarget).classed('highlighted', true);
    
    showTooltip(event, `${d.rikishi.shikona} (${d.rikishi.rank})`);
}

// Handle line leave
function handleLineLeave() {
    d3.selectAll('.rikishi-line').classed('highlighted', false);
    hideTooltip();
}

// Handle avatar hover
function handleAvatarHover(rikishiId, element) {
    const series = state.series.find(s => s.rikishi.id === rikishiId);
    if (!series) return;
    
    const point = series.points[state.currentDay - 1];
    const record = `${point.wins}-${point.losses}`;
    
    showTooltip(
        { clientX: element.offsetLeft + AVATAR_SIZE, clientY: element.offsetTop },
        `${series.rikishi.shikona}\n${series.rikishi.rank}\nRecord: ${record}`
    );
    
    // Highlight line in progress view
    d3.selectAll('.rikishi-line').classed('highlighted', false);
    d3.select(`.rikishi-line[data-rikishi-id="${rikishiId}"]`).classed('highlighted', true);
}

// Handle avatar leave
function handleAvatarLeave() {
    hideTooltip();
    d3.selectAll('.rikishi-line').classed('highlighted', false);
}

// Handle avatar click
function handleAvatarClick(rikishiId) {
    state.selectedRikishi = rikishiId;
    
    // Update avatar selection
    d3.selectAll('.rikishi-avatar').classed('selected', false);
    d3.select(`.rikishi-avatar[data-rikishi-id="${rikishiId}"]`).classed('selected', true);
    
    // Show detail panel
    showDetailPanel(rikishiId);
}

// Show detail panel
function showDetailPanel(rikishiId) {
    const series = state.series.find(s => s.rikishi.id === rikishiId);
    if (!series) return;
    
    const point = series.points[state.currentDay - 1];
    const bout = point.bout;
    
    const detailContent = document.getElementById('detail-content');
    
    let html = `
        <div class="bout-info">
            <h3>${series.rikishi.shikona}</h3>
            <p><strong>Rank:</strong> ${series.rikishi.rank}</p>
            <p><strong>Heya:</strong> ${series.rikishi.heya || 'N/A'}</p>
            <p class="record">Record: ${point.wins}-${point.losses}</p>
        </div>
    `;
    
    if (bout) {
        const opponentId = bout.eastId === rikishiId ? bout.westId : bout.eastId;
        const opponent = state.rikishiById[opponentId];
        const isWin = bout.winnerId === rikishiId;
        const side = bout.eastId === rikishiId ? 'East' : 'West';
        
        html += `
            <div class="bout-detail">
                <h4>Day ${state.currentDay} Bout</h4>
                <p><span class="label">Side:</span> <span class="value">${side}</span></p>
                <p><span class="label">Opponent:</span> <span class="value">${opponent ? opponent.shikona : opponentId}</span></p>
                <p><span class="label">Result:</span> <span class="value ${isWin ? 'result-win' : 'result-loss'}">${isWin ? 'WIN' : 'LOSS'}</span></p>
                <p><span class="label">Kimarite:</span> <span class="value">${bout.kimarite || 'N/A'}</span></p>
                <a href="https://www.sumo.or.jp/EnHonbashoMain/" target="_blank" class="official-link">View Official Results</a>
            </div>
        `;
    } else {
        html += `
            <div class="bout-detail">
                <p style="text-align: center; color: #999;">No bout recorded for Day ${state.currentDay}</p>
            </div>
        `;
    }
    
    detailContent.innerHTML = html;
}

// Show tooltip
function showTooltip(event, text) {
    const tooltip = document.getElementById('tooltip');
    tooltip.textContent = text;
    tooltip.style.left = `${event.clientX + 10}px`;
    tooltip.style.top = `${event.clientY + 10}px`;
    tooltip.classList.add('visible');
}

// Hide tooltip
function hideTooltip() {
    const tooltip = document.getElementById('tooltip');
    tooltip.classList.remove('visible');
}

// Show/hide loading
function showLoading(show) {
    document.getElementById('loading').style.display = show ? 'block' : 'none';
}

// Show/hide error
function showError() {
    document.getElementById('error').style.display = 'block';
}

function hideError() {
    document.getElementById('error').style.display = 'none';
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', init);
