// Transport & Rate-Contract Tender Module (Multi-input parser, Auditor, Bottom-up OPEX)

let activeTenderId = null;
let lastTenderAnalysisData = null;

function provenanceBadge(kind) {
    const map = {
        Extracted: { cls: 'prov-extracted', label: 'Extracted' },
        Derived: { cls: 'prov-derived', label: 'Derived' },
        Missing: { cls: 'prov-missing', label: 'Missing Input' },
        ML: { cls: 'prov-ml', label: 'ML-Predicted' },
    };
    const item = map[kind] || map.Extracted;
    return `<span class="provenance-badge ${item.cls}">${item.label}</span>`;
}

function collectOperationalInputs() {
    const numVal = (id) => {
        const el = document.getElementById(id);
        if (!el || el.value === '') return null;
        const parsed = parseFloat(el.value);
        return Number.isNaN(parsed) ? null : parsed;
    };
    return {
        route_distance_km: numVal('tt-route-km'),
        trips_per_day: numVal('tt-trips-per-day'),
        diesel_price_per_liter: numVal('tt-diesel-price'),
        vehicle_mileage_kmpl: numVal('tt-mileage'),
        driver_monthly_wage: numVal('tt-driver-wage'),
        helper_monthly_wage: numVal('tt-helper-wage'),
        loader_cost_per_trip: numVal('tt-loader-cost'),
        toll_per_trip: numVal('tt-toll-cost'),
        monthly_maintenance_inr: numVal('tt-maint-monthly'),
        tyre_cost_per_km: numVal('tt-tyre-per-km'),
        motor_insurance_annual_inr: numVal('tt-motor-ins'),
        transit_insurance_annual_inr: numVal('tt-transit-ins'),
        road_tax_fc_permit_annual_inr: numVal('tt-tax-fc'),
        vehicle_emi_or_depr_monthly_inr: numVal('tt-emi-monthly'),
        puf_fabrication_cost_inr: numVal('tt-puf-capex'),
        gps_branding_mailbox_fssai_cost_inr: numVal('tt-fittings-capex'),
        working_capital_interest_pct: numVal('tt-wc-interest') ?? 12,
        billing_delay_days: numVal('tt-billing-delay') ?? 20,
        epf_esi_applicable: Boolean(document.getElementById('tt-epf-esi')?.checked),
        target_margin_pct: numVal('tt-target-margin') ?? 12,
    };
}

