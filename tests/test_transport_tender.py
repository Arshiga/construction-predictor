import io
import openpyxl
from app import create_app
from app.ml.predictor import DomainRouter
from app.ml.transport_predictor import TransportRatePredictor
from app.services.auditor import audit_tender
from app.services.tender_parsers import (
    assess_pdf_text_quality,
    parse_boq_excel,
    parse_portal_metadata,
    parse_tender_pdf_text,
)


SAMPLE_PORTAL_TEXT = """
Title\tMilk Distribution Route
Work Description\tSachet Milk Distribution throughout Nagercoil Corporation
Tender Value in ₹\t16,00,000
EMD Amount in ₹\t20,000
EMD Fee Type\tfixed
EMD Exemption Allowed\tYes
eBG Required\tYes
Minimum Direct EMD Payment in ₹\t0
Product Category\tMiscellaneous Services
Sub category\tNA
Contract Type\tTender
Bid Validity(Days)\t90
Period Of Work(Days)\tNA
Location\tKanyakumari DCMPU, K.P Road, Nagercoil
Pincode\t629003
Pre Bid Meeting Date\t29-Dec-2026 11:00 AM
Bid Opening Date\t06-Jan-2027 11:30 AM
Should Allow NDA Tender\tNo
Allow Preferential Bidder\tNo
Letter of Acceptance / Letter of Intent\tNo
Tenderer Class\tIII class
"""

SAMPLE_TAMIL_ENGLISH_PDF_TEXT = """
விற்பனைப் பிரிவு : ஒப்பந்தப்புள்ளி 2026-2028
Reg No. 2946 கன்னியாகுமரி மாவட்ட கூட்டுறவு பால் உற்பத்தியாளர்கள் ஒன்றியம் (வரையறை)
இணைப்பு-1: ஒப்பந்த ஆணை வழங்கிய தேதி முதல் இரண்டு ஆண்டு காலங்கள்.
Tamil Nadu Tender Transparency Act 25% extension.
5. EMD www.tntenders.gov.in இணையதளம் வழியாக மட்டுமே செலுத்த வேண்டும்.
6. 1 RC 1 route.
17. Rs.50000/- காப்புத்தொகை 15 நாட்களுக்குள்; Rs.20000/- முன்வைப்பு போக Rs.30000/-.
18. 30 தினங்களுக்குள் FSSAI சான்றிதழ்.
19. PUF Insulated 7 தினங்களுக்கு முன்னரே ஒப்புதல் பெற வேண்டும்.
20. Poly Urethane Foam (PUF) 60 முதல் 80 மில்லிமீட்டர்.
24. Transit Insurance 15 நாட்களுக்குள்; 1 அடி உயரம் 0.75 அகலம் 0.50 அடி நீளம் தபால் பெட்டி.
இணைப்பு-2:
6. தனியார் பால் பண்ணைகளில் பணி செய்யக்கூடாது.
8. டீசல் விலையில் ஏற்றம் அல்லது இறக்கம் ஆண்டு முடிவில்.
12. 2.5டன் - 3.0 டண் கொள்ளளவு ரூ.50,000/-, ரூ.500 முத்திரைத்தாள்.
15. ஆறு மாத காலங்களுக்குப் பின்னரே வட்டி இல்லாமல் காப்புத்தொகை திரும்ப.
16. 1-ஆம் தேதி மற்றும் 16-ஆம் தேதி பில், 5 வேலை நாட்களுக்குள்.
21. Aavin Logo 3 sides, Route No 4 sides.
28. GPS fitted by Union.
46-47. EPF and ESI minimum wages.
54. Rs.500/- Indemnity Bond.
63. EMD முன்பணம் அல்லது ஏல பாதுகாப்புத் தொகை ரூ.15,000/- www.tntenders.gov.in.
64. W.P.(MD) No.4210 of 2024 15 வருடங்கள் தகுதி காலம்.
65. நேரடியாகவோ மறைமுகமாகவோ மாற்றம் செய்யக்கூடாது.
69. ரூ.100/- இணை உறுப்பினர் கட்டணம்.
இணைப்பு-3:
1. EMD ரூ.20000/- www.tntenders.gov.in.
5-6. PUF Structured Vehicle Technical Bid திறக்கப்படும் நாளன்று காட்ட வேண்டும்.
7. 2016-ம் ஆண்டு மற்றும் அதற்குப் பிறகான காலத்தில் பதிவு செய்யப்பட்ட வாகனம்.
11. குறைந்தபட்சம் 24 மாத காலம் பால் விநியோகம் செய்த அனுபவம்.
படிவம்-1:
13. அனுபவச் சான்றிதழ் (குறைந்தபட்சம் 6 மாதங்கள்) இணைக்கப்பட்டுள்ளதா.
படிவம்-2:
1 Copy of PAN Card
2 Copy of RC Book
3 Copy of Insurance
4 Copy of Road Tax
5 Copy of Permit
6 Copy of FC
7 Copy of Emission Test
8 Copy of Experience Certificate
படிவம்-3:
10 நிறுவனமாக இருப்பின் நிறுவனம் பதிவு செய்யப்பட்ட தேதி மற்றும் சான்றிதழ் நகல்.
"""


