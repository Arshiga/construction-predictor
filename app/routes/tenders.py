"""
API endpoints for Transport & Service Rate-Contract Tenders:
- Multi-input ingestion (Portal Metadata, Read-Only Excel BOQ, Bilingual Tamil+English PDF)
- Automated Cross-Source Discrepancy & Pre-Bid Audit
- Bottom-up OPEX & Working-Capital Rate Pricing with Missing-Input Guardrails
"""

import json
import logging
import os
from flask import Blueprint, jsonify, request, send_file, session
import pandas as pd
from app import db, limiter
from app.ml.predictor import DomainRouter
from app.models.database import (
    HistoricalTransportAward,
    RouteOperationalInput,
    Tender,
    TenderDiscrepancy,
    TenderFinancial,
    TenderPenalty,
    TenderRequirement,
)
from app.routes.admin import admin_required
from app.routes.auth import get_current_user, is_admin_session, login_required
from app.services.auditor import audit_tender
from app.services.pdf_generator import pdf_generator
from app.services.tender_parsers import (
    extract_pdf_bundle,
    parse_boq_excel,
    parse_boq_metadata_dict,
    parse_portal_metadata,
    parse_tender_pdf_text,
)

bp = Blueprint('tenders', __name__, url_prefix='/api/tenders')
logger = logging.getLogger(__name__)

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'trained_models')
domain_router = DomainRouter(model_dir=MODEL_DIR)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
ALLOWED_BOQ_EXTS = {'xlsx', 'xlsm', 'xls'}
ALLOWED_PDF_EXTS = {'pdf'}


def _record_guest_tender(tender_id: int):
    guest_ids = list(session.get('guest_tender_ids', []))
    if tender_id not in guest_ids:
        guest_ids.append(tender_id)
    session['guest_tender_ids'] = guest_ids[-20:]


def _can_access_tender(tender: Tender) -> bool:
    if is_admin_session():
        return True
    user = get_current_user()
    if tender.user_id is not None:
        return bool(user and tender.user_id == user.id)
    return tender.id in session.get('guest_tender_ids', [])


def _read_uploaded_file(file_storage, allowed_exts):
    if not file_storage or not file_storage.filename:
        return None, None
    ext = file_storage.filename.rsplit('.', 1)[-1].lower() if '.' in file_storage.filename else ''
    if ext not in allowed_exts:
        return None, f"Unsupported file extension '.{ext}'. Allowed: {', '.join(sorted(allowed_exts))}"
    data = file_storage.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        return None, f"File exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB"
    return data, None


