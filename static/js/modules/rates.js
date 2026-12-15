// =====================================================
// LIVE MATERIAL RATES FUNCTIONALITY
// =====================================================

let currentRatesData = null;
let ratesTrendCharts = {};
let isLoadingRates = false;

// Load rates for selected region - NOW USING LIVE PRICES API
async function loadRatesForRegion(forceRefresh = false) {
    if (isLoadingRates) return;

    const region = document.getElementById('rate-region')?.value || 'west';
    const refreshBtn = document.getElementById('refresh-rates-btn');
    const liveIndicator = document.getElementById('live-indicator');

    // Show loading state
    isLoadingRates = true;
    if (refreshBtn) {
        refreshBtn.disabled = true;
        refreshBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Fetching...';
    }
    if (liveIndicator) {
        liveIndicator.classList.add('loading');
    }

    try {
        // Use live prices API
        const response = await fetch(`${API_BASE}/rates/live?region=${region}&refresh=${forceRefresh}`);
        const data = await response.json();

        if (data.success) {
            currentRatesData = data;
            updateLiveRatesDisplay(data);
            updateLiveMaterialsTable(data);
            updateLaborTableFromLive(data);
            updateLivePriceAlerts();

            // Update live indicator
            if (liveIndicator) {
                liveIndicator.classList.remove('loading');
                liveIndicator.classList.add('live');
                liveIndicator.title = data.is_estimated
                    ? 'Estimated Regional Baseline'
                    : (data.from_cache ? 'Cached market data' : 'Live market data');
            }

            // Update last updated time
            const lastUpdated = document.getElementById('rates-last-updated');
            if (lastUpdated && data.last_updated) {
                const updateTime = new Date(data.last_updated);
                const now = new Date();
                const diffMinutes = Math.round((now - updateTime) / 60000);

                if (diffMinutes < 1) {
                    lastUpdated.textContent = 'Just now';
                } else if (diffMinutes < 60) {
                    lastUpdated.textContent = `${diffMinutes} min ago`;
                } else {
                    lastUpdated.textContent = updateTime.toLocaleTimeString();
                }
            }

            // Initialize trend charts
            initRatesTrendCharts(region);
        } else {
            // Fallback to static rates
            const fallbackResponse = await fetch(`${API_BASE}/rates/summary?region=${region}`);
            const fallbackData = await fallbackResponse.json();
            currentRatesData = fallbackData;
            updateRatesDisplay(fallbackData);
            updateMaterialsTable(fallbackData);
            updateLaborTable(fallbackData);

            if (liveIndicator) {
                liveIndicator.classList.remove('loading', 'live');
            }
        }

    } catch (error) {
        console.error('Error loading live rates:', error);
        // Fallback to static rates
        try {
            const fallbackResponse = await fetch(`${API_BASE}/rates/summary?region=${region}`);
            const fallbackData = await fallbackResponse.json();
            currentRatesData = fallbackData;
            updateRatesDisplay(fallbackData);
            updateMaterialsTable(fallbackData);
            updateLaborTable(fallbackData);
        } catch (e) {
            console.error('Fallback also failed:', e);
        }
    } finally {
        isLoadingRates = false;
        if (refreshBtn) {
            refreshBtn.disabled = false;
            refreshBtn.innerHTML = '<i class="fas fa-sync-alt"></i> Refresh';
        }
    }
}

// Force refresh live prices
function refreshLivePrices() {
    loadRatesForRegion(true);
}