def _build_sample_boq_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'BoQ1'
    ws['A4'] = 'Tender Inviting Authority: THE GENERAL MANAGER, KANYAKUMARI DISTRICT COOPERATIVE MILK PRODUCERS UNION LTD.'
    ws['A5'] = 'Name of Work: MDR Route'
    ws['A6'] = 'Contract No: 3171/Mkg/2026/Town2'
    ws['A9'] = 'This BOQ template must not be modified/replaced by the bidder else liable to be rejected.'
    headers = ['Sl. No.', 'Item Description', 'Item Code / Make', 'Quantity', 'Units',
               'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'H7',
               'BASIC RATE In Figures To be entered by the Bidder', 'TOTAL AMOUNT including taxes', 'TOTAL AMOUNT In Words']
    for idx, h in enumerate(headers, start=1):
        ws.cell(11, idx, h)
    # Mimic column numbering jump 1..5, 7, 12, 13
    col_nums = [1, 2, 3, 4, 5, None, None, None, None, None, None, None, 7, 12, 13]
    for idx, n in enumerate(col_nums, start=1):
        if n is not None:
            ws.cell(12, idx, n)
    for col_letter in ['F', 'G', 'H', 'I', 'J', 'K', 'L']:
        ws.column_dimensions[col_letter].hidden = True

    ws.cell(14, 1, '1.01')
    ws.cell(14, 2, 'TOWN II')
    ws.cell(14, 3, 'item1')
    ws.cell(14, 4, 1.00)
    ws.cell(14, 5, 'Trip Basis')
    ws.cell(14, 14, 0.00)
    ws.cell(14, 15, 'INR Zero Only')

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_domain_router_preserves_construction_and_routes_transport():
    router = DomainRouter(model_dir='trained_models')
    c_res = router.route_and_predict('construction', {
        'project_type': 'residential',
        'total_area_sqft': 1500,
        'num_workers': 10,
        'planned_duration_days': 180,
    })
    assert c_res['tender_type'] == 'construction'
    assert 'predicted_cost' in c_res

    g_res = router.route_and_predict('generic_service', {})
    assert g_res['tender_type'] == 'generic_service'
    assert g_res['status'] == 'NEEDS_USER_INPUT'


def test_implied_department_rate_and_extension_ceiling():
    engine = TransportRatePredictor(model_dir='non_existent_dir')
    implied = engine.compute_implied_department_rates(
        tender_value_inr=1_600_000,
        contract_duration_years=2.0,
        extension_max_pct=25.0,
    )
    assert implied['max_extended_contract_value_inr'] == 2_000_000.0
    rates = {row['trips_per_day']: row['implied_rate_per_trip_inr'] for row in implied['sensitivity']}
    assert round(rates[1.0], 2) == 2191.78
    assert round(rates[2.0], 2) == 1095.89


def test_missing_input_guardrail_refuses_to_hallucinate():
    engine = TransportRatePredictor(model_dir='non_existent_dir')
    res = engine.estimate(
        operational_inputs={'diesel_price_per_liter': 95.0, 'route_distance_km': 0},
        financials={'tender_value_inr': 1_600_000, 'emd_amount_inr': 20_000, 'security_deposit_inr': 50_000},
    )
    assert res['status'] == 'NEEDS_USER_INPUT'
    assert res['confidence'] == 'LOW'
    assert res['predicted_rate_per_trip_inr'] is None
    assert 'route_distance_km' in res['missing_required_inputs']
    assert 'trips_per_day' in res['missing_required_inputs']
    assert 'vehicle_mileage_kmpl' in res['missing_required_inputs']