@bp.route('/parse', methods=['POST'])
@limiter.limit("20 per minute")
def parse_and_audit_tender():
    """Ingest Portal + BOQ + PDF inputs, run Contradiction Audit, persist normalized tables, and price."""
    if request.is_json:
        body = request.get_json() or {}
        tender_type = body.get('tender_type', 'transport_rate_contract')
        portal_raw = body.get('portal') or body.get('portal_text') or {}
        boq_raw = body.get('boq') or {}
        pdf_text = body.get('pdf_text') or ''
        operational_inputs = body.get('operational_inputs') or {}
    else:
        tender_type = request.form.get('tender_type', 'transport_rate_contract')
        portal_text = request.form.get('portal_text', '')
        portal_json = request.form.get('portal_json', '')
        if portal_json:
            try:
                portal_raw = json.loads(portal_json)
            except ValueError:
                return jsonify({'error': 'Invalid portal_json'}), 400
        else:
            portal_raw = portal_text

        boq_json = request.form.get('boq_json', '')
        if boq_json:
            try:
                boq_raw = json.loads(boq_json)
            except ValueError:
                return jsonify({'error': 'Invalid boq_json'}), 400
        else:
            boq_raw = {}

        pdf_text = request.form.get('pdf_text', '')
        op_json = request.form.get('operational_inputs', '')
        if op_json:
            try:
                operational_inputs = json.loads(op_json)
            except ValueError:
                return jsonify({'error': 'Invalid operational_inputs JSON'}), 400
        else:
            operational_inputs = {}

        boq_file = request.files.get('boq_file')
        if boq_file and boq_file.filename:
            boq_bytes, err = _read_uploaded_file(boq_file, ALLOWED_BOQ_EXTS)
            if err:
                return jsonify({'error': err}), 400
            try:
                boq_parsed_file = parse_boq_excel(boq_bytes, boq_file.filename)
            except Exception as exc:
                logger.warning("BOQ Excel parse error: %s", exc)
                return jsonify({'error': 'Could not read Excel BOQ file. Ensure it is a valid .xlsx/.xlsm/.xls workbook.'}), 400
        else:
            boq_parsed_file = None

        pdf_file = request.files.get('pdf_file')
        pdf_extraction_meta = None
        if pdf_file and pdf_file.filename:
            pdf_bytes, err = _read_uploaded_file(pdf_file, ALLOWED_PDF_EXTS)
            if err:
                return jsonify({'error': err}), 400
            try:
                bundle = extract_pdf_bundle(pdf_bytes)
                pdf_extraction_meta = {
                    'page_count': bundle['page_count'],
                    'extraction_quality': bundle['extraction_quality'],
                    'warning': bundle['warning'],
                }
                pdf_text = f"{pdf_text}\n{bundle['text']}".strip()
            except Exception as exc:
                logger.warning("PDF parse error: %s", exc)
                return jsonify({'error': 'Could not extract text from PDF file.'}), 400
    if request.is_json:
        boq_parsed_file = None
        pdf_extraction_meta = None

    portal = parse_portal_metadata(portal_raw)
    boq = boq_parsed_file if boq_parsed_file is not None else parse_boq_metadata_dict(boq_raw)
    pdf = parse_tender_pdf_text(pdf_text)

    if tender_type not in domain_router.SUPPORTED_TYPES:
        return jsonify({'error': f"Unsupported tender_type: {tender_type}"}), 400

    audit = audit_tender(portal, boq, pdf)

    # Resolve merged financial snapshot (preserving raw discrepancy visibility)
    emd_primary = portal.get('emd_amount_inr') or pdf.get('emd_annex1_3_inr') or pdf.get('emd_clause63_inr')
    duration_years = pdf.get('contract_duration_years') or (
        round(portal['period_of_work_days'] / 365.0, 2) if portal.get('period_of_work_days') else 2.0
    )
    ext_pct = pdf.get('extension_max_pct') or 25.0

    financial_payload = {
        'tender_value_inr': portal.get('tender_value_inr'),
        'emd_amount_inr': emd_primary,
        'emd_alt_amount_inr': pdf.get('emd_clause63_inr'),
        'emd_fee_type': portal.get('emd_fee_type'),
        'emd_exemption_allowed': portal.get('emd_exemption_allowed'),
        'ebg_required': portal.get('ebg_required'),
        'min_direct_emd_inr': portal.get('min_direct_emd_inr'),
        'security_deposit_inr': pdf.get('security_deposit_inr') or 50000.0,
        'sd_balance_due_inr': pdf.get('sd_balance_due_inr'),
        'sd_due_days': pdf.get('sd_due_days') or 15,
        'sd_refund_hold_months': pdf.get('sd_refund_hold_months') or 6,
        'sd_interest_rate_pct': 0.0,
        'stamp_paper_inr': pdf.get('stamp_paper_inr') or 500.0,
        'indemnity_bond_inr': pdf.get('indemnity_bond_inr') or 500.0,
        'associate_member_fee_inr': pdf.get('associate_member_fee_inr') or 100.0,
        'billing_cycle': pdf.get('billing_cycle') or 'Fortnightly (1st & 16th)',
        'billing_payout_working_days': pdf.get('billing_payout_working_days') or 5,
        'diesel_escalation_clause': pdf.get('diesel_escalation_clause'),
        'gst_inclusive_flag': None if boq.get('tax_column_ambiguous') else True,
    }

    # Persist normalized records
    user = get_current_user()
    tender = Tender(
        user_id=user.id if user else None,
        tender_type=tender_type,
        tender_ref_no=portal.get('tender_ref_no'),
        contract_no=boq.get('contract_no'),
        title=(portal.get('title') or boq.get('name_of_work') or 'Untitled Tender')[:250],
        work_description=portal.get('work_description'),
        inviting_authority=boq.get('inviting_authority'),
        product_category=portal.get('product_category'),
        sub_category=portal.get('sub_category'),
        contract_type=portal.get('contract_type'),
        tenderer_class=portal.get('tenderer_class'),
        location=portal.get('location'),
        pincode=portal.get('pincode'),
        bid_validity_days=portal.get('bid_validity_days'),
        period_of_work_days=portal.get('period_of_work_days'),
        contract_duration_years=duration_years,
        extension_max_pct=ext_pct,
        allow_nda=portal.get('allow_nda'),
        allow_preferential=portal.get('allow_preferential'),
        loa_loi_flag=portal.get('loa_loi_flag'),
        critical_dates=portal.get('critical_dates') or {},
        boq_metadata=boq,
        raw_sources={'portal': portal, 'boq': boq, 'pdf_summary': {k: v for k, v in pdf.items() if k not in {'requirements', 'penalties'}}},
    )
    db.session.add(tender)
    db.session.flush()

    db.session.add(TenderFinancial(tender_id=tender.id, **financial_payload))
    for req in pdf.get('requirements', []):
        db.session.add(TenderRequirement(tender_id=tender.id, **req))
    for pen in pdf.get('penalties', []):
        db.session.add(TenderPenalty(tender_id=tender.id, **pen))
    for disc in audit['discrepancies']:
        db.session.add(TenderDiscrepancy(tender_id=tender.id, **disc))

    if operational_inputs:
        db.session.add(_build_route_input(tender.id, operational_inputs, boq))

    db.session.commit()
    if not user:
        _record_guest_tender(tender.id)

    pricing = domain_router.route_and_predict(
        tender_type,
        {
            'operational_inputs': operational_inputs,
            'financials': financial_payload,
            'boq_metadata': boq,
            'contract_duration_years': duration_years,
            'extension_max_pct': ext_pct,
        },
    )

    return jsonify({
        'tender_id': tender.id,
        'tender': tender.to_dict(),
        'portal': portal,
        'boq': boq,
        'pdf_extraction': pdf_extraction_meta or {
            'extraction_quality': pdf.get('extraction_quality', 'OK'),
            'warning': pdf.get('extraction_warning'),
        },
        'financials': financial_payload,
        'requirements': pdf.get('requirements', []),
        'penalties': pdf.get('penalties', []),
        'audit': audit,
        'pricing': pricing,
    }), 201


