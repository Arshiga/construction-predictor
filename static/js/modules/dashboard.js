// Initialize Dashboard
async function loadDashboard() {
    try {
        const [statsResponse, historyResponse] = await Promise.all([
            fetch(`${API_BASE}/projects/stats`),
            fetch(`${API_BASE}/predictions/history`)
        ]);

        const stats = await statsResponse.json();
        const predictions = await historyResponse.json();

        // Update header stats
        document.getElementById('total-projects-stat').textContent = stats.total_projects || 0;
        document.getElementById('total-predictions-stat').textContent = stats.total_predictions || 0;
        document.getElementById('avg-risk-stat').textContent = Math.round(stats.average_risk_score || 0);

        // Update project type counts
        const distribution = stats.project_type_distribution || {};
        document.getElementById('residential-count').textContent = distribution.residential || 0;
        document.getElementById('commercial-count').textContent = distribution.commercial || 0;
        document.getElementById('industrial-count').textContent = distribution.industrial || 0;
        document.getElementById('infrastructure-count').textContent = distribution.infrastructure || 0;

        // Update recent predictions
        updateRecentPredictions(predictions.slice(0, 5));

        // Initialize charts
        initDashboardCharts(stats, predictions);

    } catch (error) {
        console.error('Error loading dashboard:', error);
    }
}

function updateRecentPredictions(predictions) {
    const container = document.getElementById('recent-predictions-list');

    if (!predictions || predictions.length === 0) {
        container.innerHTML = '<p class="empty-state">No predictions yet. Make your first prediction!</p>';
        return;
    }

    container.innerHTML = predictions.map(pred => `
        <div class="recent-item">
            <div class="info">
                <div class="type">${escapeHtml(pred.input_data?.project_type || 'Unknown')}</div>
                <div class="date">${new Date(pred.created_at).toLocaleDateString()}</div>
            </div>
            <div class="cost">${formatCurrency(pred.predicted_cost)}</div>
        </div>
    `).join('');
}