// Update display with live prices data
function updateLiveRatesDisplay(data) {
    // Last updated
    const lastUpdated = document.getElementById('rates-last-updated');
    if (lastUpdated && data.last_updated) {
        const time = new Date(data.last_updated);
        lastUpdated.textContent = time.toLocaleTimeString();
    }

    // Cement
    const cement = data.materials?.cement_opc_43;
    if (cement) {
        document.getElementById('cement-rate').textContent = `Rs. ${cement.price}`;
        updateLiveTrendDisplay('cement-trend', cement.trend, cement.change_percent);
    }

    // Steel
    const steel = data.materials?.steel_tmt_fe500;
    if (steel) {
        document.getElementById('steel-rate').textContent = `Rs. ${steel.price}`;
        updateLiveTrendDisplay('steel-trend', steel.trend, steel.change_percent);
    }

    // Sand
    const sand = data.materials?.river_sand;
    if (sand) {
        document.getElementById('sand-rate').textContent = `Rs. ${sand.price.toLocaleString('en-IN')}`;
        updateLiveTrendDisplay('sand-trend', sand.trend, sand.change_percent);
    }

    // Aggregate
    const aggregate = data.materials?.aggregate_20mm;
    if (aggregate) {
        document.getElementById('aggregate-rate').textContent = `Rs. ${aggregate.price.toLocaleString('en-IN')}`;
        updateLiveTrendDisplay('aggregate-trend', aggregate.trend, aggregate.change_percent);
    }

    // Bricks
    const brick = data.materials?.brick_first_class;
    if (brick) {
        document.getElementById('brick-rate').textContent = `Rs. ${brick.price.toLocaleString('en-IN')}`;
        updateLiveTrendDisplay('brick-trend', brick.trend, brick.change_percent);
    }

    // Mason (from labor data if available)
    const mason = data.labor?.mason;
    if (mason) {
        document.getElementById('mason-rate').textContent = `Rs. ${mason.rate || mason.price}`;
        updateLiveTrendDisplay('mason-trend', mason.trend, mason.change_percent);
    }

    // Update brand rates if available
    if (data.brands) {
        updateBrandRates(data.brands);
    }
}

// Update trend display for live data
function updateLiveTrendDisplay(elementId, trend, changePercent) {
    const element = document.getElementById(elementId);
    if (!element) return;

    let icon, text, className;
    if (trend === 'up') {
        icon = 'fa-arrow-up';
        text = `+${Math.abs(changePercent).toFixed(1)}%`;
        className = 'trend-up';
    } else if (trend === 'down') {
        icon = 'fa-arrow-down';
        text = `${changePercent.toFixed(1)}%`;
        className = 'trend-down';
    } else {
        icon = 'fa-minus';
        text = 'Stable';
        className = 'trend-stable';
    }

    element.innerHTML = `<i class="fas ${icon}"></i> <span>${text}</span>`;
    element.className = `rate-trend ${className}`;
}

// Update brand rates display
function updateBrandRates(brands) {
    // Update cement brand rates in card footer
    if (brands.cement) {
        const cementCard = document.querySelector('.rate-card.cement .brand-rates small');
        if (cementCard) {
            const brandText = Object.entries(brands.cement)
                .filter(([brand]) => brand !== 'Average')
                .slice(0, 3)
                .map(([brand, price]) => `${brand}: Rs.${price}`)
                .join(' | ');
            cementCard.textContent = brandText;
        }
    }

    // Update steel brand rates
    if (brands.steel) {
        const steelCard = document.querySelector('.rate-card.steel .brand-rates small');
        if (steelCard) {
            const brandText = Object.entries(brands.steel)
                .filter(([brand]) => brand !== 'Average')
                .slice(0, 3)
                .map(([brand, price]) => `${brand}: Rs.${price}`)
                .join(' | ');
            steelCard.textContent = brandText;
        }
    }
}

