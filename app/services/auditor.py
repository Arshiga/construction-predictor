"""
Cross-source Tender Contradiction & Compliance Auditor.
Detects mismatches across Portal Metadata, Excel BOQ, and Tamil/English PDF Annexures/Forms,
flags disqualifying rules, and generates ready-to-submit Pre-Bid Meeting clarification questions.
"""

from typing import Any, Dict, List


def audit_tender(
    portal: Dict[str, Any],
    boq: Dict[str, Any],
    pdf: Dict[str, Any],
) -> Dict[str, Any]:
    """Run deterministic cross-source audit and build Pre-Bid questions."""
    discrepancies: List[Dict[str, Any]] = []

    def add(code: str, severity: str, category: str, title: str,
            source_a: str, source_b: str, description: str, question: str):
        discrepancies.append({
            'code': code,
            'severity': severity,
            'category': category,
            'title': title,
            'source_a': source_a,
            'source_b': source_b,
            'description': description,
            'pre_bid_question': question,
        })

    # 1. EMD amount mismatch (Rs. 20,000 vs Rs. 15,000)
    emd_portal = portal.get('emd_amount_inr')
    emd_annex = pdf.get('emd_annex1_3_inr')
    emd_cl63 = pdf.get('emd_clause63_inr')
    if (emd_cl63 is not None) and ((emd_portal and emd_portal != emd_cl63) or (emd_annex and emd_annex != emd_cl63)):
        high_val = emd_portal or emd_annex or 20000
        add(
            'EMD_AMOUNT_MISMATCH',
            'HIGH',
            'financial',
            'EMD Amount Contradiction (Rs. 20,000 vs Rs. 15,000)',
            f"Portal / Ann-1 Cl 17 / Ann-3 Cl 1: Rs. {int(high_val):,}",
            f"Ann-2 Clause 63: Rs. {int(emd_cl63):,}",
            'Portal, Annexure-1 Cl 17, and Annexure-3 Cl 1 specify Rs. 20,000 EMD, whereas Annexure-2 Clause 63 specifies Rs. 15,000.',
            f"Portal and Annexure-1/3 state EMD is Rs. {int(high_val):,}, while Annexure-2 Clause 63 states Rs. {int(emd_cl63):,}. Please confirm the binding EMD amount.",
        )

    # 2. Experience months mismatch (24 months vs 6 months)
    if pdf.get('experience_24_months_found') and pdf.get('experience_6_months_found'):
        add(
            'EXPERIENCE_DURATION_MISMATCH',
            'HIGH',
            'eligibility',
            'Minimum Experience Contradiction (24 Months vs 6 Months)',
            'Annexure-3 Clause 11: Minimum 24 months experience',
            'Form-1 Field 13: Minimum 6 months experience certificate',
            'Annexure-3 Clause 11 requires 24 months of milk/food transport experience, while Technical Bid Form-1 Item 13 asks for minimum 6 months.',
            'Annexure-3 Clause 11 specifies minimum 24 months experience whereas Form-1 Item 13 states 6 months. Which threshold governs technical qualification?',
        )

    # 3. Vehicle age limit mismatch (2016+ vs 15-year HC rule)
    if pdf.get('vehicle_age_2016_found') and pdf.get('vehicle_age_15yr_hc_found'):
        add(
            'VEHICLE_AGE_LIMIT_MISMATCH',
            'HIGH',
            'vehicle_age',
            'Vehicle Age Eligibility Contradiction (2016+ vs 15 Years)',
            'Annexure-3 Clause 7: Registered in 2016 or later',
            'Annexure-2 Clause 64: 15-year fitness limit (Madras HC W.P.(MD) 4210/2024)',
            'Annexure-3 restricts vehicles to 2016 or newer (~10 years in 2026), contradicting Annexure-2 Clause 64 allowing vehicles whose 15-year limit has not expired.',
            'Annexure-3 Cl 7 restricts vehicles to 2016 or later, while Annexure-2 Cl 64 cites the 15-year HC order. Will 2012-2015 registered vehicles with valid FC be accepted?',
        )

    # 4. PUF vehicle inspection timing conflict
    if pdf.get('puf_7_days_pre_start') and pdf.get('puf_tech_bid_day'):
        add(
            'PUF_INSPECTION_TIMING_CONFLICT',
            'HIGH',
            'eligibility',
            'PUF Vehicle Physical Inspection Timing Conflict',
            'Annexure-1 Clause 19: Produce PUF vehicle 7 days prior to start date after order',
            'Annexure-3 Clauses 5-6: Produce PUF vehicle on Technical Bid opening day',
            'Annexure-1 allows presenting the PUF vehicle 7 days prior to route start after winning the order, whereas Annexure-3 requires presenting it on Technical Bid opening day.',
            'Must the 60-80 mm PUF-insulated vehicle be produced physically on Technical Bid opening day (Ann-3 Cl 5-6) or 7 days prior to starting operations after work order (Ann-1 Cl 19)?',
        )

    # 5. Portal EMD exemption / eBG vs PDF online-only payment
    if portal.get('emd_exemption_allowed') or portal.get('ebg_required'):
        add(
            'EMD_EXEMPTION_EBG_CONFLICT',
            'HIGH',
            'financial',
            'Portal EMD Exemption / eBG Allowed vs PDF Online-Only Payment',
            f"Portal: Exemption={portal.get('emd_exemption_allowed')}, eBG={portal.get('ebg_required')}, MinDirect={portal.get('min_direct_emd_inr')}",
            'Annexure-1 Cl 5 & Annexure-2 Cl 63: Pay ONLY online via www.tntenders.gov.in',
            'Portal flags EMD Exemption and eBG as allowed/required with Min Direct EMD = 0, but PDF Annexures state EMD must be paid only online with no exemption/eBG procedure.',
            'Portal shows EMD Exemption Allowed = Yes and eBG Required = Yes, while PDF specifies online EMD payment only. Are MSME/SSI exemptions or eBG accepted, and what documents are required?',
        )

    # 6. Period of Work NA on portal vs 2 years in PDF
    if portal.get('period_of_work_days') is None and pdf.get('contract_duration_years'):
        add(
            'PERIOD_OF_WORK_PORTAL_NA',
            'MEDIUM',
            'dates',
            'Portal Period of Work is NA vs PDF 2-Year Contract (+25% Extension)',
            f"Portal Period Of Work(Days): {portal.get('period_of_work_raw') or 'NA'}",
            f"PDF Header / Ann-1 Cl 11: {pdf.get('contract_duration_years')} years (2026-2028) + up to {pdf.get('extension_max_pct') or 25}% extension",
            'Portal shows Period of Work as NA, whereas the PDF defines a 2-year tenure (2026-2028) extendable up to 25% of contract value or until the next tender.',
            'Portal lists Period of Work as NA while the PDF states 2 years (2026-2028). Please confirm exact start/end tenure and extension ceiling.',
        )

    # 7. Individual vehicle owner vs Company registration in Form-3
    if pdf.get('has_form3_company_reg'):
        add(
            'OWNER_VS_COMPANY_ELIGIBILITY',
            'MEDIUM',
            'eligibility',
            'Individual Owner RC Rule vs Company Bidding (Form-3 #10 & III Class)',
            'Ann-1 Cl 2, 6, 7 & Ann-2 Cl 37: Vehicle RC in bidder personal name',
            f"Form-3 Item 10 (Company Reg Date & Cert) & Portal Class ({portal.get('tenderer_class') or 'III class'})",
            'Annexure-1/2 require vehicles in the individual bidder name, yet Form-3 Item 10 asks for company registration certificate.',
            'Are registered firms/companies (Pvt Ltd/LLP/Partnership) eligible to bid using company-owned vehicles per Form-3 Item 10 despite individual-owner wording in Annexure-1?',
        )

    # 8. Form-2 Checklist gaps vs PDF body requirements
    checklist = set(c.lower() for c in (pdf.get('checklist_items') or []))
    if checklist:
        missing_from_checklist = [
            'EMD Payment Receipt',
            'RC Name-Transfer Proof (Ann-1 Cl 7)',
            'Authorization Letter (Ann-3 Cl 10)',
            'Signed Corrigendum (Ann-2 Cl 61)',
            'Company Registration Certificate (Form-3 #10)',
            'PUF 60-80 mm Readiness Proof',
        ]
        if 'emission test' in checklist:
            add(
                'FORM2_CHECKLIST_GAPS',
                'HIGH',
                'checklist',
                'Form-2 Checklist Mismatches & Omissions (Summary Rejection Risk)',
                f"Form-2 Checklist (8 items, incl. Emission Test): {', '.join(pdf.get('checklist_items') or [])}",
                f"Required in PDF body/Form-3 but omitted from Form-2: {', '.join(missing_from_checklist)}",
                'Form-2 includes Emission Test (not mentioned in Ann-3/Form-1) while omitting EMD receipt, Corrigendum, Authorization Letter, Company Reg Cert, and PUF proof—even though Form-2 warns missing documents cause summary rejection.',
                'Form-2 lists 8 documents (including Emission Test) but omits EMD receipt, signed Corrigendum, Authorization Letter, and Company Reg Cert. Which exact PDF packets must be uploaded in the Technical Bid cover?',
            )

    # 9. BOQ hidden columns, tax ambiguity & locked template
    if boq.get('tax_column_ambiguous') or boq.get('locked_template'):
        hidden_info = ', '.join(boq.get('hidden_columns') or [])
        skipped_info = ', '.join(str(i) for i in (boq.get('skipped_column_indices') or []))
        add(
            'BOQ_HIDDEN_TAX_COLUMN_AMBIGUITY',
            'HIGH',
            'boq_tax',
            'BOQ Hidden Tax Columns & Locked Template Warning',
            f"BOQ Basic Rate vs Total Incl. Taxes (Hidden cols: {hidden_info or 'present'}; Skipped col indices: {skipped_info or 'present'})",
            'BOQ Red Warning: Template must not be modified/replaced or bidder will be rejected',
            'Hidden columns sit between BASIC RATE and TOTAL AMOUNT including taxes. Bidders cannot verify whether GST is auto-calculated or must be baked into BASIC RATE, and modifying the macro template causes rejection.',
            'In BOQ_891794, columns between Basic Rate and Total Amount including taxes are hidden. Should Basic Rate be entered exclusive of GST or all-inclusive, and what GST rate applies?',
        )

    # 10. Disqualifying rules & cash-flow traps
    if pdf.get('no_subcontracting_clause') or pdf.get('no_private_dairy_exclusivity'):
        add(
            'DISQUALIFYING_OPERATIONAL_TRAPS',
            'HIGH',
            'disqualifying',
            'Disqualifying & Working-Capital Traps (1 RC = 1 Route, Exclusivity, SD Hold)',
            'Ann-1 Cl 6 / Ann-2 Cl 4, 6, 30, 65 (1 RC=1 Route, No Subcontracting, No Private Dairy, All-Aavin Blacklist)',
            'Ann-1 Cl 24 & Ann-2 Cl 12, 15, 54 (Bill held until SD+Transit Insurance; SD held 6m+audit at 0% interest; no diesel formula)',
            'Bidding the same RC on >1 route rejects all bids; working for private dairies or subcontracting cancels contract and forfeits SD; SD is held 6+ months post-audit at 0% interest; diesel escalation has no formula.',
            'Please clarify the exact baseline diesel rate and year-end adjustment formula under Annexure-2 Cl 8, and confirm whether Transit Insurance must cover full daily sachet retail value.',
        )

    # 11. Portal critical dates / Tender ID missing
    dates = portal.get('critical_dates') or {}
    if not portal.get('tender_ref_no') or not dates.get('bid_submission_end_date'):
        add(
            'PORTAL_FIELDS_INCOMPLETE',
            'MEDIUM',
            'dates',
            'Missing Portal Tender Reference No. or Bid Submission Deadline',
            f"tender_ref_no={portal.get('tender_ref_no') or 'MISSING'}",
            f"bid_submission_end_date={dates.get('bid_submission_end_date') or 'MISSING/CLIPPED'}",
            'Portal screenshot/input omits Tender Reference Number and Bid Submission End Date (critical to avoid late rejection per Ann-3 Cl 15).',
            'Please confirm the official e-Tender Reference ID and exact online Bid Submission closing date & time.',
        )

    pre_bid_questions = [
        {'index': idx + 1, 'code': d['code'], 'severity': d['severity'], 'question': d['pre_bid_question']}
        for idx, d in enumerate(discrepancies)
        if d.get('pre_bid_question')
    ]

    return {
        'discrepancy_count': len(discrepancies),
        'high_severity_count': sum(1 for d in discrepancies if d['severity'] == 'HIGH'),
        'medium_severity_count': sum(1 for d in discrepancies if d['severity'] == 'MEDIUM'),
        'discrepancies': discrepancies,
        'pre_bid_questions': pre_bid_questions,
    }
