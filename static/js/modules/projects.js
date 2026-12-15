// Projects Management
const newProjectBtn = document.getElementById('new-project-btn');
const newProjectForm = document.getElementById('new-project-form');
const cancelProjectBtn = document.getElementById('cancel-project-btn');
const createProjectForm = document.getElementById('create-project-form');

if (newProjectBtn) {
    newProjectBtn.addEventListener('click', () => {
        newProjectForm.classList.toggle('hidden');
    });
}

if (cancelProjectBtn) {
    cancelProjectBtn.addEventListener('click', () => {
        newProjectForm.classList.add('hidden');
        createProjectForm.reset();
    });
}

if (createProjectForm) {
    createProjectForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        const formData = new FormData(createProjectForm);
        const data = {
            name: formData.get('name'),
            project_type: formData.get('project_type'),
            location: formData.get('location') || 'Unknown',
            total_area_sqft: parseFloat(formData.get('total_area_sqft')),
            num_workers: parseInt(formData.get('num_workers')),
            planned_duration_days: parseInt(formData.get('planned_duration_days'))
        };

        try {
            const response = await fetch(`${API_BASE}/projects`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });

            if (response.status === 401) {
                openAuthModal('login');
                return;
            }
            if (!response.ok) throw new Error('Failed to create project');

            newProjectForm.classList.add('hidden');
            createProjectForm.reset();
            loadProjects();
        } catch (error) {
            console.error('Error:', error);
            alert('Failed to create project. Please try again.');
        }
    });
}

// Load Projects
async function loadProjects() {
    const projectsList = document.getElementById('projects-list');
    try {
        const response = await fetch(`${API_BASE}/projects`);
        if (response.status === 401) {
            projectsList.innerHTML = `
                <div class="empty-state" style="grid-column: 1 / -1;">
                    <p>Sign in or create a free account to save and track your construction projects.</p>
                    <button type="button" class="btn btn-primary" style="margin-top: 12px;" onclick="openAuthModal('login')">
                        <i class="fas fa-user-circle"></i> Sign In / Create Account
                    </button>
                </div>
            `;
            return;
        }
        const projects = await response.json();

        projectsList.innerHTML = '';

        if (projects.length === 0) {
            projectsList.innerHTML = '<p class="empty-state">No projects yet. Create your first project!</p>';
            return;
        }

        projects.forEach(project => {
            projectsList.innerHTML += `
                <div class="project-card">
                    <h3>${escapeHtml(project.name)}</h3>
                    <span class="project-type">${escapeHtml(project.project_type)}</span>
                    <div class="project-details">
                        <span><i class="fas fa-ruler-combined"></i> <strong>Area:</strong> ${Number(project.total_area_sqft).toLocaleString()} sqft</span>
                        <span><i class="fas fa-users"></i> <strong>Workers:</strong> ${Number(project.num_workers)}</span>
                        <span><i class="fas fa-calendar-alt"></i> <strong>Duration:</strong> ${Number(project.planned_duration_days)} days</span>
                        <span><i class="fas fa-map-marker-alt"></i> <strong>Location:</strong> ${escapeHtml(project.location) || 'Not specified'}</span>
                        <span><i class="fas fa-clock"></i> <strong>Created:</strong> ${new Date(project.created_at).toLocaleDateString()}</span>
                    </div>
                    <div class="project-actions">
                        <button class="btn btn-primary btn-sm" onclick="predictForProject(${project.id})">
                            <i class="fas fa-calculator"></i> Predict
                        </button>
                        <button class="btn btn-secondary btn-sm" onclick="deleteProject(${project.id})">
                            <i class="fas fa-trash"></i> Delete
                        </button>
                    </div>
                </div>
            `;
        });
    } catch (error) {
        console.error('Error loading projects:', error);
    }
}