function loadSampleTNAavinPreset() {
    // Loads extracted metadata from the Kanyakumari DCMPU MDR sample while intentionally leaving
    // route_distance_km blank so missing-input guardrails remain demonstrable until user enters route km.
    document.getElementById('tt-tender-type').value = 'transport_rate_contract';
    document.getElementById('tt-portal-text').value = [
        'Title\tMilk Distribution Route',
        'Work Description\tSachet Milk Distribution throughout Nagercoil Corporation',
        'Tender Value in ₹\t16,00,000',
        'EMD Amount in ₹\t20,000',
        'EMD Fee Type\tfixed',
        'EMD Exemption Allowed\tYes',
        'eBG Required\tYes',
        'Minimum Direct EMD Payment in ₹\t0',
        'Product Category\tMiscellaneous Services',
        'Sub category\tNA',
        'Contract Type\tTender',
        'Bid Validity(Days)\t90',
        'Period Of Work(Days)\tNA',
        'Location\tKanyakumari DCMPU, K.P Road, Nagercoil',
        'Pincode\t629003',
        'Pre Bid Meeting Date\t29-Dec-2026 11:00 AM',
        'Bid Opening Date\t06-Jan-2027 11:30 AM',
        'Tenderer Class\tIII class',
    ].join('\n');

    document.getElementById('tt-boq-authority').value = 'THE GENERAL MANAGER, KANYAKUMARI DISTRICT COOPERATIVE MILK PRODUCERS UNION LTD.';
    document.getElementById('tt-boq-work').value = 'MDR Route - TOWN II';
    document.getElementById('tt-boq-contract-no').value = '3171/Mkg/2026/Town2';
    document.getElementById('tt-boq-qty').value = '1.00';
    document.getElementById('tt-boq-units').value = 'Trip Basis';
    document.getElementById('tt-boq-hidden-cols').checked = true;

    document.getElementById('tt-pdf-text').value = [
        '2026-2028 இரண்டு ஆண்டு காலங்கள் 25% TN Tender Transparency Act',
        'Rs.20,000/- EMD online www.tntenders.gov.in Security Deposit Rs.50,000/- within 15 days (balance Rs.30,000/-).',
        'PUF Insulated 60 to 80 mm 7 days prior to start date; Technical Bid opening day PUF Structured Vehicle.',
        '2.5 Ton - 3.0 Ton urban capacity; Transit Insurance 15 days; FSSAI 30 days; Mailbox 1x0.75x0.50 ft.',
        'டீசல் விலையில் ஏற்றம் அல்லது இறக்கம் year-end approval; EPF ESI minimum wages.',
        'Rs.500/- non-judicial stamp paper; Rs.500/- Indemnity Bond; Rs.100/- Associate Member; 6 months SD hold.',
        'Clause 63: EMD Rs.15,000/- online; Clause 64: W.P.(MD) No.4210 of 2024 15 years fitness; Clause 65: No subcontracting.',
        'Annexure-3 Cl 7: 2016 and later registered vehicle; Cl 11: minimum 24 months experience.',
        'Form-1 Item 13: minimum 6 months experience certificate.',
        'Form-2: Copy of PAN Card, RC Book, Insurance, Road Tax, Permit, FC, Emission Test, Experience Certificate.',
        'Form-3 Item 10: Company registration date and certificate.',
    ].join('\n');
}

async function analyzeRateContractTender(event) {
    if (event) event.preventDefault();
    const btn = document.getElementById('tt-analyze-btn');
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Parsing & Auditing...';
    }

    try {
        const formData = new FormData();
        formData.append('tender_type', document.getElementById('tt-tender-type')?.value || 'transport_rate_contract');
        formData.append('portal_text', document.getElementById('tt-portal-text')?.value || '');
        formData.append('pdf_text', document.getElementById('tt-pdf-text')?.value || '');
        formData.append('operational_inputs', JSON.stringify(collectOperationalInputs()));

        const boqPayload = {
            inviting_authority: document.getElementById('tt-boq-authority')?.value || '',
            name_of_work: document.getElementById('tt-boq-work')?.value || '',
            contract_no: document.getElementById('tt-boq-contract-no')?.value || '',
            quantity: parseFloat(document.getElementById('tt-boq-qty')?.value || '1') || 1,
            units: document.getElementById('tt-boq-units')?.value || 'Trip Basis',
            tax_column_ambiguous: Boolean(document.getElementById('tt-boq-hidden-cols')?.checked),
            hidden_columns: document.getElementById('tt-boq-hidden-cols')?.checked ? ['F..L', 'N..BA'] : [],
            locked_template: true,
        };
        formData.append('boq_json', JSON.stringify(boqPayload));

        const boqFile = document.getElementById('tt-boq-file')?.files?.[0];
        if (boqFile) formData.append('boq_file', boqFile);

        const pdfFile = document.getElementById('tt-pdf-file')?.files?.[0];
        if (pdfFile) formData.append('pdf_file', pdfFile);

        const res = await fetch(`${API_BASE}/tenders/parse`, {
            method: 'POST',
            body: formData,
        });
        const data = await res.json();
        if (!res.ok) {
            alert(data.error || 'Failed to parse tender');
            return;
        }
        activeTenderId = data.tender_id;
        renderTenderAnalysisResult(data);
    } catch (err) {
        console.error('Tender parse error:', err);
        alert('Error analyzing tender. Please check your inputs.');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-search-dollar"></i> Parse, Audit & Price Tender';
        }
    }
}