// Update materials table with live data
function updateLiveMaterialsTable(data) {
    const tbody = document.getElementById('materials-tbody');
    if (!tbody) return;

    const showAdminActions = typeof isAdminUser === 'function' && isAdminUser();
    const actionCol = document.getElementById('materials-action-col');
    if (actionCol) actionCol.classList.toggle('hidden', !showAdminActions);

    tbody.innerHTML = '';

    Object.entries(data.materials || {}).forEach(([id, material]) => {
        const trendIcon = material.trend === 'up' ? 'fa-arrow-up trend-up' :
                         material.trend === 'down' ? 'fa-arrow-down trend-down' : 'fa-minus trend-stable';

        const changeClass = material.change_percent > 0 ? 'positive' :
                           material.change_percent < 0 ? 'negative' : '';

        const row = document.createElement('tr');
        row.dataset.category = material.category;
        row.dataset.name = String(material.name || '').toLowerCase();
        row.innerHTML = `
            <td>
                <strong>${escapeHtml(material.name)}</strong>
                <span class="source-badge" title="Source: ${escapeHtml(material.source)}">${escapeHtml(material.source)}</span>
            </td>
            <td><span class="category-badge ${escapeHtml(material.category)}">${escapeHtml(material.category)}</span></td>
            <td>${escapeHtml(material.unit)}</td>
            <td class="rate-value">Rs. ${Number(material.price).toLocaleString('en-IN')}</td>
            <td><i class="fas ${trendIcon}"></i></td>
            <td class="${changeClass}">${material.change_percent > 0 ? '+' : ''}${Number(material.change_percent).toFixed(1)}%</td>
        `;
        if (showAdminActions) {
            const actionTd = document.createElement('td');
            const editBtn = document.createElement('button');
            editBtn.className = 'btn btn-sm btn-secondary';
            editBtn.innerHTML = '<i class="fas fa-edit"></i>';
            editBtn.addEventListener('click', () => openUpdateModal(id, material.name, material.price));
            actionTd.appendChild(editBtn);
            row.appendChild(actionTd);
        }
        tbody.appendChild(row);
    });
}

// Update labor table with live data
function updateLaborTableFromLive(data) {
    // Use static labor rates since live API focuses on materials
    // Fetch static labor rates
    fetch(`${API_BASE}/rates/labor`)
        .then(r => r.json())
        .then(laborData => {
            updateLaborTable({ labor: laborData });
        })
        .catch(() => {});
}

// Update live price alerts
function updateLivePriceAlerts() {
    fetch(`${API_BASE}/rates/live/alerts?threshold=3`)
        .then(r => r.json())
        .then(data => {
            const alertsList = document.getElementById('alerts-list');
            const alertBadge = document.getElementById('rates-alert-badge');
            const alertCount = document.getElementById('alert-count');

            if (!alertsList) return;

            if (data.alerts && data.alerts.length > 0) {
                alertsList.innerHTML = data.alerts.map(alert => `
                    <div class="alert-item ${alert.alert_type}">
                        <div class="alert-icon">
                            <i class="fas ${alert.trend === 'up' ? 'fa-arrow-up' : 'fa-arrow-down'}"></i>
                        </div>
                        <div class="alert-content">
                            <strong>${alert.material_name || alert.material_id}</strong>
                            <span class="${alert.change_percent > 0 ? 'positive' : 'negative'}">
                                ${alert.change_percent > 0 ? '+' : ''}${alert.change_percent.toFixed(1)}%
                            </span>
                        </div>
                        <div class="alert-price">Rs. ${alert.current_price.toLocaleString('en-IN')}</div>
                    </div>
                `).join('');

                if (alertBadge) {
                    alertBadge.classList.remove('hidden');
                    alertBadge.textContent = data.count;
                }
                if (alertCount) {
                    alertCount.textContent = data.count;
                }
            } else {
                alertsList.innerHTML = '<div class="no-alerts">No significant price changes</div>';
                if (alertBadge) alertBadge.classList.add('hidden');
                if (alertCount) alertCount.textContent = '0';
            }
        })
        .catch(error => {
            console.error('Error loading price alerts:', error);
        });
}

// Update key rates display cards
function updateRatesDisplay(data) {
    // Last updated
    document.getElementById('rates-last-updated').textContent = data.last_updated || 'Today';

    // Cement
    const cement = data.materials?.cement_opc_43;
    if (cement) {
        document.getElementById('cement-rate').textContent = `Rs. ${cement.rate}`;
        updateTrendDisplay('cement-trend', cement.trend, cement.change_percent);
    }

    // Steel
    const steel = data.materials?.steel_tmt_fe500;
    if (steel) {
        document.getElementById('steel-rate').textContent = `Rs. ${steel.rate}`;
        updateTrendDisplay('steel-trend', steel.trend, steel.change_percent);
    }

    // Sand
    const sand = data.materials?.river_sand;
    if (sand) {
        document.getElementById('sand-rate').textContent = `Rs. ${sand.rate.toLocaleString('en-IN')}`;
        updateTrendDisplay('sand-trend', sand.trend, sand.change_percent);
    }

    // Aggregate
    const aggregate = data.materials?.aggregate_20mm;
    if (aggregate) {
        document.getElementById('aggregate-rate').textContent = `Rs. ${aggregate.rate.toLocaleString('en-IN')}`;
        updateTrendDisplay('aggregate-trend', aggregate.trend, aggregate.change_percent);
    }

    // Bricks
    const brick = data.materials?.brick_first_class;
    if (brick) {
        document.getElementById('brick-rate').textContent = `Rs. ${brick.rate.toLocaleString('en-IN')}`;
        updateTrendDisplay('brick-trend', brick.trend, brick.change_percent);
    }

    // Mason
    const mason = data.labor?.mason;
    if (mason) {
        document.getElementById('mason-rate').textContent = `Rs. ${mason.rate}`;
        updateTrendDisplay('mason-trend', mason.trend, mason.change_percent);
    }
}

