// Toggle infrastructure section based on project type
function toggleInfrastructureSection() {
    const projectType = document.getElementById('project_type')?.value;
    const workName = (document.getElementById('work_name')?.value || '').toLowerCase();
    const projectName = (document.getElementById('project_name')?.value || '').toLowerCase();
    const combinedName = workName + ' ' + projectName;

    const infraSection = document.getElementById('infrastructure-section');
    const buildingFeatures = document.getElementById('building-features-section');
    const areaGroup = document.getElementById('total_area_sqft')?.closest('.form-group');

    // Check if it's an infrastructure project
    const isInfra = projectType === 'infrastructure' ||
        ['road', 'highway', 'drain', 'nala', 'culvert', 'bridge', 'pavement', 'street', 'path', 'drainage', 'sewage', 'sewer'].some(kw => combinedName.includes(kw));

    if (isInfra && infraSection) {
        infraSection.style.display = 'block';
        if (buildingFeatures) buildingFeatures.style.display = 'none';
        if (areaGroup) areaGroup.style.display = 'none';

        // Auto-select work type based on keywords
        const workTypeSelect = document.getElementById('work_type');
        if (workTypeSelect) {
            if (['drain', 'nala', 'drainage', 'sewage', 'sewer'].some(kw => combinedName.includes(kw))) {
                workTypeSelect.value = 'drain';
                toggleInfraFields();
            } else if (['culvert', 'bridge'].some(kw => combinedName.includes(kw))) {
                workTypeSelect.value = 'culvert';
                toggleInfraFields();
            }
        }
    } else {
        if (infraSection) infraSection.style.display = 'none';
        if (buildingFeatures) buildingFeatures.style.display = 'block';
        if (areaGroup) areaGroup.style.display = '';
    }
}

// Toggle road/drain specific fields
function toggleInfraFields() {
    const workType = document.getElementById('work_type')?.value;
    const roadFields = document.querySelectorAll('.road-field');
    const drainFields = document.querySelectorAll('.drain-field');

    if (workType === 'drain') {
        drainFields.forEach(f => f.style.display = '');
        document.querySelector('[for="road_length_m"]').textContent = 'Drain Length (meters) *';
        document.querySelector('[for="road_width_m"]').textContent = 'Drain Width (meters) *';
    } else {
        drainFields.forEach(f => f.style.display = 'none');
        document.querySelector('[for="road_length_m"]').textContent = 'Road Length (meters) *';
        document.querySelector('[for="road_width_m"]').textContent = 'Road Width (meters) *';
    }
}

// Add event listeners for infrastructure toggle
document.getElementById('project_type')?.addEventListener('change', toggleInfrastructureSection);
document.getElementById('work_name')?.addEventListener('input', toggleInfrastructureSection);
document.getElementById('project_name')?.addEventListener('input', toggleInfrastructureSection);
document.getElementById('work_type')?.addEventListener('change', toggleInfraFields);

// Estimation type toggle
const estimationTypeRadios = document.querySelectorAll('input[name="estimation_type"]');
estimationTypeRadios.forEach(radio => {
    radio.addEventListener('change', (e) => {
        const btn = document.getElementById('generate-estimate-btn');
        if (e.target.value === 'boq') {
            btn.innerHTML = '<i class="fas fa-file-invoice-dollar"></i> Generate SOR-Based Estimate';
        } else {
            btn.innerHTML = '<i class="fas fa-brain"></i> Get AI/ML Prediction';
        }
    });
});