async function recalculateTenderPricing() {
    if (!activeTenderId) {
        return analyzeRateContractTender();
    }
    try {
        const res = await fetch(`${API_BASE}/tenders/${activeTenderId}/price`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(collectOperationalInputs()),
        });
        const data = await res.json();
        if (!res.ok) {
            alert(data.error || 'Failed to recalculate pricing');
            return;
        }
        renderPricingSection(data.pricing);
    } catch (err) {
        console.error('Pricing recalc error:', err);
        alert('Failed to recalculate pricing.');
    }
}

function renderTenderAnalysisResult(data) {
    lastTenderAnalysisData = data;
    const container = document.getElementById('tt-results-container');
    if (!container) return;
    container.classList.remove('hidden');

    // Summary metadata card
    const summaryEl = document.getElementById('tt-extracted-summary');
    const portal = data.portal || {};
    const boq = data.boq || {};
    const fin = data.financials || {};
    const pdfExt = data.pdf_extraction || {};
    const pdfWarnHtml = pdfExt.warning
        ? `<div class="tt-guardrail-box" style="grid-column:1 / -1; margin-top:4px;"><strong><i class="fas fa-file-pdf"></i> PDF Quality Notice (${escapeHtml(pdfExt.extraction_quality)}):</strong> ${escapeHtml(pdfExt.warning)}</div>`
        : '';
    const multiBoqRows = (boq.items && boq.items.length > 1)
        ? `<div style="grid-column:1 / -1;"><h4>BOQ Route Items (${boq.items.length}) ${provenanceBadge('Extracted')}</h4><table class="tt-table"><thead><tr><th>Sl.</th><th>Description</th><th>Code</th><th>Qty</th><th>Units</th></tr></thead><tbody>${boq.items.map(it => `<tr><td>${escapeHtml(it.sl_no || '')}</td><td>${escapeHtml(it.description || '')}</td><td>${escapeHtml(it.item_code || '')}</td><td>${escapeHtml(it.quantity ?? '')}</td><td>${escapeHtml(it.units || '')}</td></tr>`).join('')}</tbody></table></div>`
        : '';
    if (summaryEl) {
        summaryEl.innerHTML = `
            <div class="tt-kv"><span>Title ${provenanceBadge('Extracted')}</span><strong>${escapeHtml(portal.title || boq.name_of_work || 'N/A')}</strong></div>
            <div class="tt-kv"><span>Contract / Ref No. ${provenanceBadge('Extracted')}</span><strong>${escapeHtml(boq.contract_no || portal.tender_ref_no || 'Missing on Portal')}</strong></div>
            <div class="tt-kv"><span>Portal Tender Value (Ceiling) ${provenanceBadge('Extracted')}</span><strong>${fin.tender_value_inr ? formatCurrency(fin.tender_value_inr) : 'Not Provided'}</strong></div>
            <div class="tt-kv"><span>BOQ Target Unit ${provenanceBadge('Extracted')}</span><strong>${escapeHtml((boq.primary_quantity ?? 1) + ' ' + (boq.primary_units || 'Trip Basis'))}</strong></div>
            <div class="tt-kv"><span>EMD / Security Deposit ${provenanceBadge('Extracted')}</span><strong>EMD: ${fin.emd_amount_inr ? formatCurrency(fin.emd_amount_inr) : 'N/A'} / SD: ${fin.security_deposit_inr ? formatCurrency(fin.security_deposit_inr) : 'N/A'}</strong></div>
            <div class="tt-kv"><span>Audit Flags ${provenanceBadge('Derived')}</span><strong>${Number(data.audit?.high_severity_count || 0)} HIGH, ${Number(data.audit?.medium_severity_count || 0)} MEDIUM</strong></div>
            ${pdfWarnHtml}
            ${multiBoqRows}
        `;
    }

    renderPricingSection(data.pricing);
    renderDiscrepanciesSection(data.audit);
    renderPenaltiesSection(data.penalties || []);
    loadSavedTenders();
    container.scrollIntoView({ behavior: 'smooth' });
}