def _build_route_input(tender_id: int, op: dict, boq: dict) -> RouteOperationalInput:
    items = boq.get('items') or []
    route_name = op.get('route_name') or (items[0].get('description') if items else None)
    return RouteOperationalInput(
        tender_id=tender_id,
        route_name=route_name,
        route_distance_km=op.get('route_distance_km'),
        trips_per_day=op.get('trips_per_day'),
        shift_mode=op.get('shift_mode'),
        operating_days_per_year=int(op.get('operating_days_per_year') or 365),
        payload_tons=op.get('payload_tons'),
        crates_per_trip=op.get('crates_per_trip'),
        stops_count=op.get('stops_count'),
        diesel_price_per_liter=op.get('diesel_price_per_liter'),
        vehicle_mileage_kmpl=op.get('vehicle_mileage_kmpl'),
        driver_monthly_wage=op.get('driver_monthly_wage'),
        helper_monthly_wage=op.get('helper_monthly_wage'),
        loader_cost_per_trip=op.get('loader_cost_per_trip', 0.0),
        toll_per_trip=op.get('toll_per_trip', 0.0),
        monthly_maintenance_inr=op.get('monthly_maintenance_inr'),
        tyre_cost_per_km=op.get('tyre_cost_per_km'),
        motor_insurance_annual_inr=op.get('motor_insurance_annual_inr'),
        transit_insurance_annual_inr=op.get('transit_insurance_annual_inr'),
        road_tax_fc_permit_annual_inr=op.get('road_tax_fc_permit_annual_inr'),
        vehicle_emi_or_depr_monthly_inr=op.get('vehicle_emi_or_depr_monthly_inr'),
        working_capital_interest_pct=op.get('working_capital_interest_pct', 12.0),
        billing_delay_days=int(op.get('billing_delay_days') or 20),
        epf_esi_applicable=bool(op.get('epf_esi_applicable', True)),
        puf_fabrication_cost_inr=op.get('puf_fabrication_cost_inr', 0.0),
        gps_branding_mailbox_fssai_cost_inr=op.get('gps_branding_mailbox_fssai_cost_inr', 0.0),
        target_margin_pct=op.get('target_margin_pct', 12.0),
    )