// Prediction Form Handler
const predictionForm = document.getElementById('prediction-form');
if (predictionForm) {
    predictionForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        const formData = new FormData(predictionForm);

        // Get work name (required for government contractors)
        const workName = formData.get('work_name') || '';
        if (!workName.trim()) {
            alert('Please enter the Work Name / Project Title');
            document.getElementById('work_name').focus();
            return;
        }

        // Get estimation type
        const estimationType = formData.get('estimation_type') || 'boq';

        const data = {
            // Government-specific fields
            work_name: workName,
            tender_number: formData.get('tender_number') || '',
            department: formData.get('department') || '',
            scheme_name: formData.get('scheme_name') || '',
            contractor_class: formData.get('contractor_class') || 'Class_B',
            // Original fields
            project_name: formData.get('project_name') || workName,
            project_type: formData.get('project_type'),
            location: formData.get('location') || 'Unknown',
            total_area_sqft: parseFloat(formData.get('total_area_sqft')) || 1000,
            num_floors: parseInt(formData.get('num_floors')) || 1,
            num_workers: parseInt(formData.get('num_workers')),
            planned_duration_days: parseInt(formData.get('planned_duration_days')),
            material_quality: formData.get('material_quality'),
            complexity_level: formData.get('complexity_level'),
            has_basement: document.getElementById('has_basement')?.checked || false,
            weather_risk_zone: formData.get('weather_risk_zone'),
            contractor_experience_years: parseInt(formData.get('contractor_experience_years')) || 5,
            // Additional fields
            design_type: formData.get('design_type') || 'standard',
            green_building: formData.get('green_building') || 'none',
            soil_type: formData.get('soil_type') || 'normal',
            seismic_zone: formData.get('seismic_zone') || 'zone3',
            site_accessibility: formData.get('site_accessibility') || 'easy',
            permit_status: formData.get('permit_status') || 'pending',
            has_parking: document.getElementById('has_parking')?.checked || false,
            has_elevator: document.getElementById('has_elevator')?.checked || false,
            has_swimming_pool: document.getElementById('has_swimming_pool')?.checked || false,
            has_hvac: document.getElementById('has_hvac')?.checked || false,
            has_fire_system: document.getElementById('has_fire_system')?.checked || false,
            has_smart_systems: document.getElementById('has_smart_systems')?.checked || false,
            requires_demolition: document.getElementById('requires_demolition')?.checked || false,
            // Infrastructure fields - auto-detect from work name if not explicitly set
            work_type: (function() {
                const wt = formData.get('work_type');
                const wn = (workName + ' ' + (formData.get('project_name') || '')).toLowerCase();
                // If infra section is visible, use the dropdown value
                if (document.getElementById('infrastructure-section')?.style.display === 'block') {
                    return wt || 'road';
                }
                // Auto-detect from work name keywords
                if (['drain', 'nala', 'sewage', 'drainage', 'sewer', 'culvert'].some(k => wn.includes(k))) return 'drain';
                if (['road', 'highway', 'street', 'lane', 'path', 'pavement'].some(k => wn.includes(k))) return 'road';
                if (['bridge', 'flyover', 'overpass'].some(k => wn.includes(k))) return 'bridge';
                return 'building';
            })(),
            road_length_m: parseFloat(formData.get('road_length_m')) || 500,
            road_width_m: parseFloat(formData.get('road_width_m')) || 5,
            road_type: formData.get('road_type') || 'bituminous',
            drain_length_m: parseFloat(formData.get('road_length_m')) || 500,
            drain_width_m: parseFloat(formData.get('road_width_m')) || 1,
            drain_depth_m: parseFloat(formData.get('drain_depth_m')) || 0.6,
            drain_type: formData.get('drain_type') || 'open',
            // Contract value for profit calculation
            contract_value: parseFloat(formData.get('contract_value')) || 0,
            bid_type: formData.get('bid_type') || 'at_par',
            bid_percentage: parseFloat(formData.get('bid_percentage')) || 0
        };

        try {
            let apiEndpoint = estimationType === 'boq'
                ? `${API_BASE}/predictions/govt-estimate`
                : `${API_BASE}/predictions/predict`;

            const response = await fetch(apiEndpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });

            if (!response.ok) throw new Error('Estimation failed');

            const result = await response.json();
            // Include government-specific fields in result
            result.work_name = data.work_name;
            result.tender_number = data.tender_number;
            result.department = data.department;
            result.scheme_name = data.scheme_name;
            result.contractor_class = data.contractor_class;
            result.project_name = data.project_name;
            result.project_type = data.project_type;
            result.location = data.location;
            result.total_area_sqft = data.total_area_sqft;
            result.planned_duration_days = data.planned_duration_days;
            result.estimation_type = estimationType;
            // Contract value for profit calculation
            result.contract_value = data.contract_value;
            result.bid_type = data.bid_type;
            result.bid_percentage = data.bid_percentage;

            if (estimationType === 'boq') {
                displayBOQResult(result);
            } else {
                displayPredictionResult(result);
            }
        } catch (error) {
            console.error('Error:', error);
            alert('Failed to get estimate. Please try again.');
        }
    });
}