// Predict for existing project
async function predictForProject(projectId) {
    try {
        const response = await fetch(`${API_BASE}/projects/${projectId}`);
        const project = await response.json();

        // Switch to predict tab and fill form
        switchToTab('predict');

        document.getElementById('project_name').value = project.name || '';
        document.getElementById('project_type').value = project.project_type;
        document.getElementById('location').value = project.location || '';
        document.getElementById('total_area_sqft').value = project.total_area_sqft;
        document.getElementById('num_floors').value = project.num_floors || 1;
        document.getElementById('num_workers').value = project.num_workers;
        document.getElementById('planned_duration_days').value = project.planned_duration_days;
        document.getElementById('material_quality').value = project.material_quality || 'standard';
        document.getElementById('complexity_level').value = project.complexity_level || 'medium';
        document.getElementById('weather_risk_zone').value = project.weather_risk_zone || 'moderate';
        document.getElementById('contractor_experience_years').value = project.contractor_experience_years || 5;
        document.getElementById('has_basement').checked = project.has_basement || false;

    } catch (error) {
        console.error('Error:', error);
        alert('Failed to load project data.');
    }
}

// Delete project
async function deleteProject(projectId) {
    if (!confirm('Are you sure you want to delete this project?')) return;

    try {
        const response = await fetch(`${API_BASE}/projects/${projectId}`, {
            method: 'DELETE'
        });

        if (!response.ok) throw new Error('Failed to delete project');

        loadProjects();
    } catch (error) {
        console.error('Error:', error);
        alert('Failed to delete project.');
    }
}

// Load History
async function loadHistory() {
    try {
        const response = await fetch(`${API_BASE}/predictions/history`);
        const predictions = await response.json();

        const tbody = document.getElementById('history-tbody');
        tbody.innerHTML = '';

        if (predictions.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" style="text-align: center;">No predictions yet.</td></tr>';
            return;
        }

        predictions.forEach(pred => {
            const date = new Date(pred.created_at).toLocaleDateString();
            const inputData = pred.input_data || {};
            const costPerSqft = inputData.total_area_sqft ? pred.predicted_cost / inputData.total_area_sqft : 0;

            tbody.innerHTML += `
                <tr>
                    <td>${date}</td>
                    <td><span class="project-type" style="padding: 3px 10px; font-size: 0.8rem;">${escapeHtml(inputData.project_type || 'N/A')}</span></td>
                    <td>${Number(inputData.total_area_sqft || 0).toLocaleString()}</td>
                    <td>${formatCurrency(pred.predicted_cost)}</td>
                    <td>${formatCurrency(costPerSqft)}</td>
                    <td>${Number(pred.predicted_delay_days)} days</td>
                    <td><span style="color: ${pred.risk_score > 70 ? '#f44336' : pred.risk_score > 40 ? '#ff9800' : '#4caf50'}; font-weight: 600;">${Number(pred.risk_score).toFixed(0)}</span></td>
                    <td>
                        <button class="btn btn-sm btn-secondary" onclick="viewPredictionDetails(${Number(pred.id)})">
                            <i class="fas fa-eye"></i>
                        </button>
                    </td>
                </tr>
            `;
        });
    } catch (error) {
        console.error('Error loading history:', error);
    }
}

function viewPredictionDetails(predictionId) {
    // Could open a modal or navigate to details
    alert('Prediction details view coming soon!');
}

// Compare Scenarios
const compareBtnElement = document.getElementById('compare-btn');
if (compareBtnElement) {
    compareBtnElement.addEventListener('click', async () => {
        const scenarioCards = document.querySelectorAll('.scenario-card');
        const scenarios = [];

        scenarioCards.forEach((card, index) => {
            const nameInput = card.querySelector('.scenario-name');
            const data = {
                name: nameInput?.value || `Scenario ${index + 1}`,
                project_type: card.querySelector('[name="project_type"]').value,
                total_area_sqft: parseFloat(card.querySelector('[name="total_area_sqft"]').value),
                num_workers: parseInt(card.querySelector('[name="num_workers"]').value),
                planned_duration_days: parseInt(card.querySelector('[name="planned_duration_days"]').value),
                complexity_level: card.querySelector('[name="complexity_level"]').value,
                material_quality: card.querySelector('[name="material_quality"]').value
            };
            scenarios.push(data);
        });

        try {
            const response = await fetch(`${API_BASE}/predictions/compare`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ scenarios })
            });

            if (!response.ok) throw new Error('Comparison failed');

            const result = await response.json();
            displayComparisonResult(result);
        } catch (error) {
            console.error('Error:', error);
            alert('Failed to compare scenarios. Please try again.');
        }
    });
}