@bp.route('/<int:tender_id>/price', methods=['POST'])
@limiter.limit("30 per minute")
def price_tender(tender_id: int):
    """Run or recalculate pricing for an existing tender using user-supplied operational inputs."""
    tender = db.session.get(Tender, tender_id)
    if not tender:
        return jsonify({'error': 'Tender not found'}), 404
    if not _can_access_tender(tender):
        return jsonify({'error': 'Forbidden'}), 403

    op_inputs = request.get_json() or {}
    boq = tender.boq_metadata or {}
    fin = tender.financials.to_dict() if tender.financials else {}

    route_row = _build_route_input(tender.id, op_inputs, boq)
    db.session.add(route_row)
    db.session.commit()

    pricing = domain_router.route_and_predict(
        tender.tender_type,
        {
            'operational_inputs': op_inputs,
            'financials': fin,
            'boq_metadata': boq,
            'contract_duration_years': tender.contract_duration_years or 2.0,
            'extension_max_pct': tender.extension_max_pct or 25.0,
        },
    )
    return jsonify({'tender_id': tender.id, 'pricing': pricing}), 200


@bp.route('', methods=['GET'])
@login_required
def list_tenders():
    """List tenders owned by the signed-in user."""
    user = get_current_user()
    query = Tender.query
    if not is_admin_session():
        query = query.filter_by(user_id=user.id)
    rows = query.order_by(Tender.created_at.desc()).limit(50).all()
    return jsonify([t.to_dict() for t in rows]), 200


@bp.route('/<int:tender_id>', methods=['GET'])
def get_tender_detail(tender_id: int):
    """Return full normalized tender details, discrepancies, requirements, and penalties."""
    tender = db.session.get(Tender, tender_id)
    if not tender:
        return jsonify({'error': 'Tender not found'}), 404
    if not _can_access_tender(tender):
        return jsonify({'error': 'Forbidden'}), 403

    return jsonify({
        'tender': tender.to_dict(),
        'financials': tender.financials.to_dict() if tender.financials else {},
        'requirements': [r.to_dict() for r in tender.requirements],
        'penalties': [p.to_dict() for p in tender.penalties],
        'discrepancies': [d.to_dict() for d in tender.discrepancies],
        'route_inputs': [ri.to_dict() for ri in tender.route_inputs],
    }), 200


@bp.route('/<int:tender_id>', methods=['DELETE'])
def delete_tender(tender_id: int):
    """Delete a tender owned by the signed-in user or guest session."""
    tender = db.session.get(Tender, tender_id)
    if not tender:
        return jsonify({'error': 'Tender not found'}), 404
    if not _can_access_tender(tender):
        return jsonify({'error': 'Forbidden'}), 403

    db.session.delete(tender)
    db.session.commit()
    return jsonify({'success': True}), 200