// Update trend display
function updateTrendDisplay(elementId, trend, changePercent) {
    const element = document.getElementById(elementId);
    if (!element) return;

    let icon, text, className;
    if (trend === 'up') {
        icon = 'fa-arrow-up';
        text = `+${Math.abs(changePercent)}% this month`;
        className = 'trend-up';
    } else if (trend === 'down') {
        icon = 'fa-arrow-down';
        text = `${changePercent}% this month`;
        className = 'trend-down';
    } else {
        icon = 'fa-minus';
        text = 'Stable';
        className = 'trend-stable';
    }

    element.innerHTML = `<i class="fas ${icon}"></i> <span>${text}</span>`;
    element.className = `rate-trend ${className}`;
}

// Update materials table
function updateMaterialsTable(data) {
    const tbody = document.getElementById('materials-tbody');
    if (!tbody) return;

    const showAdminActions = typeof isAdminUser === 'function' && isAdminUser();
    const actionCol = document.getElementById('materials-action-col');
    if (actionCol) actionCol.classList.toggle('hidden', !showAdminActions);

    tbody.innerHTML = '';

    Object.entries(data.materials || {}).forEach(([id, material]) => {
        const trendIcon = material.trend === 'up' ? 'fa-arrow-up trend-up' :
                         material.trend === 'down' ? 'fa-arrow-down trend-down' : 'fa-minus trend-stable';

        const row = document.createElement('tr');
        row.dataset.category = material.category;
        row.dataset.name = String(material.name || '').toLowerCase();
        row.innerHTML = `
            <td><strong>${escapeHtml(material.name)}</strong></td>
            <td><span class="category-badge ${escapeHtml(material.category)}">${escapeHtml(material.category)}</span></td>
            <td>${escapeHtml(material.unit)}</td>
            <td class="rate-value">Rs. ${Number(material.rate).toLocaleString('en-IN')}</td>
            <td><i class="fas ${trendIcon}"></i></td>
            <td class="${material.change_percent > 0 ? 'positive' : material.change_percent < 0 ? 'negative' : ''}">${material.change_percent > 0 ? '+' : ''}${Number(material.change_percent)}%</td>
        `;
        if (showAdminActions) {
            const actionTd = document.createElement('td');
            const editBtn = document.createElement('button');
            editBtn.className = 'btn btn-sm btn-secondary';
            editBtn.innerHTML = '<i class="fas fa-edit"></i>';
            editBtn.addEventListener('click', () => openUpdateModal(id, material.name, material.rate));
            actionTd.appendChild(editBtn);
            row.appendChild(actionTd);
        }
        tbody.appendChild(row);
    });
}