function displayComparisonResult(result) {
    const comparisonResult = document.getElementById('comparison-result');
    comparisonResult.classList.remove('hidden');

    // Summary
    const summary = document.getElementById('comparison-summary');
    summary.innerHTML = `
        <div class="summary-item">
            <div class="label">Lowest Cost</div>
            <div class="value">${result.summary.lowest_cost_scenario}</div>
        </div>
        <div class="summary-item">
            <div class="label">Lowest Delay</div>
            <div class="value">${result.summary.lowest_delay_scenario}</div>
        </div>
        <div class="summary-item">
            <div class="label">Lowest Risk</div>
            <div class="value">${result.summary.lowest_risk_scenario}</div>
        </div>
        <div class="summary-item">
            <div class="label">Cost Range</div>
            <div class="value">${formatCurrencyShort(result.summary.cost_range.min)} - ${formatCurrencyShort(result.summary.cost_range.max)}</div>
        </div>
    `;

    // Comparison Charts
    const costCtx = document.getElementById('comparisonCostChart')?.getContext('2d');
    if (costCtx) {
        if (chartInstances.comparisonCost) chartInstances.comparisonCost.destroy();
        chartInstances.comparisonCost = new Chart(costCtx, {
            type: 'bar',
            data: {
                labels: result.scenarios.map(s => s.scenario_name),
                datasets: [{
                    label: 'Predicted Cost',
                    data: result.scenarios.map(s => s.predicted_cost),
                    backgroundColor: result.scenarios.map((s, i) =>
                        s.predicted_cost === result.summary.cost_range.min ? '#4CAF50' : '#2196F3'
                    )
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: {
                        display: true,
                        text: 'Cost Comparison'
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

    const riskCtx = document.getElementById('comparisonRiskChart')?.getContext('2d');
    if (riskCtx) {
        if (chartInstances.comparisonRisk) chartInstances.comparisonRisk.destroy();
        chartInstances.comparisonRisk = new Chart(riskCtx, {
            type: 'bar',
            data: {
                labels: result.scenarios.map(s => s.scenario_name),
                datasets: [{
                    label: 'Risk Score',
                    data: result.scenarios.map(s => s.risk_score),
                    backgroundColor: result.scenarios.map(s =>
                        s.risk_score < 40 ? '#4CAF50' : s.risk_score < 70 ? '#FFC107' : '#F44336'
                    )
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: {
                        display: true,
                        text: 'Risk Comparison'
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100
                    }
                }
            }
        });
    }

    // Details
    const details = document.getElementById('comparison-details');
    const lowestCost = Math.min(...result.scenarios.map(s => s.predicted_cost));
    const lowestDelay = Math.min(...result.scenarios.map(s => s.predicted_delay_days));
    const lowestRisk = Math.min(...result.scenarios.map(s => s.risk_score));

    details.innerHTML = result.scenarios.map(scenario => {
        const isBestCost = scenario.predicted_cost === lowestCost;
        const isBestDelay = scenario.predicted_delay_days === lowestDelay;
        const isBestRisk = scenario.risk_score === lowestRisk;

        return `
            <div class="scenario-result">
                <h4><i class="fas fa-file-alt"></i> ${scenario.scenario_name}</h4>
                <div class="metric">
                    <span class="label">Predicted Cost</span>
                    <span class="value ${isBestCost ? 'best' : ''}">${formatCurrency(scenario.predicted_cost)} ${isBestCost ? '✓' : ''}</span>
                </div>
                <div class="metric">
                    <span class="label">Predicted Delay</span>
                    <span class="value ${isBestDelay ? 'best' : ''}">${scenario.predicted_delay_days} days ${isBestDelay ? '✓' : ''}</span>
                </div>
                <div class="metric">
                    <span class="label">Delay Probability</span>
                    <span class="value">${(scenario.delay_probability * 100).toFixed(1)}%</span>
                </div>
                <div class="metric">
                    <span class="label">Risk Score</span>
                    <span class="value ${isBestRisk ? 'best' : ''}">${scenario.risk_score.toFixed(0)} ${isBestRisk ? '✓' : ''}</span>
                </div>
            </div>
        `;
    }).join('');

    // AI Recommendation
    const recommendation = document.getElementById('comparison-ai-recommendation');
    const bestOverall = result.scenarios.reduce((best, current) => {
        const bestScore = best.predicted_cost / 1000000 + best.risk_score + best.predicted_delay_days;
        const currentScore = current.predicted_cost / 1000000 + current.risk_score + current.predicted_delay_days;
        return currentScore < bestScore ? current : best;
    });
    recommendation.textContent = `Based on a balanced analysis of cost, risk, and timeline, "${bestOverall.scenario_name}" offers the best overall value proposition. ` +
        `It provides a good balance between project cost (${formatCurrency(bestOverall.predicted_cost)}) and risk management (score: ${bestOverall.risk_score.toFixed(0)}).`;

    comparisonResult.scrollIntoView({ behavior: 'smooth' });
}

// Add Scenario
const addScenarioBtn = document.getElementById('add-scenario-btn');
if (addScenarioBtn) {
    addScenarioBtn.addEventListener('click', () => {
        const container = document.getElementById('scenarios-container');
        const scenarioCount = container.querySelectorAll('.scenario-card').length;

        const newCard = document.createElement('div');
        newCard.className = 'scenario-card';
        newCard.dataset.scenario = scenarioCount;
        newCard.innerHTML = `
            <div class="scenario-header">
                <h3><i class="fas fa-file-alt"></i> Scenario ${scenarioCount + 1}</h3>
                <input type="text" class="scenario-name" placeholder="Name this scenario" value="Scenario ${scenarioCount + 1}">
                <button class="remove-scenario-btn" onclick="removeScenario(${scenarioCount})"><i class="fas fa-times"></i></button>
            </div>
            <div class="form-grid">
                <div class="form-group">
                    <label>Project Type</label>
                    <select name="project_type">
                        <option value="residential">Residential</option>
                        <option value="commercial" selected>Commercial</option>
                        <option value="industrial">Industrial</option>
                        <option value="infrastructure">Infrastructure</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Area (sqft)</label>
                    <input type="number" name="total_area_sqft" value="10000" min="100">
                </div>
                <div class="form-group">
                    <label>Workers</label>
                    <input type="number" name="num_workers" value="20" min="1">
                </div>
                <div class="form-group">
                    <label>Duration (days)</label>
                    <input type="number" name="planned_duration_days" value="180" min="1">
                </div>
                <div class="form-group">
                    <label>Complexity</label>
                    <select name="complexity_level">
                        <option value="low">Low</option>
                        <option value="medium" selected>Medium</option>
                        <option value="high">High</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Material Quality</label>
                    <select name="material_quality">
                        <option value="economy">Economy</option>
                        <option value="standard" selected>Standard</option>
                        <option value="premium">Premium</option>
                    </select>
                </div>
            </div>
        `;

        container.appendChild(newCard);
    });
}

function removeScenario(index) {
    const container = document.getElementById('scenarios-container');
    const cards = container.querySelectorAll('.scenario-card');
    if (cards.length > 2) {
        cards[index]?.remove();
    } else {
        alert('At least 2 scenarios are required for comparison.');
    }
}

function resetScenarios() {
    location.reload();
}


function saveAsProject() {
    if (!window.lastPredictionResult) {
        alert('No prediction data to save.');
        return;
    }
    switchToTab('projects');
    document.getElementById('new-project-btn').click();
}

function exportHistory() {
    alert('Exporting history to CSV...');
    fetch(`${API_BASE}/predictions/history`)
        .then(r => r.json())
        .then(predictions => {
            const csvContent = [
                ['Date', 'Project Type', 'Area', 'Cost', 'Delay', 'Risk Score'],
                ...predictions.map(p => [
                    new Date(p.created_at).toLocaleDateString(),
                    p.input_data?.project_type || 'N/A',
                    p.input_data?.total_area_sqft || 0,
                    p.predicted_cost,
                    p.predicted_delay_days,
                    p.risk_score
                ])
            ].map(row => row.join(',')).join('\n');

            const blob = new Blob([csvContent], { type: 'text/csv' });
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `prediction_history_${new Date().toISOString().split('T')[0]}.csv`;
            a.click();
        });
}

function clearHistory() {
    alert('Clear history feature requires backend implementation.');
}

function exportAllData() {
    exportHistory();
}

function applyHistoryFilters() {
    alert('Filtering feature coming soon!');
}