async function copyPreBidQuestions() {
    const questions = lastTenderAnalysisData?.audit?.pre_bid_questions || [];
    if (!questions.length) {
        alert('No pre-bid questions to copy.');
        return;
    }
    const text = questions.map(q => `${q.index}. [${q.severity}] ${q.question}`).join('\n');
    try {
        await navigator.clipboard.writeText(text);
        alert('Pre-Bid clarification questions copied to clipboard.');
    } catch (e) {
        alert(text);
    }
}

function downloadTenderPdf() {
    if (!activeTenderId) {
        alert('Analyze a tender first.');
        return;
    }
    window.open(`${API_BASE}/tenders/${Number(activeTenderId)}/export/pdf`, '_blank');
}

function downloadTenderSummary() {
    if (!lastTenderAnalysisData) {
        alert('Analyze a tender first.');
        return;
    }
    const d = lastTenderAnalysisData;
    const lines = [
        `TENDER ANALYSIS & PRE-BID REPORT`,
        `Title: ${d.portal?.title || d.tender?.title || 'N/A'}`,
        `Contract No: ${d.boq?.contract_no || d.tender?.contract_no || 'N/A'}`,
        `Portal Tender Value: ${d.financials?.tender_value_inr || 'N/A'}`,
        `EMD / SD: ${d.financials?.emd_amount_inr || 'N/A'} / ${d.financials?.security_deposit_inr || 'N/A'}`,
        ``,
        `--- PRICING STATUS: ${d.pricing?.status} (${d.pricing?.confidence}) ---`,
    ];
    if (d.pricing?.status === 'OK') {
        lines.push(`Break-even / Trip: Rs. ${d.pricing.break_even_rate_per_trip_inr}`);
        lines.push(`Low / Fair / Safe: Rs. ${d.pricing.recommended_bid_tiers_inr?.low_margin_bid} / Rs. ${d.pricing.recommended_bid_tiers_inr?.fair_margin_bid} / Rs. ${d.pricing.recommended_bid_tiers_inr?.safe_margin_bid}`);
    } else {
        lines.push(`Missing Required Inputs: ${(d.pricing?.missing_required_inputs || []).join(', ')}`);
    }
    lines.push('', '--- PRE-BID CLARIFICATION QUESTIONS ---');
    (d.audit?.pre_bid_questions || []).forEach(q => lines.push(`${q.index}. [${q.severity}] ${q.question}`));

    const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `tender_audit_${d.tender_id || 'report'}.txt`;
    a.click();
    URL.revokeObjectURL(url);
}

async function loadSavedTenders() {
    const listEl = document.getElementById('tt-saved-tenders-list');
    if (!listEl) return;
    try {
        const res = await fetch(`${API_BASE}/tenders`);
        if (res.status === 401) {
            listEl.innerHTML = '<p class="empty-state">Sign in to view and reload your saved rate-contract tenders.</p>';
            return;
        }
        const tenders = await res.json();
        if (!Array.isArray(tenders) || tenders.length === 0) {
            listEl.innerHTML = '<p class="empty-state">No saved tenders yet.</p>';
            return;
        }
        listEl.innerHTML = tenders.map(t => `
            <div class="tt-kv" style="flex-direction:row; justify-content:space-between; align-items:center;">
                <div>
                    <strong>${escapeHtml(t.title)}</strong>
                    <div style="font-size:0.8rem; color:#666;">${escapeHtml(t.contract_no || t.tender_ref_no || 'No Ref')} &middot; ${escapeHtml(t.tender_type)}</div>
                </div>
                <div style="display:flex; gap:6px;">
                    <button type="button" class="btn btn-sm btn-primary" onclick="openSavedTender(${Number(t.id)})">Open</button>
                    <button type="button" class="btn btn-sm btn-secondary" onclick="deleteSavedTender(${Number(t.id)})"><i class="fas fa-trash"></i></button>
                </div>
            </div>
        `).join('');
    } catch (err) {
        console.error('Saved tenders error:', err);
    }
}