def test_bottom_up_opex_and_working_capital_cash_flow():
    engine = TransportRatePredictor(model_dir='non_existent_dir')
    res = engine.estimate(
        operational_inputs={
            'route_distance_km': 42.0,
            'trips_per_day': 1.0,
            'diesel_price_per_liter': 94.5,
            'vehicle_mileage_kmpl': 9.5,
            'driver_monthly_wage': 20000,
            'helper_monthly_wage': 14000,
            'loader_cost_per_trip': 150,
            'toll_per_trip': 0,
            'monthly_maintenance_inr': 6000,
            'tyre_cost_per_km': 1.5,
            'motor_insurance_annual_inr': 28000,
            'transit_insurance_annual_inr': 12000,
            'road_tax_fc_permit_annual_inr': 18000,
            'vehicle_emi_or_depr_monthly_inr': 28000,
            'puf_fabrication_cost_inr': 180000,
            'gps_branding_mailbox_fssai_cost_inr': 15000,
            'epf_esi_applicable': True,
            'target_margin_pct': 12.0,
        },
        financials={
            'tender_value_inr': 1_600_000,
            'emd_amount_inr': 20_000,
            'security_deposit_inr': 50_000,
            'stamp_paper_inr': 500,
            'indemnity_bond_inr': 500,
            'associate_member_fee_inr': 100,
            'sd_refund_hold_months': 6,
        },
        boq_metadata={'primary_units': 'Trip Basis', 'tax_column_ambiguous': True},
    )
    assert res['status'] == 'OK'
    tiers = res['recommended_bid_tiers_inr']
    assert res['break_even_rate_per_trip_inr'] < tiers['low_margin_bid'] < tiers['fair_margin_bid'] < tiers['safe_margin_bid']
    wc = res['working_capital_summary']
    assert wc['emd_at_bid_inr'] == 20_000.0
    assert wc['sd_total_required_inr'] == 50_000.0
    assert wc['sd_balance_due_within_15_days_inr'] == 30_000.0
    assert wc['stamp_and_membership_fees_inr'] == 1_100.0
    assert wc['sd_refund_hold_months_post_contract'] == 6


def test_readonly_boq_parser_and_contradiction_auditor():
    boq_bytes = _build_sample_boq_xlsx_bytes()
    boq = parse_boq_excel(boq_bytes, 'BOQ_891794.xlsx')
    assert boq['contract_no'] == '3171/Mkg/2026/Town2'
    assert boq['primary_units'] == 'Trip Basis'
    assert boq['primary_quantity'] == 1.0
    assert boq['tax_column_ambiguous'] is True
    assert boq['locked_template'] is True
    assert 6 in boq['skipped_column_indices']

    portal = parse_portal_metadata(SAMPLE_PORTAL_TEXT)
    assert portal['tender_value_inr'] == 1_600_000.0
    assert portal['emd_amount_inr'] == 20_000.0
    assert portal['pincode'] == '629003'

    pdf = parse_tender_pdf_text(SAMPLE_TAMIL_ENGLISH_PDF_TEXT)
    assert pdf['contract_duration_years'] == 2.0
    assert len(pdf['penalties']) >= 10

    audit = audit_tender(portal, boq, pdf)
    codes = {d['code'] for d in audit['discrepancies']}
    expected_codes = {
        'EMD_AMOUNT_MISMATCH',
        'EXPERIENCE_DURATION_MISMATCH',
        'VEHICLE_AGE_LIMIT_MISMATCH',
        'PUF_INSPECTION_TIMING_CONFLICT',
        'EMD_EXEMPTION_EBG_CONFLICT',
        'PERIOD_OF_WORK_PORTAL_NA',
        'OWNER_VS_COMPANY_ELIGIBILITY',
        'FORM2_CHECKLIST_GAPS',
        'BOQ_HIDDEN_TAX_COLUMN_AMBIGUITY',
        'DISQUALIFYING_OPERATIONAL_TRAPS',
        'PORTAL_FIELDS_INCOMPLETE',
    }
    assert expected_codes.issubset(codes)
    assert len(audit['pre_bid_questions']) >= 10