// Update labor table
function updateLaborTable(data) {
    const tbody = document.getElementById('labor-tbody');
    if (!tbody) return;

    tbody.innerHTML = '';

    const skillLevels = {
        'unskilled': 'Unskilled',
        'helper': 'Semi-skilled',
        'mason': 'Skilled',
        'carpenter': 'Skilled',
        'plumber': 'Skilled',
        'electrician': 'Skilled',
        'bar_bender': 'Skilled',
        'painter': 'Skilled',
        'welder': 'Highly Skilled'
    };

    Object.entries(data.labor || {}).forEach(([id, labor]) => {
        const trendIcon = labor.trend === 'up' ? 'fa-arrow-up trend-up' :
                         labor.trend === 'down' ? 'fa-arrow-down trend-down' : 'fa-minus trend-stable';

        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${labor.name}</strong></td>
            <td>${skillLevels[id] || 'Skilled'}</td>
            <td class="rate-value">Rs. ${labor.rate}/day</td>
            <td><i class="fas ${trendIcon}"></i></td>
            <td class="${labor.change_percent > 0 ? 'positive' : labor.change_percent < 0 ? 'negative' : ''}">${labor.change_percent > 0 ? '+' : ''}${labor.change_percent}%</td>
        `;
        tbody.appendChild(row);
    });
}

// Load price alerts
async function loadPriceAlerts() {
    try {
        const response = await fetch(`${API_BASE}/rates/alerts`);
        const alerts = await response.json();

        const alertsList = document.getElementById('alerts-list');
        const alertCount = document.getElementById('alert-count');
        const alertBadge = document.getElementById('rates-alert-badge');

        const unreadAlerts = alerts.filter(a => !a.read);
        alertCount.textContent = unreadAlerts.length;

        if (unreadAlerts.length > 0) {
            alertBadge?.classList.remove('hidden');
            alertBadge.textContent = unreadAlerts.length;
        } else {
            alertBadge?.classList.add('hidden');
        }

        if (alerts.length === 0) {
            alertsList.innerHTML = '<div class="no-alerts"><i class="fas fa-check-circle"></i> No price alerts at this time</div>';
            return;
        }

        const showAdminActions = typeof isAdminUser === 'function' && isAdminUser();
        alertsList.innerHTML = alerts.slice(0, 5).map(alert => `
            <div class="alert-item ${alert.read ? 'read' : 'unread'} ${escapeHtml(alert.type)}">
                <div class="alert-icon">
                    <i class="fas ${alert.type === 'price_increase' ? 'fa-arrow-up' : 'fa-arrow-down'}"></i>
                </div>
                <div class="alert-content">
                    <div class="alert-title">${escapeHtml(String(alert.material_id || '').replace(/_/g, ' ').toUpperCase())}</div>
                    <div class="alert-message">
                        ${alert.type === 'price_increase' ? 'Price increased' : 'Price decreased'} by
                        <strong>${Number(alert.change_percent)}%</strong>
                        (Rs.${Number(alert.old_rate)} → Rs.${Number(alert.new_rate)})
                    </div>
                    <div class="alert-date">${escapeHtml(alert.date)}</div>
                </div>
                ${showAdminActions && !alert.read ? `<button class="mark-read-btn" onclick="markAlertRead('${escapeHtml(alert.id)}')"><i class="fas fa-check"></i></button>` : ''}
            </div>
        `).join('');

    } catch (error) {
        console.error('Error loading alerts:', error);
    }
}

// Mark alert as read
async function markAlertRead(alertId) {
    try {
        const res = await fetch(`${API_BASE}/rates/alerts/${alertId}/read`, { method: 'POST' });
        if (res.status === 401) {
            alert('Admin login required to dismiss price alerts.');
            return;
        }
        loadPriceAlerts();
    } catch (error) {
        console.error('Error marking alert read:', error);
    }
}

// Filter materials table
function filterMaterialsTable() {
    const category = document.getElementById('material-category-filter')?.value || 'all';
    const search = document.getElementById('material-search')?.value.toLowerCase() || '';

    const rows = document.querySelectorAll('#materials-tbody tr');
    rows.forEach(row => {
        const rowCategory = row.dataset.category;
        const rowName = row.dataset.name;

        const categoryMatch = category === 'all' || rowCategory === category;
        const searchMatch = !search || rowName.includes(search);

        row.style.display = categoryMatch && searchMatch ? '' : 'none';
    });
}

// Initialize trend charts
async function initRatesTrendCharts(region) {
    // Cement trend chart
    const cementCtx = document.getElementById('cementTrendChart')?.getContext('2d');
    if (cementCtx) {
        try {
            const response = await fetch(`${API_BASE}/rates/materials/cement_opc_43?region=${region}`);
            const data = await response.json();

            if (ratesTrendCharts.cement) ratesTrendCharts.cement.destroy();

            const history = data.history || [];
            ratesTrendCharts.cement = new Chart(cementCtx, {
                type: 'line',
                data: {
                    labels: history.map(h => h.date.substring(5)),
                    datasets: [{
                        label: 'Cement Price (Rs/bag)',
                        data: history.map(h => h.rate),
                        borderColor: '#FF6384',
                        backgroundColor: 'rgba(255, 99, 132, 0.1)',
                        fill: true,
                        tension: 0.4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: false } }
                }
            });
        } catch (error) {
            console.error('Error loading cement trend:', error);
        }
    }

    // Steel trend chart
    const steelCtx = document.getElementById('steelTrendChart')?.getContext('2d');
    if (steelCtx) {
        try {
            const response = await fetch(`${API_BASE}/rates/materials/steel_tmt_fe500?region=${region}`);
            const data = await response.json();

            if (ratesTrendCharts.steel) ratesTrendCharts.steel.destroy();

            const history = data.history || [];
            ratesTrendCharts.steel = new Chart(steelCtx, {
                type: 'line',
                data: {
                    labels: history.map(h => h.date.substring(5)),
                    datasets: [{
                        label: 'Steel Price (Rs/kg)',
                        data: history.map(h => h.rate),
                        borderColor: '#36A2EB',
                        backgroundColor: 'rgba(54, 162, 235, 0.1)',
                        fill: true,
                        tension: 0.4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: false } }
                }
            });
        } catch (error) {
            console.error('Error loading steel trend:', error);
        }
    }
}

// Update rate modal
let currentUpdateMaterial = null;

function openUpdateModal(materialId, materialName, currentRate) {
    currentUpdateMaterial = materialId;
    document.getElementById('update-material-name').textContent = materialName;
    document.getElementById('update-current-rate').textContent = `Rs. ${currentRate}`;
    document.getElementById('new-rate').value = currentRate;
    document.getElementById('update-rate-modal').classList.remove('hidden');
}

function closeUpdateModal() {
    document.getElementById('update-rate-modal').classList.add('hidden');
    currentUpdateMaterial = null;
}

async function saveNewRate() {
    if (!currentUpdateMaterial) return;

    const newRate = parseFloat(document.getElementById('new-rate').value);
    if (isNaN(newRate) || newRate <= 0) {
        alert('Please enter a valid rate');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/rates/materials/${currentUpdateMaterial}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ rate: newRate })
        });

        if (response.status === 401) {
            alert('Admin login required to modify material rates. Please sign in at /admin/login.');
            return;
        }

        const result = await response.json();

        if (result.success) {
            closeUpdateModal();
            loadRatesForRegion();

            if (result.alert) {
                alert(`Price Alert: Rate changed by ${result.alert.change_percent}%`);
            }
        } else {
            alert(result.error || 'Failed to update rate');
        }
    } catch (error) {
        console.error('Error updating rate:', error);
        alert('Failed to update rate');
    }
}

// =====================================================
// CROWDSOURCED PRICE REPORTING
// =====================================================

function openReportPriceModal() {
    const modal = document.getElementById('report-price-modal');
    if (modal) {
        modal.style.display = 'flex';
        document.getElementById('report-price-form').style.display = 'block';
        document.getElementById('rp-success-msg').style.display = 'none';
        document.getElementById('report-price-form').reset();
    }
}

function closeReportPriceModal() {
    const modal = document.getElementById('report-price-modal');
    if (modal) {
        modal.style.display = 'none';
    }
}

async function submitPriceReport(event) {
    event.preventDefault();
    const btn = document.getElementById('rp-submit-btn');
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';

    const data = {
        material_category: document.getElementById('rp-category').value,
        material_name: document.getElementById('rp-name').value,
        price: parseFloat(document.getElementById('rp-price').value),
        city: document.getElementById('rp-city').value,
        brand: document.getElementById('rp-brand').value,
        reporter_type: document.getElementById('rp-reporter-type').value,
        reporter_name: document.getElementById('rp-reporter-name').value,
        notes: document.getElementById('rp-notes').value,
    };

    try {
        const response = await fetch(`${API_BASE}/rates/crowdsourced/report`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        const result = await response.json();

        if (result.success) {
            document.getElementById('report-price-form').style.display = 'none';
            document.getElementById('rp-success-msg').style.display = 'block';
            loadCrowdsourcedPrices();
        } else {
            alert('Error: ' + (result.error || 'Failed to submit'));
        }
    } catch (error) {
        alert('Network error. Please try again.');
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Price Report';
    }
}

async function loadCrowdsourcedPrices() {
    try {
        const [pricesRes, recentRes, statsRes] = await Promise.all([
            fetch(`${API_BASE}/rates/crowdsourced/prices`),
            fetch(`${API_BASE}/rates/crowdsourced/recent?limit=10`),
            fetch(`${API_BASE}/rates/crowdsourced/stats`)
        ]);

        const pricesData = await pricesRes.json();
        const recentData = await recentRes.json();
        const statsData = await statsRes.json();

        // Update total reports badge
        const totalBadge = document.getElementById('crowd-total-reports');
        if (totalBadge && statsData.success) {
            totalBadge.textContent = `${statsData.total_reports} reports | ${statsData.cities_covered} cities`;
        }

        // Update prices grid
        const grid = document.getElementById('crowdsourced-prices-grid');
        if (grid && pricesData.success && pricesData.materials.length > 0) {
            grid.innerHTML = pricesData.materials.map(m => `
                <div style="background:white; border-radius:10px; padding:14px; border:1px solid #e0e0e0; box-shadow:0 2px 4px rgba(0,0,0,0.05);">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                        <strong style="color:#333; text-transform:capitalize;">${escapeHtml(m.material_category)}</strong>
                        <span style="font-size:12px; background:#e8f5e9; color:#2e7d32; padding:2px 8px; border-radius:10px;">${Number(m.report_count)} reports</span>
                    </div>
                    <div style="font-size:22px; font-weight:700; color:#155724;">Rs. ${Number(m.avg_price).toLocaleString()}</div>
                    <div style="font-size:12px; color:#888; margin-top:2px;">${escapeHtml(m.unit)}</div>
                    <div style="font-size:12px; color:#666; margin-top:6px;">
                        Range: Rs.${Number(m.min_price).toLocaleString()} - Rs.${Number(m.max_price).toLocaleString()}
                    </div>
                    <div style="font-size:11px; color:#999; margin-top:4px;">
                        Cities: ${m.cities_covered.slice(0, 3).map(escapeHtml).join(', ')}${m.cities_covered.length > 3 ? '...' : ''}
                    </div>
                </div>
            `).join('');
        } else if (grid) {
            grid.innerHTML = '<div style="text-align:center; padding:20px; color:#666; grid-column:1/-1;"><i class="fas fa-info-circle"></i> No community reports yet. Be the first to report local prices!</div>';
        }

        // Update recent reports
        const recentList = document.getElementById('recent-reports-list');
        if (recentList && recentData.success && recentData.reports.length > 0) {
            recentList.innerHTML = recentData.reports.map(r => {
                const date = new Date(r.created_at);
                const timeAgo = getTimeAgo(date);
                return `
                    <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 12px; border-bottom:1px solid #eee; font-size:13px;">
                        <div>
                            <strong>${escapeHtml(r.material_name)}</strong>
                            <span style="color:#666;"> - ${escapeHtml(r.city)}</span>
                            ${r.brand ? `<span style="color:#999;"> (${escapeHtml(r.brand)})</span>` : ''}
                        </div>
                        <div style="text-align:right;">
                            <strong style="color:#155724;">Rs. ${Number(r.price).toLocaleString()}</strong>
                            <div style="font-size:11px; color:#999;">${escapeHtml(timeAgo)}</div>
                        </div>
                    </div>
                `;
            }).join('');
        } else if (recentList) {
            recentList.innerHTML = '<div style="text-align:center; padding:16px; color:#999; font-size:13px;">No reports yet</div>';
        }

    } catch (error) {
        console.error('Error loading crowdsourced prices:', error);
    }
}

function getTimeAgo(date) {
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays < 7) return `${diffDays}d ago`;
    return date.toLocaleDateString();
}