async function openSavedTender(tenderId) {
    try {
        const res = await fetch(`${API_BASE}/tenders/${tenderId}`);
        if (!res.ok) return;
        const detail = await res.json();
        activeTenderId = tenderId;
        const op = (detail.route_inputs && detail.route_inputs.length)
            ? detail.route_inputs[detail.route_inputs.length - 1]
            : {};
        const priceRes = await fetch(`${API_BASE}/tenders/${tenderId}/price`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(op),
        });
        const priceJson = priceRes.ok ? await priceRes.json() : { pricing: null };
        renderTenderAnalysisResult({
            tender_id: tenderId,
            tender: detail.tender,
            portal: detail.tender,
            boq: detail.tender?.boq_metadata || {},
            financials: detail.financials,
            penalties: detail.penalties,
            audit: {
                discrepancy_count: (detail.discrepancies || []).length,
                high_severity_count: (detail.discrepancies || []).filter(d => d.severity === 'HIGH').length,
                medium_severity_count: (detail.discrepancies || []).filter(d => d.severity === 'MEDIUM').length,
                discrepancies: detail.discrepancies || [],
                pre_bid_questions: (detail.discrepancies || [])
                    .filter(d => d.pre_bid_question)
                    .map((d, i) => ({ index: i + 1, code: d.code, severity: d.severity, question: d.pre_bid_question })),
            },
            pricing: priceJson.pricing,
        });
    } catch (err) {
        console.error('Open saved tender error:', err);
    }
}

async function deleteSavedTender(tenderId) {
    if (!confirm('Delete this saved tender analysis?')) return;
    try {
        const res = await fetch(`${API_BASE}/tenders/${tenderId}`, { method: 'DELETE' });
        if (res.ok) loadSavedTenders();
    } catch (err) {
        console.error('Delete tender error:', err);
    }
}