// Display BOQ Result
function displayBOQResult(result) {
    const resultContainer = document.getElementById('prediction-result');
    resultContainer.classList.remove('hidden');

    // Reset feedback section for new prediction
    resetFeedbackSection();

    // Show BOQ section, hide ML results
    const boqSection = document.getElementById('boq-section');
    const mlResultsGrid = document.getElementById('ml-results-grid');

    boqSection.classList.remove('hidden');
    if (mlResultsGrid) mlResultsGrid.style.display = 'none';

    // Hide ALL ML-specific sections (prevent confusion with BOQ results)
    document.querySelector('.breakdown-section')?.setAttribute('style', 'display:none');
    document.querySelector('.timeline-section')?.setAttribute('style', 'display:none');
    document.querySelector('.risk-factors-section')?.setAttribute('style', 'display:none');
    document.querySelector('.recommendations-section')?.setAttribute('style', 'display:none');
    document.querySelector('.optimization-section')?.setAttribute('style', 'display:none');
    document.getElementById('ai-optimizer-section')?.setAttribute('style', 'display:none');

    // Ensure feedback section stays visible
    document.getElementById('feedback-section')?.removeAttribute('style');

    // Display project header
    const projectHeader = document.getElementById('result-project-name');
    const projectTitle = document.getElementById('result-project-title');
    const projectTypeBadge = document.getElementById('result-project-type-badge');

    const displayName = result.work_name || result.project_name;
    if (displayName) {
        projectHeader.classList.remove('hidden');
        projectTitle.textContent = displayName;
        projectTypeBadge.textContent = result.work_type || result.project_type || 'Project';

        // Add government info
        let govtInfo = '';
        if (result.department) {
            govtInfo += `<span class="govt-badge dept">${escapeHtml(result.department)}</span>`;
        }
        if (result.tender_number) {
            govtInfo += `<span class="govt-badge tender">Tender: ${escapeHtml(result.tender_number)}</span>`;
        }
        if (result.location && result.location !== 'Unknown') {
            govtInfo += `<span class="govt-badge location"><i class="fas fa-map-marker-alt"></i> ${escapeHtml(result.location)}</span>`;
        }

        let govtInfoDiv = document.getElementById('result-govt-info');
        if (!govtInfoDiv && govtInfo) {
            govtInfoDiv = document.createElement('div');
            govtInfoDiv.id = 'result-govt-info';
            govtInfoDiv.className = 'result-govt-info';
            projectHeader.appendChild(govtInfoDiv);
        }
        if (govtInfoDiv) {
            govtInfoDiv.innerHTML = govtInfo;
        }
    }

    // Update factors
    document.getElementById('boq-location-factor').textContent = result.location_factor?.toFixed(2) || '1.00';
    document.getElementById('boq-quality-factor').textContent = result.quality_factor?.toFixed(2) || '1.00';

    // Populate BOQ table
    const tbody = document.getElementById('boq-tbody');
    tbody.innerHTML = '';

    if (result.boq && result.boq.length > 0) {
        result.boq.forEach(item => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>${escapeHtml(item.sno)}</td>
                <td><strong>${escapeHtml(item.item)}</strong></td>
                <td>${escapeHtml(item.description)}</td>
                <td>${escapeHtml(item.unit)}</td>
                <td>${Number(item.quantity).toLocaleString('en-IN')}</td>
                <td>${formatCurrency(item.rate)}</td>
                <td><strong>${formatCurrency(item.amount)}</strong></td>
            `;
            tbody.appendChild(row);
        });
    }

    // Update summary
    document.getElementById('boq-subtotal').textContent = formatCurrency(result.subtotal);
    document.getElementById('boq-profit').textContent = formatCurrency(result.contractor_profit);
    document.getElementById('boq-overhead').textContent = formatCurrency(result.overhead_charges);
    document.getElementById('boq-contingency').textContent = formatCurrency(result.contingency);
    document.getElementById('boq-before-gst').textContent = formatCurrency(result.amount_before_gst);
    document.getElementById('boq-gst-rate').textContent = result.gst_rate || 12;
    document.getElementById('boq-gst').textContent = formatCurrency(result.gst);
    document.getElementById('boq-cess').textContent = formatCurrency(result.labour_cess);
    document.getElementById('boq-grand-total').textContent = formatCurrency(result.grand_total);

    // Cost per unit
    if (result.cost_per_sqft) {
        document.getElementById('cost-per-unit-label').textContent = 'Cost per Sq.Ft.';
        document.getElementById('boq-cost-per-unit').textContent = formatCurrency(result.cost_per_sqft);
    } else if (result.cost_per_km) {
        document.getElementById('cost-per-unit-label').textContent = 'Cost per Km';
        document.getElementById('boq-cost-per-unit').textContent = formatCurrency(result.cost_per_km);
    } else if (result.cost_per_rm) {
        document.getElementById('cost-per-unit-label').textContent = 'Cost per R.M.';
        document.getElementById('boq-cost-per-unit').textContent = formatCurrency(result.cost_per_rm);
    }

    // Store result for export
    window.lastPredictionResult = result;
    window.lastBOQResult = result;

    // Calculate and display profit analysis
    displayProfitAnalysis(result);

    // Scroll to results, then nudge to feedback after a moment
    resultContainer.scrollIntoView({ behavior: 'smooth' });
    setTimeout(() => {
        document.getElementById('feedback-section')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 1500);
}

// Display Profit Analysis for Contractors
function displayProfitAnalysis(result) {
    const profitSection = document.getElementById('profit-analysis-section');
    if (!profitSection) return;

    const contractValue = result.contract_value || 0;
    const constructionCost = result.grand_total || result.predicted_cost || 0;

    // Show/hide section based on contract value
    if (contractValue <= 0) {
        profitSection.style.display = 'block';
        document.getElementById('profit-contract-value').textContent = 'Not Entered';
        document.getElementById('profit-construction-cost').textContent = formatCurrency(constructionCost);
        document.getElementById('profit-amount').textContent = '--';
        document.getElementById('profit-margin-label').textContent = 'Enter contract value above';

        const viabilityIndicator = document.getElementById('viability-indicator');
        viabilityIndicator.className = 'viability-indicator neutral';
        viabilityIndicator.innerHTML = '<i class="fas fa-info-circle"></i> <span id="viability-text">Enter Contract Value above to see your profit/loss analysis</span>';
        document.getElementById('viability-recommendation').textContent = 'The contract value is the amount the government will pay you for this work as per tender/agreement.';

        // Hide breakdown
        document.getElementById('profit-breakdown').style.display = 'none';
        return;
    }

    // Calculate profit
    const profit = contractValue - constructionCost;
    const profitMargin = (profit / contractValue) * 100;
    const isProfit = profit >= 0;

    // Update cards
    document.getElementById('profit-contract-value').textContent = formatCurrency(contractValue);
    document.getElementById('profit-construction-cost').textContent = formatCurrency(constructionCost);
    document.getElementById('profit-amount').textContent = (isProfit ? '+' : '') + formatCurrency(profit);
    document.getElementById('profit-margin-label').textContent = profitMargin.toFixed(1) + '% Margin';

    // Update profit card styling
    const profitAmountCard = document.getElementById('profit-amount-card');
    if (isProfit) {
        profitAmountCard.classList.remove('loss');
    } else {
        profitAmountCard.classList.add('loss');
    }

    // Update viability indicator
    const viabilityIndicator = document.getElementById('viability-indicator');
    const viabilityRecommendation = document.getElementById('viability-recommendation');
    let viabilityClass, viabilityIcon, viabilityText, recommendation;

    if (profitMargin >= 15) {
        viabilityClass = 'profitable';
        viabilityIcon = 'fa-check-circle';
        viabilityText = 'HIGHLY PROFITABLE - Excellent contract to take!';
        recommendation = 'This contract offers excellent profit margins. You can comfortably execute this project with good returns. Consider allocating quality resources to ensure timely completion.';
    } else if (profitMargin >= 8) {
        viabilityClass = 'profitable';
        viabilityIcon = 'fa-thumbs-up';
        viabilityText = 'PROFITABLE - Good contract, proceed with confidence';
        recommendation = 'This contract offers reasonable profit margins. Ensure tight cost control during execution. Monitor material prices and labor efficiency closely.';
    } else if (profitMargin >= 3) {
        viabilityClass = 'marginal';
        viabilityIcon = 'fa-exclamation-triangle';
        viabilityText = 'MARGINAL PROFIT - Proceed with caution';
        recommendation = 'This contract has thin margins. Any cost overrun or delay could eat into profits. Consider negotiating better terms or optimizing your execution plan. Strict project management is essential.';
    } else if (profitMargin >= 0) {
        viabilityClass = 'marginal';
        viabilityIcon = 'fa-exclamation-circle';
        viabilityText = 'BREAK-EVEN - Very risky, reconsider';
        recommendation = 'You are barely breaking even on this contract. Unless there are strategic reasons (future work, relationship building), this contract is risky. Any unexpected cost will result in loss.';
    } else if (profitMargin >= -10) {
        viabilityClass = 'loss';
        viabilityIcon = 'fa-times-circle';
        viabilityText = 'LOSS EXPECTED - Not recommended';
        recommendation = 'This contract will result in a loss based on current estimates. Review your bid calculation. Consider renegotiating terms, reducing scope, or declining the contract unless strategically necessary.';
    } else {
        viabilityClass = 'loss';
        viabilityIcon = 'fa-ban';
        viabilityText = 'SIGNIFICANT LOSS - DO NOT PROCEED';
        recommendation = 'This contract will result in significant financial loss. Either the contract value is too low or the scope is underestimated. Strongly recommend NOT taking this contract or completely renegotiating terms.';
    }

    viabilityIndicator.className = 'viability-indicator ' + viabilityClass;
    viabilityIndicator.innerHTML = `<i class="fas ${viabilityIcon}"></i> <span id="viability-text">${viabilityText}</span>`;
    viabilityRecommendation.textContent = recommendation;

    // Update breakdown table
    document.getElementById('profit-breakdown').style.display = 'block';
    document.getElementById('pb-contract-value').textContent = formatCurrency(contractValue);

    // Calculate breakdown from BOQ result
    const materialLaborCost = result.subtotal || (constructionCost * 0.75);
    const overheadCost = (result.overhead_charges || 0) + (result.contingency || 0) + (result.contractor_profit || 0);
    const gstCost = result.gst || (constructionCost * 0.12);
    const cessCost = result.labour_cess || (constructionCost * 0.01);

    document.getElementById('pb-material-cost').textContent = formatCurrency(materialLaborCost);
    document.getElementById('pb-overhead-cost').textContent = formatCurrency(overheadCost);
    document.getElementById('pb-gst-cost').textContent = formatCurrency(gstCost);
    document.getElementById('pb-cess-cost').textContent = formatCurrency(cessCost);
    document.getElementById('pb-net-profit').textContent = (isProfit ? '+' : '') + formatCurrency(profit);
    document.getElementById('pb-profit-margin').textContent = profitMargin.toFixed(1) + '%';

    // Update profit row styling
    const profitRow = document.getElementById('pb-profit-row');
    if (isProfit) {
        profitRow.classList.remove('loss');
    } else {
        profitRow.classList.add('loss');
    }

    profitSection.style.display = 'block';
}

// Display Prediction Results
function displayPredictionResult(result) {
    const resultContainer = document.getElementById('prediction-result');
    resultContainer.classList.remove('hidden');

    // Reset feedback section for new prediction
    resetFeedbackSection();

    // Show ML sections, hide BOQ section
    const mlResultsGrid = document.getElementById('ml-results-grid');
    if (mlResultsGrid) mlResultsGrid.style.display = '';
    document.getElementById('boq-section')?.classList.add('hidden');
    document.querySelector('.breakdown-section')?.removeAttribute('style');
    document.querySelector('.timeline-section')?.removeAttribute('style');
    document.querySelector('.risk-factors-section')?.removeAttribute('style');
    document.querySelector('.recommendations-section')?.removeAttribute('style');
    document.querySelector('.optimization-section')?.removeAttribute('style');
    document.getElementById('ai-optimizer-section')?.removeAttribute('style');

    // Display work name prominently (for government contractors)
    const projectHeader = document.getElementById('result-project-name');
    const projectTitle = document.getElementById('result-project-title');
    const projectTypeBadge = document.getElementById('result-project-type-badge');

    // Use work_name as the primary title for government contractors
    const displayName = result.work_name || result.project_name;

    if (displayName && displayName.trim()) {
        projectHeader.classList.remove('hidden');
        projectTitle.textContent = displayName;
        projectTypeBadge.textContent = result.project_type || 'Project';

        // Add government details if available
        let govtInfo = '';
        if (result.department) {
            govtInfo += `<span class="govt-badge dept">${result.department}</span>`;
        }
        if (result.tender_number) {
            govtInfo += `<span class="govt-badge tender">Tender: ${result.tender_number}</span>`;
        }
        if (result.location && result.location !== 'Unknown') {
            govtInfo += `<span class="govt-badge location"><i class="fas fa-map-marker-alt"></i> ${result.location}</span>`;
        }

        // Create or update government info display
        let govtInfoDiv = document.getElementById('result-govt-info');
        if (!govtInfoDiv && govtInfo) {
            govtInfoDiv = document.createElement('div');
            govtInfoDiv.id = 'result-govt-info';
            govtInfoDiv.className = 'result-govt-info';
            projectHeader.appendChild(govtInfoDiv);
        }
        if (govtInfoDiv) {
            govtInfoDiv.innerHTML = govtInfo;
        }
    } else {
        projectHeader.classList.add('hidden');
    }

    // Update cost
    document.getElementById('predicted-cost').textContent = formatCurrency(result.predicted_cost);
    document.getElementById('cost-range').textContent =
        `Range: ${formatCurrency(result.cost_lower_bound)} - ${formatCurrency(result.cost_upper_bound)}`;

    // Cost per sqft
    const costPerSqft = result.total_area_sqft ? result.predicted_cost / result.total_area_sqft : 0;
    document.getElementById('cost-per-sqft').textContent = `${formatCurrency(costPerSqft)} per sq ft`;

    // Update delay
    document.getElementById('predicted-delay').textContent = `${result.predicted_delay_days} days`;
    document.getElementById('delay-range').textContent =
        `Range: ${result.delay_lower_bound} - ${result.delay_upper_bound} days`;

    // Completion date
    const plannedDays = result.planned_duration_days || 180;
    const totalDays = plannedDays + result.predicted_delay_days;
    const completionDate = new Date();
    completionDate.setDate(completionDate.getDate() + totalDays);
    document.getElementById('completion-date').textContent =
        `Est. completion: ${completionDate.toLocaleDateString('en-IN', { month: 'short', year: 'numeric' })}`;

    // Update probability
    const probability = (result.delay_probability * 100).toFixed(1);
    document.getElementById('delay-probability').textContent = `${probability}%`;
    document.getElementById('probability-fill').style.width = `${probability}%`;

    // Update risk score
    document.getElementById('risk-score').textContent = result.risk_score.toFixed(0);
    document.getElementById('risk-fill').style.width = `${result.risk_score}%`;

    // Risk label
    let riskLabel = 'Low Risk';
    let riskColor = '#4caf50';
    if (result.risk_score > 70) {
        riskLabel = 'High Risk';
        riskColor = '#f44336';
    } else if (result.risk_score > 40) {
        riskLabel = 'Medium Risk';
        riskColor = '#ff9800';
    }
    document.getElementById('risk-label').textContent = riskLabel;
    document.getElementById('risk-label').style.color = riskColor;

    // Cost Breakdown
    displayCostBreakdown(result.predicted_cost, result.project_type);

    // Timeline
    displayTimeline(result.planned_duration_days || 180, result.predicted_delay_days);

    // Risk factors
    displayRiskFactors(result.risk_factors || []);

    // Recommendations
    const recommendationsList = document.getElementById('recommendations-list');
    recommendationsList.innerHTML = '';
    if (result.recommendations && result.recommendations.length > 0) {
        result.recommendations.forEach(rec => {
            recommendationsList.innerHTML += `<li><i class="fas fa-check-circle"></i> ${escapeHtml(rec)}</li>`;
        });
    }

    // Optimization suggestions
    displayOptimizationSuggestions(result);

    // Store result for export
    window.lastPredictionResult = result;

    // Calculate and display profit analysis (for ML predictions too)
    displayProfitAnalysis(result);

    // Scroll to results, then nudge to feedback after a moment
    resultContainer.scrollIntoView({ behavior: 'smooth' });
    setTimeout(() => {
        document.getElementById('feedback-section')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 1500);
}

function displayCostBreakdown(totalCost, projectType) {
    // Cost breakdown percentages vary by project type
    const breakdowns = {
        residential: { materials: 45, labor: 30, equipment: 10, overhead: 10, contingency: 5 },
        commercial: { materials: 40, labor: 28, equipment: 15, overhead: 12, contingency: 5 },
        industrial: { materials: 50, labor: 22, equipment: 18, overhead: 5, contingency: 5 },
        infrastructure: { materials: 35, labor: 25, equipment: 25, overhead: 10, contingency: 5 }
    };

    const breakdown = breakdowns[projectType] || breakdowns.commercial;

    // Update breakdown values
    const categories = ['materials', 'labor', 'equipment', 'overhead', 'contingency'];
    categories.forEach(cat => {
        const cost = totalCost * (breakdown[cat] / 100);
        document.getElementById(`${cat}-cost`).textContent = formatCurrency(cost);
        document.getElementById(`${cat}-percent`).textContent = `${breakdown[cat]}%`;
    });

    // Create/Update chart
    const ctx = document.getElementById('costBreakdownChart')?.getContext('2d');
    if (ctx) {
        if (chartInstances.costBreakdown) chartInstances.costBreakdown.destroy();

        chartInstances.costBreakdown = new Chart(ctx, {
            type: 'pie',
            data: {
                labels: ['Materials', 'Labor', 'Equipment', 'Overhead', 'Contingency'],
                datasets: [{
                    data: categories.map(cat => breakdown[cat]),
                    backgroundColor: ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF'],
                    borderWidth: 2,
                    borderColor: '#fff'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                }
            }
        });
    }
}

function displayTimeline(plannedDays, delayDays) {
    const timeline = document.getElementById('project-timeline');
    const totalDays = plannedDays + delayDays;

    // Define project phases
    const phases = [
        { name: 'Site Preparation', description: 'Land clearing, leveling, and basic setup', percent: 10 },
        { name: 'Foundation Work', description: 'Excavation, foundation laying, and curing', percent: 15 },
        { name: 'Structure Construction', description: 'Column, beam, and slab construction', percent: 30 },
        { name: 'MEP Installation', description: 'Mechanical, electrical, and plumbing work', percent: 20 },
        { name: 'Finishing Work', description: 'Plastering, painting, and final touches', percent: 20 },
        { name: 'Handover', description: 'Final inspection and project completion', percent: 5 }
    ];

    let cumulativeDays = 0;
    timeline.innerHTML = phases.map((phase, i) => {
        const phaseDays = Math.round(totalDays * (phase.percent / 100));
        cumulativeDays += phaseDays;
        const endDate = new Date();
        endDate.setDate(endDate.getDate() + cumulativeDays);

        return `
            <div class="timeline-item">
                <div class="timeline-content">
                    <h4>${phase.name}</h4>
                    <p>${phase.description}</p>
                    <div class="timeline-duration">
                        <i class="fas fa-calendar"></i> ${phaseDays} days
                        <span style="margin-left: 15px;"><i class="fas fa-flag-checkered"></i> ${endDate.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</span>
                    </div>
                </div>
            </div>
        `;
    }).join('');
}

function displayRiskFactors(riskFactors) {
    const container = document.getElementById('risk-factors-list');

    if (!riskFactors || riskFactors.length === 0) {
        container.innerHTML = '<p class="empty-state">No significant risk factors identified.</p>';
        return;
    }

    container.innerHTML = riskFactors.map(rf => `
        <div class="risk-factor">
            <span class="severity ${escapeHtml(rf.severity)}">${escapeHtml(rf.severity)}</span>
            <div class="details">
                <div class="factor-name">${escapeHtml(rf.factor)}</div>
                <div class="factor-impact">${escapeHtml(rf.impact)}</div>
            </div>
        </div>
    `).join('');

    // Risk factors radar chart
    const ctx = document.getElementById('riskFactorsChart')?.getContext('2d');
    if (ctx && riskFactors.length > 0) {
        if (chartInstances.riskFactors) chartInstances.riskFactors.destroy();

        const severityValues = { high: 3, medium: 2, low: 1 };
        chartInstances.riskFactors = new Chart(ctx, {
            type: 'radar',
            data: {
                labels: riskFactors.slice(0, 6).map(rf => rf.factor.substring(0, 15)),
                datasets: [{
                    label: 'Risk Level',
                    data: riskFactors.slice(0, 6).map(rf => severityValues[rf.severity] || 1),
                    backgroundColor: 'rgba(255, 99, 132, 0.2)',
                    borderColor: 'rgba(255, 99, 132, 1)',
                    borderWidth: 2,
                    pointBackgroundColor: 'rgba(255, 99, 132, 1)'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    r: {
                        beginAtZero: true,
                        max: 3,
                        ticks: {
                            stepSize: 1,
                            display: false
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false
                    }
                }
            }
        });
    }
}

function displayOptimizationSuggestions(result) {
    const container = document.getElementById('optimization-cards');
    const suggestions = [];

    // Generate suggestions based on the result
    if (result.risk_score > 50) {
        suggestions.push({
            title: 'Reduce Risk Score',
            icon: 'fa-shield-alt',
            description: 'Consider hiring more experienced contractors or adding additional oversight.',
            positive: 'Risk -15%',
            negative: 'Cost +5%'
        });
    }

    if (result.predicted_delay_days > 10) {
        suggestions.push({
            title: 'Accelerate Timeline',
            icon: 'fa-rocket',
            description: 'Increasing workforce by 20% could reduce delays significantly.',
            positive: 'Delay -30%',
            negative: 'Cost +8%'
        });
    }

    suggestions.push({
        title: 'Material Optimization',
        icon: 'fa-cubes',
        description: 'Bulk purchasing of materials can reduce costs without affecting quality.',
        positive: 'Cost -5%',
        negative: ''
    });

    suggestions.push({
        title: 'Weather Planning',
        icon: 'fa-cloud-sun',
        description: 'Starting construction in dry season can minimize weather-related delays.',
        positive: 'Delay -20%',
        negative: ''
    });

    container.innerHTML = suggestions.map(s => `
        <div class="optimization-card">
            <h4><i class="fas ${s.icon}"></i> ${s.title}</h4>
            <p>${s.description}</p>
            <div class="optimization-impact">
                ${s.positive ? `<span class="impact-item positive">${s.positive}</span>` : ''}
                ${s.negative ? `<span class="impact-item negative">${s.negative}</span>` : ''}
            </div>
        </div>
    `).join('');
}


// Export Functions
function exportToPDF() {
    if (!window.lastPredictionResult || !window.lastPredictionResult.prediction_id) {
        alert('No prediction data to export. Please make a prediction first.');
        return;
    }

    // Show the branding modal
    const modal = document.getElementById('pdf-branding-modal');
    if (modal) {
        modal.classList.remove('hidden');
    }
}

function closePdfBrandingModal() {
    const modal = document.getElementById('pdf-branding-modal');
    if (modal) {
        modal.classList.add('hidden');
    }
}

function generatePdfReport() {
    if (!window.lastPredictionResult || !window.lastPredictionResult.prediction_id) {
        alert('No prediction data available.');
        closePdfBrandingModal();
        return;
    }

    const predictionId = window.lastPredictionResult.prediction_id;
    const companyName = document.getElementById('pdf-company-name')?.value || '';
    const contactInfo = document.getElementById('pdf-contact-info')?.value || '';

    // Build URL with query parameters
    let url = `${API_BASE}/predictions/${predictionId}/export/pdf`;
    const params = new URLSearchParams();
    if (companyName) params.append('company_name', companyName);
    if (contactInfo) params.append('contact_info', contactInfo);

    if (params.toString()) {
        url += '?' + params.toString();
    }

    // Show loading state
    const generateBtn = document.getElementById('pdf-generate-btn');
    if (generateBtn) {
        generateBtn.disabled = true;
        generateBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';
    }

    // Fetch PDF and trigger download
    fetch(url)
        .then(response => {
            if (!response.ok) {
                throw new Error('Failed to generate PDF');
            }
            return response.blob();
        })
        .then(blob => {
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = downloadUrl;
            a.download = `cost_estimate_report_${predictionId}.pdf`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(downloadUrl);

            // Close modal and reset button
            closePdfBrandingModal();
        })
        .catch(error => {
            console.error('Error generating PDF:', error);
            alert('Failed to generate PDF report. Please try again.');
        })
        .finally(() => {
            // Reset button state
            if (generateBtn) {
                generateBtn.disabled = false;
                generateBtn.innerHTML = '<i class="fas fa-file-pdf"></i> Generate PDF';
            }
        });
}

function exportToExcel() {
    if (!window.lastPredictionResult) {
        alert('No prediction data to export.');
        return;
    }

    const result = window.lastPredictionResult;
    const csvContent = [
        ['Construction Cost Prediction Report'],
        [''],
        ['Project Name', result.project_name || 'N/A'],
        ['Project Type', result.project_type],
        [''],
        ['Predictions'],
        ['Total Cost', result.predicted_cost],
        ['Cost Lower Bound', result.cost_lower_bound],
        ['Cost Upper Bound', result.cost_upper_bound],
        ['Predicted Delay (days)', result.predicted_delay_days],
        ['Delay Probability', result.delay_probability * 100 + '%'],
        ['Risk Score', result.risk_score],
        [''],
        ['Generated on', new Date().toLocaleString()]
    ].map(row => row.join(',')).join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `prediction_${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
}

function printResult() {
    window.print();
}

// AI Cost Optimizer Functions
function runCostOptimizer() {
    if (!window.lastPredictionResult || !window.lastPredictionResult.prediction_id) {
        alert('No prediction data available. Please make a prediction first.');
        return;
    }

    const predictionId = window.lastPredictionResult.prediction_id;

    // Show loading state
    const loadingEl = document.getElementById('optimizer-loading');
    const resultsEl = document.getElementById('optimizer-results');
    const runBtn = document.getElementById('run-optimizer-btn');

    if (loadingEl) loadingEl.classList.remove('hidden');
    if (resultsEl) resultsEl.classList.add('hidden');
    if (runBtn) {
        runBtn.disabled = true;
        runBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Analyzing...';
    }

    // Call the optimizer API
    fetch(`${API_BASE}/predictions/${predictionId}/optimize`)
        .then(response => {
            if (!response.ok) throw new Error('Optimization failed');
            return response.json();
        })
        .then(data => {
            displayOptimizerResults(data);
        })
        .catch(error => {
            console.error('Optimizer error:', error);
            alert('Failed to analyze optimizations. Please try again.');
        })
        .finally(() => {
            if (loadingEl) loadingEl.classList.add('hidden');
            if (runBtn) {
                runBtn.disabled = false;
                runBtn.innerHTML = '<i class="fas fa-bolt"></i> Analyze & Optimize';
            }
        });
}

function displayOptimizerResults(data) {
    const resultsEl = document.getElementById('optimizer-results');
    if (!resultsEl) return;

    // Update summary values
    document.getElementById('optimizer-original-cost').textContent = formatCurrency(data.original_cost);
    document.getElementById('optimizer-optimized-cost').textContent = formatCurrency(data.optimized_cost);
    document.getElementById('optimizer-total-savings').textContent = formatCurrency(data.total_savings);
    document.getElementById('optimizer-savings-percent').textContent = `(${data.total_savings_percent}%)`;

    // Update summary text
    const summaryText = document.getElementById('optimizer-summary-text');
    if (summaryText) {
        summaryText.innerHTML = `<i class="fas fa-info-circle"></i> ${data.summary}`;
    }

    // Display optimization suggestions
    const suggestionsEl = document.getElementById('optimizer-suggestions');
    if (suggestionsEl && data.optimizations) {
        suggestionsEl.innerHTML = data.optimizations.map((opt, index) => `
            <div class="optimization-card" data-id="${opt.id}">
                <div class="opt-header">
                    <label class="opt-checkbox">
                        <input type="checkbox" checked data-savings="${opt.savings_amount}">
                        <span class="checkmark"></span>
                    </label>
                    <div class="opt-category ${opt.category}">
                        <i class="fas ${getCategoryIcon(opt.category)}"></i>
                        ${opt.category.charAt(0).toUpperCase() + opt.category.slice(1)}
                    </div>
                    <div class="opt-impact impact-${opt.impact}">${opt.impact.toUpperCase()}</div>
                </div>
                <div class="opt-content">
                    <h4 class="opt-title">${opt.title}</h4>
                    <p class="opt-description">${opt.description}</p>
                    <div class="opt-trade-off">
                        <i class="fas fa-exclamation-circle"></i>
                        <span>Trade-off: ${opt.trade_off}</span>
                    </div>
                </div>
                <div class="opt-savings">
                    <span class="savings-label">Potential Savings</span>
                    <span class="savings-value">${formatCurrency(opt.savings_amount)}</span>
                    <span class="savings-percent">(${opt.savings_percent}%)</span>
                </div>
            </div>
        `).join('');

        // Add event listeners for checkboxes
        suggestionsEl.querySelectorAll('input[type="checkbox"]').forEach(checkbox => {
            checkbox.addEventListener('change', updateSelectedSavings);
        });
    }

    // Show results
    resultsEl.classList.remove('hidden');

    // Scroll to optimizer section
    document.getElementById('ai-optimizer-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function getCategoryIcon(category) {
    const icons = {
        'material': 'fa-cubes',
        'labor': 'fa-users',
        'scheduling': 'fa-calendar-alt',
        'design': 'fa-drafting-compass',
        'procurement': 'fa-shopping-cart'
    };
    return icons[category] || 'fa-lightbulb';
}

function updateSelectedSavings() {
    const checkboxes = document.querySelectorAll('#optimizer-suggestions input[type="checkbox"]');
    let totalSelected = 0;

    checkboxes.forEach(cb => {
        if (cb.checked) {
            totalSelected += parseFloat(cb.dataset.savings) || 0;
        }
    });

    const originalCost = window.lastPredictionResult?.predicted_cost || 0;
    const optimizedCost = originalCost - totalSelected;
    const savingsPercent = originalCost > 0 ? (totalSelected / originalCost * 100).toFixed(1) : 0;

    document.getElementById('optimizer-optimized-cost').textContent = formatCurrency(optimizedCost);
    document.getElementById('optimizer-total-savings').textContent = formatCurrency(totalSelected);
    document.getElementById('optimizer-savings-percent').textContent = `(${savingsPercent}%)`;
}

function hideOptimizer() {
    const resultsEl = document.getElementById('optimizer-results');
    if (resultsEl) resultsEl.classList.add('hidden');
}

function applyOptimizations() {
    const checkboxes = document.querySelectorAll('#optimizer-suggestions input[type="checkbox"]:checked');
    const selectedOptimizations = [];

    checkboxes.forEach(cb => {
        const card = cb.closest('.optimization-card');
        if (card) {
            selectedOptimizations.push(card.dataset.id);
        }
    });

    if (selectedOptimizations.length === 0) {
        alert('Please select at least one optimization to apply.');
        return;
    }

    // Update the displayed cost with optimized value
    const optimizedCost = document.getElementById('optimizer-optimized-cost').textContent;
    const predictedCostEl = document.getElementById('predicted-cost');
    if (predictedCostEl) {
        predictedCostEl.innerHTML = `${optimizedCost} <span class="optimized-badge">Optimized</span>`;
    }

    // Show success message
    alert(`${selectedOptimizations.length} optimization(s) applied! The estimated cost has been updated.`);

    // Hide the optimizer results
    hideOptimizer();
}


// ============================================
// FEEDBACK SECTION
// ============================================
let feedbackIsUseful = null;

function resetFeedbackSection() {
    feedbackIsUseful = null;
    const section = document.getElementById('feedback-section');
    if (!section) return;
    document.getElementById('feedback-useful-btn').classList.remove('selected');
    document.getElementById('feedback-not-useful-btn').classList.remove('selected');
    document.getElementById('feedback-comment-area').classList.add('hidden');
    document.getElementById('feedback-success').classList.add('hidden');
    document.getElementById('feedback-body').style.display = '';
    document.getElementById('feedback-comment').value = '';
    document.getElementById('feedback-char-count').textContent = '0 / 1000';
    // Re-enable buttons
    document.getElementById('feedback-useful-btn').disabled = false;
    document.getElementById('feedback-not-useful-btn').disabled = false;
}

function submitFeedback(isUseful) {
    feedbackIsUseful = isUseful;

    const usefulBtn = document.getElementById('feedback-useful-btn');
    const notUsefulBtn = document.getElementById('feedback-not-useful-btn');

    usefulBtn.classList.toggle('selected', isUseful);
    notUsefulBtn.classList.toggle('selected', !isUseful);

    // Show comment area
    document.getElementById('feedback-comment-area').classList.remove('hidden');
    document.getElementById('feedback-comment').focus();
}

async function submitFeedbackComment() {
    const predictionId = window.lastPredictionResult?.prediction_id;
    if (!predictionId) {
        alert('No prediction to give feedback on.');
        return;
    }

    const comment = document.getElementById('feedback-comment').value.trim();
    const submitBtn = document.getElementById('feedback-submit-btn');

    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';

    try {
        const response = await fetch(`/api/predictions/${predictionId}/feedback`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                is_useful: feedbackIsUseful,
                comment: comment
            })
        });

        if (response.ok) {
            // Hide form, show success
            document.getElementById('feedback-comment-area').classList.add('hidden');
            document.getElementById('feedback-useful-btn').disabled = true;
            document.getElementById('feedback-not-useful-btn').disabled = true;
            document.getElementById('feedback-success').classList.remove('hidden');
        } else {
            const err = await response.json();
            alert('Failed to submit feedback: ' + (err.error || 'Unknown error'));
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Feedback';
        }
    } catch (error) {
        console.error('Feedback error:', error);
        alert('Failed to submit feedback. Please try again.');
        submitBtn.disabled = false;
        submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Feedback';
    }
}

// Character count for feedback textarea
document.addEventListener('DOMContentLoaded', function() {
    const textarea = document.getElementById('feedback-comment');
    if (textarea) {
        textarea.addEventListener('input', function() {
            document.getElementById('feedback-char-count').textContent =
                this.value.length + ' / 1000';
        });
    }
});