def test_tenders_api_parse_price_and_isolation(tmp_path):
    app = create_app(config_overrides={
        'SQLALCHEMY_DATABASE_URI': f"sqlite:///{tmp_path / 'test.db'}",
        'TESTING': True,
        'WTF_CSRF_ENABLED': False,
    })
    client_a = app.test_client()
    client_b = app.test_client()

    # Register User A
    assert client_a.post('/api/auth/register', json={
        'email': 'fleet_a@aavin-contractor.in',
        'password': 'StrongPassword123',
        'full_name': 'Fleet Alpha',
    }).status_code == 201

    boq_bytes = _build_sample_boq_xlsx_bytes()
    resp = client_a.post('/api/tenders/parse', data={
        'tender_type': 'transport_rate_contract',
        'portal_text': SAMPLE_PORTAL_TEXT,
        'pdf_text': SAMPLE_TAMIL_ENGLISH_PDF_TEXT,
        'boq_file': (io.BytesIO(boq_bytes), 'BOQ_891794.xlsx'),
    }, content_type='multipart/form-data')
    assert resp.status_code == 201
    payload = resp.get_json()
    tender_id = payload['tender_id']
    assert payload['pricing']['status'] == 'NEEDS_USER_INPUT'
    assert payload['audit']['high_severity_count'] >= 7

    # Recalculate with operational inputs
    price_resp = client_a.post(f'/api/tenders/{tender_id}/price', json={
        'route_distance_km': 45,
        'trips_per_day': 1,
        'diesel_price_per_liter': 95,
        'vehicle_mileage_kmpl': 9,
        'driver_monthly_wage': 20000,
    })
    assert price_resp.status_code == 200
    assert price_resp.get_json()['pricing']['status'] == 'OK'

    # User B must not access or delete User A's tender
    assert client_b.post('/api/auth/register', json={
        'email': 'fleet_b@aavin-contractor.in',
        'password': 'StrongPassword123',
        'full_name': 'Fleet Beta',
    }).status_code == 201
    assert client_b.get(f'/api/tenders/{tender_id}').status_code == 403
    assert client_b.delete(f'/api/tenders/{tender_id}').status_code == 403

    # Non-admin cannot post historical L1 awards
    award_payload = {
        'authority': 'Kanyakumari DCMPU',
        'district': 'Kanyakumari',
        'route_name': 'TOWN II',
        'route_distance_km': 42,
        'diesel_price_at_bid': 94.5,
        'awarded_l1_rate_per_trip': 2100,
        'awarded_year': 2025,
    }
    assert client_a.post('/api/tenders/awards', json=award_payload).status_code == 401
    stats_resp = client_a.get('/api/tenders/awards/stats')
    assert stats_resp.status_code == 200
    assert stats_resp.get_json()['award_count'] == 0

    # User A can export branded Audit PDF and delete their own tender
    pdf_resp = client_a.get(f'/api/tenders/{tender_id}/export/pdf?company_name=Alpha+Logistics')
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == 'application/pdf'
    assert pdf_resp.data.startswith(b'%PDF-')
    assert client_b.get(f'/api/tenders/{tender_id}/export/pdf').status_code == 403

    assert client_a.delete(f'/api/tenders/{tender_id}').status_code == 200


def test_pdf_quality_detector_flags_scanned_and_legacy_tamil_fonts():
    assert assess_pdf_text_quality('   ')['extraction_quality'] == 'EMPTY_SCANNED_PDF'
    garbled = 'ŠäபைனÜ ‚…¶ : ஒÜபÛதÜ®ãˆ 2026-2028 Š€ேயாக வ‰ÚதடÝ ¤†Ü‚டÜபØட'
    assert assess_pdf_text_quality(garbled)['extraction_quality'] == 'LEGACY_FONT_GARBLED'
    assert assess_pdf_text_quality(SAMPLE_TAMIL_ENGLISH_PDF_TEXT)['extraction_quality'] == 'OK'