@bp.route('/<int:tender_id>/export/pdf', methods=['GET'])
def export_tender_pdf(tender_id: int):
    """Export a Transport Rate-Contract Tender Audit & Bid Report as PDF."""
    tender = db.session.get(Tender, tender_id)
    if not tender:
        return jsonify({'error': 'Tender not found'}), 404
    if not _can_access_tender(tender):
        return jsonify({'error': 'Forbidden'}), 403

    fin = tender.financials.to_dict() if tender.financials else {}
    boq = tender.boq_metadata or {}
    op = tender.route_inputs[-1].to_dict() if tender.route_inputs else {}
    pricing = domain_router.route_and_predict(
        tender.tender_type,
        {
            'operational_inputs': op,
            'financials': fin,
            'boq_metadata': boq,
            'contract_duration_years': tender.contract_duration_years or 2.0,
            'extension_max_pct': tender.extension_max_pct or 25.0,
        },
    )

    user = get_current_user()
    company_name = (
        request.args.get('company_name', '').strip()[:120]
        or (user.company_name if user and user.company_name else 'Construction Cost Predictor')
    )
    contact_info = request.args.get('contact_info', '').strip()[:200]

    pdf_buffer = pdf_generator.generate_transport_tender_report(
        {
            'tender': tender.to_dict(),
            'financials': fin,
            'pricing': pricing,
            'discrepancies': [d.to_dict() for d in tender.discrepancies],
            'penalties': [p.to_dict() for p in tender.penalties],
        },
        company_name=company_name,
        contact_info=contact_info,
    )
    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f"tender_audit_bid_report_{tender_id}.pdf",
    )


@bp.route('/awards/stats', methods=['GET'])
def award_training_stats():
    """Return count of real historical transport L1 awards and ML training readiness."""
    count = HistoricalTransportAward.query.count()
    return jsonify({
        'award_count': count,
        'min_required_for_ml': domain_router.transport_predictor.MIN_ML_TRAINING_ROWS,
        'ml_loaded': domain_router.transport_predictor.ml_loaded,
    }), 200


@bp.route('/awards', methods=['POST'])
@admin_required
def add_historical_award():
    """Record a verified historical L1 transport award and retrain ML when threshold is reached."""
    data = request.get_json() or {}
    required = ['authority', 'district', 'route_name', 'route_distance_km', 'diesel_price_at_bid', 'awarded_l1_rate_per_trip', 'awarded_year']
    missing = [k for k in required if k not in data]
    if missing:
        return jsonify({'error': f'Missing required fields: {missing}'}), 400

    try:
        route_km = float(data['route_distance_km'])
        diesel = float(data['diesel_price_at_bid'])
        rate = float(data['awarded_l1_rate_per_trip'])
        year = int(data['awarded_year'])
        if route_km <= 0 or diesel <= 0 or rate <= 0:
            return jsonify({'error': 'Numeric distance, diesel price, and awarded rate must be positive'}), 400
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid numeric value in award payload'}), 400

    award = HistoricalTransportAward(
        tender_ref_no=str(data.get('tender_ref_no') or '')[:120] or None,
        authority=str(data['authority']).strip()[:250],
        district=str(data['district']).strip()[:120],
        route_name=str(data['route_name']).strip()[:150],
        contract_duration_years=float(data.get('contract_duration_years', 2.0)),
        tender_value_inr=float(data['tender_value_inr']) if data.get('tender_value_inr') else None,
        route_distance_km=route_km,
        trips_per_day=float(data.get('trips_per_day', 1.0)),
        payload_tons=float(data.get('payload_tons', 2.5)),
        puf_required=bool(data.get('puf_required', True)),
        diesel_price_at_bid=diesel,
        awarded_l1_rate_per_trip=rate,
        awarded_year=year,
        num_bidders=int(data['num_bidders']) if data.get('num_bidders') else None,
    )
    db.session.add(award)
    db.session.commit()

    train_status = None
    all_awards = HistoricalTransportAward.query.all()
    if len(all_awards) >= domain_router.transport_predictor.MIN_ML_TRAINING_ROWS:
        df = pd.DataFrame([{
            'contract_duration_years': a.contract_duration_years,
            'tender_value_inr': a.tender_value_inr or 0.0,
            'route_distance_km': a.route_distance_km,
            'trips_per_day': a.trips_per_day,
            'payload_tons': a.payload_tons,
            'diesel_price_at_bid': a.diesel_price_at_bid,
            'puf_required': a.puf_required,
            'authority': a.authority,
            'district': a.district,
            'awarded_l1_rate_per_trip': a.awarded_l1_rate_per_trip,
        } for a in all_awards])
        train_status = domain_router.transport_predictor.train_from_awards(df)

    return jsonify({
        'success': True,
        'award_id': award.id,
        'total_awards': len(all_awards),
        'ml_training': train_status,
    }), 201