function renderPricingSection(pricing) {
    const el = document.getElementById('tt-pricing-panel');
    if (!el || !pricing) return;

    const implied = pricing.implied_department_rate || {};
    const wc = pricing.working_capital_summary || {};
    const sensitivityRows = (implied.sensitivity || []).map(s => `
        <tr>
            <td>${escapeHtml(s.assumption)}</td>
            <td>${Number(s.total_contract_trips).toLocaleString('en-IN')}</td>
            <td><strong>${s.implied_rate_per_trip_inr != null ? formatCurrency(s.implied_rate_per_trip_inr) + ' / trip' : 'N/A'}</strong></td>
        </tr>
    `).join('');

    let bodyHtml = '';
    if (pricing.status === 'NEEDS_USER_INPUT') {
        const missingBadges = (pricing.missing_required_inputs || [])
            .map(m => `<span class="missing-chip">${provenanceBadge('Missing')} ${escapeHtml(m)}</span>`)
            .join(' ');
        bodyHtml = `
            <div class="tt-guardrail-box">
                <h4><i class="fas fa-exclamation-triangle"></i> Strict Missing-Input Guardrail Active (Confidence: ${escapeHtml(pricing.confidence)})</h4>
                <p>No fabricated single per-trip rate is shown because required physical route inputs are missing:</p>
                <div class="missing-chips-wrap">${missingBadges}</div>
                <p style="margin-top:8px;">Enter route distance (km), trips/day, diesel price, and mileage above, then click <strong>Recalculate Bid Rate</strong>.</p>
            </div>
        `;
    } else {
        const tiers = pricing.recommended_bid_tiers_inr || {};
        const opex = pricing.opex_breakdown_per_trip || {};
        const opexRows = Object.entries(opex).map(([k, v]) => `
            <tr>
                <td>${escapeHtml(k.replace(/_/g, ' ').toUpperCase())}</td>
                <td>${formatCurrency(v)}</td>
            </tr>
        `).join('');
        const mlBadge = pricing.ml_predicted_rate_inr != null
            ? `<div class="tt-kv"><span>Historical L1 Reference ${provenanceBadge('ML')}</span><strong>${formatCurrency(pricing.ml_predicted_rate_inr)} / trip</strong></div>`
            : `<div class="tt-kv"><span>Pricing Mode ${provenanceBadge('Derived')}</span><strong>${escapeHtml(pricing.prediction_mode)} (0 historical awards loaded)</strong></div>`;

        bodyHtml = `
            <div class="tt-tiers-grid">
                <div class="tier-card">
                    <span>Break-Even OPEX ${provenanceBadge('Derived')}</span>
                    <strong>${formatCurrency(pricing.break_even_rate_per_trip_inr)} / trip</strong>
                    <small>Risk-adjusted: ${formatCurrency(pricing.risk_adjusted_break_even_inr)}</small>
                </div>
                <div class="tier-card tier-low">
                    <span>Low Margin (L1 Aggressive +5%) ${provenanceBadge('Derived')}</span>
                    <strong>${formatCurrency(tiers.low_margin_bid)} / trip</strong>
                </div>
                <div class="tier-card tier-fair">
                    <span>Fair Margin Bid ${provenanceBadge('Derived')}</span>
                    <strong>${formatCurrency(tiers.fair_margin_bid)} / trip</strong>
                    <small>Est. 2-yr revenue: ${formatCurrency(pricing.projected_contract_revenue_fair_inr)}</small>
                </div>
                <div class="tier-card tier-safe">
                    <span>Safe Margin (+18%) ${provenanceBadge('Derived')}</span>
                    <strong>${formatCurrency(tiers.safe_margin_bid)} / trip</strong>
                </div>
            </div>
            ${mlBadge}
            <h4 style="margin-top:16px;">Bottom-Up OPEX Breakdown (per Trip)</h4>
            <table class="tt-table"><thead><tr><th>Cost Component</th><th>INR / Trip</th></tr></thead><tbody>${opexRows}</tbody></table>
        `;
    }

    const warningsHtml = (pricing.warnings || []).length
        ? `<ul class="tt-warnings">${pricing.warnings.map(w => `<li>${escapeHtml(w)}</li>`).join('')}</ul>`
        : '';

    el.innerHTML = `
        ${bodyHtml}
        ${warningsHtml}
        <div class="tt-split-grid" style="margin-top:16px;">
            <div>
                <h4>Implied Department Ceiling Sensitivity ${provenanceBadge('Derived')}</h4>
                <p style="font-size:0.85rem; color:#555;">Max 25% extended contract ceiling: <strong>${implied.max_extended_contract_value_inr ? formatCurrency(implied.max_extended_contract_value_inr) : 'N/A'}</strong></p>
                <table class="tt-table">
                    <thead><tr><th>Trip Assumption</th><th>Contract Trips</th><th>Implied Dept Rate</th></tr></thead>
                    <tbody>${sensitivityRows}</tbody>
                </table>
            </div>
            <div>
                <h4>Working-Capital & Locked Cash Summary ${provenanceBadge('Derived')}</h4>
                <table class="tt-table">
                    <tbody>
                        <tr><td>EMD at Bid</td><td><strong>${formatCurrency(wc.emd_at_bid_inr || 0)}</strong></td></tr>
                        <tr><td>SD Balance Due (15 days)</td><td><strong>${formatCurrency(wc.sd_balance_due_within_15_days_inr || 0)}</strong></td></tr>
                        <tr><td>Total Locked SD (0% int, ${Number(wc.sd_refund_hold_months_post_contract || 6)}m post-audit)</td><td><strong>${formatCurrency(wc.sd_total_required_inr || 0)}</strong></td></tr>
                        <tr><td>Stamps + Indemnity + Assoc. Fee</td><td><strong>${formatCurrency(wc.stamp_and_membership_fees_inr || 0)}</strong></td></tr>
                        <tr><td>1st Payout OPEX Buffer</td><td><strong>${wc.first_payout_opex_buffer_inr != null ? formatCurrency(wc.first_payout_opex_buffer_inr) : 'Pending OPEX inputs'}</strong></td></tr>
                        <tr><td><strong>Total Upfront Cash Needed</strong></td><td><strong>${formatCurrency(wc.total_estimated_upfront_working_capital_inr || 0)}</strong></td></tr>
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

function renderDiscrepanciesSection(audit) {
    const el = document.getElementById('tt-audit-panel');
    if (!el || !audit) return;

    const rows = (audit.discrepancies || []).map(d => `
        <tr>
            <td><span class="severity-pill ${d.severity === 'HIGH' ? 'sev-high' : 'sev-med'}">${escapeHtml(d.severity)}</span></td>
            <td><strong>${escapeHtml(d.title)}</strong><br><small>${escapeHtml(d.description)}</small></td>
            <td><small>${escapeHtml(d.source_a)}</small></td>
            <td><small>${escapeHtml(d.source_b)}</small></td>
        </tr>
    `).join('');

    const qItems = (audit.pre_bid_questions || []).map(q => `
        <li><strong>[${escapeHtml(q.severity)}]</strong> ${escapeHtml(q.question)}</li>
    `).join('');

    el.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
            <h4>Cross-Source Discrepancies &amp; Compliance Traps (${Number(audit.discrepancy_count || 0)})</h4>
            <div style="display:flex; gap:8px;">
                <button type="button" class="btn btn-sm btn-secondary" onclick="copyPreBidQuestions()">
                    <i class="fas fa-copy"></i> Copy Pre-Bid Questions
                </button>
                <button type="button" class="btn btn-sm btn-secondary" onclick="downloadTenderSummary()">
                    <i class="fas fa-file-alt"></i> Export (.txt)
                </button>
                <button type="button" class="btn btn-sm btn-primary" onclick="downloadTenderPdf()">
                    <i class="fas fa-file-pdf"></i> Export Audit PDF
                </button>
            </div>
        </div>
        <table class="tt-table">
            <thead><tr><th>Severity</th><th>Issue</th><th>Source A</th><th>Source B</th></tr></thead>
            <tbody>${rows || '<tr><td colspan="4">No discrepancies detected.</td></tr>'}</tbody>
        </table>
        <h4 style="margin-top:16px;">Ready-to-Submit Pre-Bid Clarification Questions</h4>
        <ol class="tt-prebid-list">${qItems || '<li>No clarification questions generated.</li>'}</ol>
    `;
}

function renderPenaltiesSection(penalties) {
    const el = document.getElementById('tt-penalties-panel');
    if (!el) return;
    const rows = penalties.map(p => `
        <tr>
            <td>${escapeHtml(p.clause_ref)}</td>
            <td>${escapeHtml(p.event_name)}</td>
            <td>${p.fixed_fine_inr != null ? formatCurrency(p.fixed_fine_inr) : '—'}</td>
            <td>${escapeHtml(p.multiplier_basis || '—')}</td>
            <td>${p.triggers_cancellation ? 'Cancel' : ''}${p.triggers_blacklist ? ' / Blacklist' : ''}${p.sd_forfeiture ? ' / SD Forfeit' : ''}</td>
        </tr>
    `).join('');
    el.innerHTML = `
        <h4>Extracted Penalty & Termination Schedule (${penalties.length})</h4>
        <table class="tt-table">
            <thead><tr><th>Clause</th><th>Event</th><th>Fixed Fine</th><th>Multiplier / Formula</th><th>Escalation</th></tr></thead>
            <tbody>${rows || '<tr><td colspan="5">No penalty clauses extracted.</td></tr>'}</tbody>
        </table>
    `;
}