function initDashboardCharts(stats, predictions) {
    // Destroy existing charts
    Object.values(chartInstances).forEach(chart => chart?.destroy());

    // Project Type Distribution Chart
    const distribution = stats.project_type_distribution || {};
    const typeCtx = document.getElementById('projectTypeChart')?.getContext('2d');
    if (typeCtx) {
        chartInstances.projectType = new Chart(typeCtx, {
            type: 'doughnut',
            data: {
                labels: ['Residential', 'Commercial', 'Industrial', 'Infrastructure'],
                datasets: [{
                    data: [
                        distribution.residential || 0,
                        distribution.commercial || 0,
                        distribution.industrial || 0,
                        distribution.infrastructure || 0
                    ],
                    backgroundColor: ['#4CAF50', '#2196F3', '#FF9800', '#9C27B0'],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }

    // Risk Distribution Chart
    const riskCtx = document.getElementById('riskDistributionChart')?.getContext('2d');
    if (riskCtx && predictions.length > 0) {
        const lowRisk = predictions.filter(p => p.risk_score < 40).length;
        const mediumRisk = predictions.filter(p => p.risk_score >= 40 && p.risk_score < 70).length;
        const highRisk = predictions.filter(p => p.risk_score >= 70).length;

        chartInstances.riskDist = new Chart(riskCtx, {
            type: 'doughnut',
            data: {
                labels: ['Low Risk', 'Medium Risk', 'High Risk'],
                datasets: [{
                    data: [lowRisk, mediumRisk, highRisk],
                    backgroundColor: ['#4CAF50', '#FFC107', '#F44336'],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }

    // Cost Trend Chart
    const trendCtx = document.getElementById('costTrendChart')?.getContext('2d');
    if (trendCtx && predictions.length > 0) {
        const recentPreds = predictions.slice(0, 10).reverse();
        chartInstances.costTrend = new Chart(trendCtx, {
            type: 'line',
            data: {
                labels: recentPreds.map((_, i) => `Prediction ${i + 1}`),
                datasets: [{
                    label: 'Predicted Cost (₹)',
                    data: recentPreds.map(p => p.predicted_cost),
                    borderColor: '#1e3a5f',
                    backgroundColor: 'rgba(30, 58, 95, 0.1)',
                    fill: true,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: value => formatCurrencyShort(value)
                        }
                    }
                }
            }
        });
    }
}


// Analytics
async function loadAnalytics() {
    try {
        const [statsResponse, historyResponse] = await Promise.all([
            fetch(`${API_BASE}/projects/stats`),
            fetch(`${API_BASE}/predictions/history`)
        ]);

        const stats = await statsResponse.json();
        const predictions = await historyResponse.json();

        // Update metrics
        if (predictions.length > 0) {
            const avgCostPerSqft = predictions.reduce((sum, p) => {
                const area = p.input_data?.total_area_sqft || 1;
                return sum + (p.predicted_cost / area);
            }, 0) / predictions.length;

            const avgDelay = predictions.reduce((sum, p) => sum + p.predicted_delay_days, 0) / predictions.length;
            const highRiskCount = predictions.filter(p => p.risk_score >= 70).length;

            document.getElementById('avg-cost-sqft').textContent = formatCurrency(avgCostPerSqft);
            document.getElementById('avg-delay').textContent = `${avgDelay.toFixed(1)} days`;
            document.getElementById('high-risk-count').textContent = highRiskCount;

            const distribution = stats.project_type_distribution || {};
            const mostCommon = Object.entries(distribution).reduce((a, b) => a[1] > b[1] ? a : b, ['', 0]);
            document.getElementById('common-type').textContent = mostCommon[0] ? mostCommon[0].charAt(0).toUpperCase() + mostCommon[0].slice(1) : '-';
        }

        // Initialize analytics charts
        initAnalyticsCharts(stats, predictions);

    } catch (error) {
        console.error('Error loading analytics:', error);
    }
}

function initAnalyticsCharts(stats, predictions) {
    // Cost by Type Chart
    const costByTypeCtx = document.getElementById('costByTypeChart')?.getContext('2d');
    if (costByTypeCtx && predictions.length > 0) {
        if (chartInstances.costByType) chartInstances.costByType.destroy();

        const typeData = {};
        predictions.forEach(p => {
            const type = p.input_data?.project_type || 'unknown';
            if (!typeData[type]) typeData[type] = [];
            typeData[type].push(p.predicted_cost);
        });

        const types = Object.keys(typeData);
        const avgCosts = types.map(t => typeData[t].reduce((a, b) => a + b, 0) / typeData[t].length);

        chartInstances.costByType = new Chart(costByTypeCtx, {
            type: 'bar',
            data: {
                labels: types.map(t => t.charAt(0).toUpperCase() + t.slice(1)),
                datasets: [{
                    label: 'Average Cost',
                    data: avgCosts,
                    backgroundColor: ['#4CAF50', '#2196F3', '#FF9800', '#9C27B0']
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: value => formatCurrencyShort(value)
                        }
                    }
                }
            }
        });
    }

    // Delay Patterns Chart
    const delayCtx = document.getElementById('delayPatternsChart')?.getContext('2d');
    if (delayCtx && predictions.length > 0) {
        if (chartInstances.delayPatterns) chartInstances.delayPatterns.destroy();

        chartInstances.delayPatterns = new Chart(delayCtx, {
            type: 'scatter',
            data: {
                datasets: [{
                    label: 'Delay vs Risk',
                    data: predictions.map(p => ({
                        x: p.risk_score,
                        y: p.predicted_delay_days
                    })),
                    backgroundColor: 'rgba(30, 58, 95, 0.6)'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { title: { display: true, text: 'Risk Score' } },
                    y: { title: { display: true, text: 'Delay (days)' } }
                }
            }
        });
    }

    // Cost Distribution Chart
    const costDistCtx = document.getElementById('costDistributionChart')?.getContext('2d');
    if (costDistCtx && predictions.length > 0) {
        if (chartInstances.costDist) chartInstances.costDist.destroy();

        const costs = predictions.map(p => p.predicted_cost);
        const ranges = ['< 10L', '10-50L', '50L-1Cr', '1-5Cr', '> 5Cr'];
        const rangeCounts = [
            costs.filter(c => c < 1000000).length,
            costs.filter(c => c >= 1000000 && c < 5000000).length,
            costs.filter(c => c >= 5000000 && c < 10000000).length,
            costs.filter(c => c >= 10000000 && c < 50000000).length,
            costs.filter(c => c >= 50000000).length
        ];

        chartInstances.costDist = new Chart(costDistCtx, {
            type: 'bar',
            data: {
                labels: ranges,
                datasets: [{
                    label: 'Number of Projects',
                    data: rangeCounts,
                    backgroundColor: '#1e3a5f'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false
            }
        });
    }

    // Risk Trends Chart
    const riskTrendCtx = document.getElementById('riskTrendsChart')?.getContext('2d');
    if (riskTrendCtx && predictions.length > 0) {
        if (chartInstances.riskTrends) chartInstances.riskTrends.destroy();

        const recentPreds = predictions.slice(0, 20).reverse();
        chartInstances.riskTrends = new Chart(riskTrendCtx, {
            type: 'line',
            data: {
                labels: recentPreds.map((_, i) => i + 1),
                datasets: [{
                    label: 'Risk Score',
                    data: recentPreds.map(p => p.risk_score),
                    borderColor: '#e91e63',
                    backgroundColor: 'rgba(233, 30, 99, 0.1)',
                    fill: true,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, max: 100 }
                }
            }
        });
    }
}

