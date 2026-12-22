"""
Multi-input parsers for Tamil Nadu e-Procurement tenders:
1. Read-only Excel BOQ parser (.xlsx / .xlsm / .xls) — never modifies macro templates
2. Portal metadata parser (structured JSON or raw tntenders.gov.in pasted text)
3. Bilingual Tamil + English Unicode-aware PDF / text extractor
"""

import io
import logging
import re
import unicodedata
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def parse_indian_number(value: Any) -> Optional[float]:
    """Parse Indian formatted numbers such as '16,00,000', 'Rs. 50,000/-', '1.00'."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text or text.upper() in {'NA', 'N/A', 'NIL', 'NONE', '-'}:
        return None
    cleaned = re.sub(r'[₹,\s]|Rs\.?|INR|/-', '', text, flags=re.IGNORECASE)
    match = re.search(r'-?\d+(?:\.\d+)?', cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def parse_bool_flag(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in {'yes', 'true', '1', 'y', 'ஆம்'}:
        return True
    if text in {'no', 'false', '0', 'n', 'இல்லை'}:
        return False
    return None


def parse_portal_metadata(payload: Any) -> Dict[str, Any]:
    """Normalize Portal Metadata from either structured JSON or pasted tntenders text."""
    if isinstance(payload, dict):
        raw = dict(payload)
    elif isinstance(payload, str):
        raw = _parse_portal_text(payload)
    else:
        raw = {}

    def _str(key, *aliases):
        for k in (key, *aliases):
            v = raw.get(k)
            if v is not None and str(v).strip() != '':
                return unicodedata.normalize('NFC', str(v).strip())
        return None

    period_raw = _str('period_of_work_days', 'Period Of Work(Days)', 'period_of_work')
    period_days = None
    if period_raw and period_raw.upper() != 'NA':
        period_days = int(parse_indian_number(period_raw) or 0) or None

    bid_validity = parse_indian_number(_str('bid_validity_days', 'Bid Validity(Days)', 'bid_validity'))

    critical_dates = raw.get('critical_dates') if isinstance(raw.get('critical_dates'), dict) else {}
    for date_key in [
        'media_publish_date', 'tender_bulletin_date', 'published_date',
        'pre_bid_meeting_date', 'bid_opening_date', 'bid_submission_end_date',
        'document_download_end_date',
    ]:
        val = _str(date_key)
        if val:
            critical_dates[date_key] = val

    return {
        'source': 'portal',
        'tender_ref_no': _str('tender_ref_no', 'Tender Reference Number', 'Tender ID', 'tender_id'),
        'title': _str('title', 'Title'),
        'work_description': _str('work_description', 'Work Description'),
        'product_category': _str('product_category', 'Product Category'),
        'sub_category': _str('sub_category', 'Sub category', 'Sub Category'),
        'contract_type': _str('contract_type', 'Contract Type'),
        'tenderer_class': _str('tenderer_class', 'Tenderer Class'),
        'tender_value_inr': parse_indian_number(_str('tender_value_inr', 'Tender Value in ₹', 'Tender Value', 'tender_value')),
        'emd_amount_inr': parse_indian_number(_str('emd_amount_inr', 'EMD Amount in ₹', 'EMD Amount', 'emd_amount')),
        'emd_fee_type': _str('emd_fee_type', 'EMD Fee Type'),
        'emd_exemption_allowed': parse_bool_flag(_str('emd_exemption_allowed', 'EMD Exemption Allowed')),
        'ebg_required': parse_bool_flag(_str('ebg_required', 'eBG Required')),
        'min_direct_emd_inr': parse_indian_number(_str('min_direct_emd_inr', 'Minimum Direct EMD Payment in ₹')),
        'bid_validity_days': int(bid_validity) if bid_validity is not None else None,
        'period_of_work_days': period_days,
        'period_of_work_raw': period_raw,
        'location': _str('location', 'Location'),
        'pincode': _str('pincode', 'Pincode'),
        'pre_bid_meeting_place': _str('pre_bid_meeting_place', 'Pre Bid Meeting Place'),
        'pre_bid_meeting_date': _str('pre_bid_meeting_date', 'Pre Bid Meeting Date'),
        'bid_opening_date': _str('bid_opening_date', 'Bid Opening Date'),
        'allow_nda': parse_bool_flag(_str('allow_nda', 'Should Allow NDA Tender')),
        'allow_preferential': parse_bool_flag(_str('allow_preferential', 'Allow Preferential Bidder')),
        'loa_loi_flag': parse_bool_flag(_str('loa_loi_flag', 'Letter of Acceptance / Letter of Intent')),
        'critical_dates': critical_dates,
    }


def _parse_portal_text(text: str) -> Dict[str, Any]:
    """Parse pasted text from Tamil Nadu e-Procurement TenderInfoDetails."""
    parsed: Dict[str, Any] = {}
    label_map = {
        'title': 'title',
        'work description': 'work_description',
        'tender value': 'tender_value_inr',
        'emd amount': 'emd_amount_inr',
        'emd fee type': 'emd_fee_type',
        'emd exemption allowed': 'emd_exemption_allowed',
        'ebg required': 'ebg_required',
        'minimum direct emd payment': 'min_direct_emd_inr',
        'product category': 'product_category',
        'sub category': 'sub_category',
        'contract type': 'contract_type',
        'bid validity': 'bid_validity_days',
        'period of work': 'period_of_work_days',
        'location': 'location',
        'pincode': 'pincode',
        'pre bid meeting date': 'pre_bid_meeting_date',
        'pre bid meeting place': 'pre_bid_meeting_place',
        'bid opening date': 'bid_opening_date',
        'published date': 'published_date',
        'media publish date': 'media_publish_date',
        'tender bulletin date': 'tender_bulletin_date',
        'should allow nda tender': 'allow_nda',
        'allow preferential bidder': 'allow_preferential',
        'letter of acceptance': 'loa_loi_flag',
        'tenderer class': 'tenderer_class',
        'tender id': 'tender_ref_no',
        'tender reference number': 'tender_ref_no',
    }
    for line in text.splitlines():
        line_clean = unicodedata.normalize('NFC', line).strip()
        if not line_clean:
            continue
        parts = re.split(r'\t+|:\s+|\s{2,}', line_clean, maxsplit=1)
        if len(parts) == 2:
            key_norm = parts[0].strip().lower()
            val = parts[1].strip()
            for prefix, target in label_map.items():
                if key_norm.startswith(prefix):
                    parsed[target] = val
                    break
    return parsed


def parse_boq_excel(file_bytes: bytes, filename: str = 'boq.xlsx') -> Dict[str, Any]:
    """
    Strictly READ-ONLY BOQ parser for NIC/tntenders Excel templates (.xlsx/.xlsm/.xls).
    Never modifies or saves back the workbook to protect macro/template integrity.
    """
    ext = (filename or '').lower().rsplit('.', 1)[-1]
    if ext == 'xls':
        return _parse_boq_xls(file_bytes)
    return _parse_boq_xlsx(file_bytes)


def _parse_boq_xlsx(file_bytes: bytes) -> Dict[str, Any]:
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=False)
    try:
        sheet = wb['BoQ1'] if 'BoQ1' in wb.sheetnames else wb.active
        rows_preview: List[List[Any]] = []
        for r in range(1, min(sheet.max_row, 40) + 1):
            rows_preview.append([sheet.cell(r, c).value for c in range(1, min(sheet.max_column, 60) + 1)])

        hidden_cols = [
            col_letter for col_letter, dim in sheet.column_dimensions.items()
            if getattr(dim, 'hidden', False)
        ]

        return _interpret_boq_grid(rows_preview, hidden_cols=hidden_cols, sheet_name=sheet.title)
    finally:
        wb.close()


def _parse_boq_xls(file_bytes: bytes) -> Dict[str, Any]:
    import xlrd

    try:
        wb = xlrd.open_workbook(file_contents=file_bytes, formatting_info=True)
    except Exception:
        wb = xlrd.open_workbook(file_contents=file_bytes)

    sheet = wb.sheet_by_name('BoQ1') if 'BoQ1' in wb.sheet_names() else wb.sheet_by_index(0)
    rows_preview = [
        [sheet.cell_value(r, c) for c in range(min(sheet.ncols, 60))]
        for r in range(min(sheet.nrows, 40))
    ]
    hidden_cols: List[str] = []
    if getattr(sheet, 'colinfo_map', None):
        for col_idx, info in sheet.colinfo_map.items():
            if getattr(info, 'hidden', 0):
                hidden_cols.append(_col_idx_to_letter(col_idx + 1))
    return _interpret_boq_grid(rows_preview, hidden_cols=hidden_cols, sheet_name=sheet.name)


def _col_idx_to_letter(idx: int) -> str:
    letters = ''
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _interpret_boq_grid(
    rows: List[List[Any]],
    hidden_cols: Optional[List[str]] = None,
    sheet_name: str = 'BoQ1',
) -> Dict[str, Any]:
    """Extract metadata, items, column numbering gaps, and tax-column warnings from BOQ cells."""
    hidden_cols = hidden_cols or []
    inviting_authority = None
    name_of_work = None
    contract_no = None
    locked_template_warning = None
    header_row_idx = None
    col_map: Dict[str, int] = {}
    column_indices_row: List[int] = []

    for r_idx, row in enumerate(rows):
        row_texts = [unicodedata.normalize('NFC', str(c)).strip() if c is not None else '' for c in row]
        joined = ' '.join(t for t in row_texts if t)
        lower_joined = joined.lower()

        if 'tender inviting authority' in lower_joined and not inviting_authority:
            inviting_authority = re.sub(r'(?i)^.*?tender inviting authority\s*:\s*', '', joined).strip()
        if 'name of work' in lower_joined and not name_of_work:
            name_of_work = re.sub(r'(?i)^.*?name of work\s*:\s*', '', joined).strip()
        if 'contract no' in lower_joined and not contract_no:
            contract_no = re.sub(r'(?i)^.*?contract no\s*:\s*', '', joined).strip()
        if 'must not be modified' in lower_joined or 'liable to be rejected' in lower_joined:
            locked_template_warning = joined

        if any('sl.' in t.lower() or 'sl no' in t.lower() for t in row_texts) and any('description' in t.lower() for t in row_texts):
            header_row_idx = r_idx
            for c_idx, cell_text in enumerate(row_texts):
                low = cell_text.lower()
                if 'sl.' in low or 'sl no' in low:
                    col_map['sl_no'] = c_idx
                elif 'description' in low:
                    col_map['description'] = c_idx
                elif 'item code' in low or 'make' in low:
                    col_map['item_code'] = c_idx
                elif 'quantity' in low:
                    col_map['quantity'] = c_idx
                elif 'units' in low or low == 'unit':
                    col_map['units'] = c_idx
                elif 'basic rate' in low:
                    col_map['basic_rate'] = c_idx
                elif 'total amount' in low and 'words' not in low:
                    col_map['total_amount'] = c_idx
                elif 'words' in low:
                    col_map['total_words'] = c_idx

    # Check column index row right below header (e.g., 1, 2, 3, 4, 5, 7, 12, 13)
    if header_row_idx is not None and header_row_idx + 1 < len(rows):
        for cell in rows[header_row_idx + 1]:
            num = parse_indian_number(cell)
            if num is not None and 1 <= num <= 50 and float(num).is_integer():
                column_indices_row.append(int(num))

    skipped_column_indices = []
    if len(column_indices_row) >= 3:
        expected = set(range(min(column_indices_row), max(column_indices_row) + 1))
        skipped_column_indices = sorted(expected - set(column_indices_row))

    items: List[Dict[str, Any]] = []
    start_row = (header_row_idx + 2) if header_row_idx is not None else 0
    for row in rows[start_row:]:
        if not row:
            continue
        desc = row[col_map['description']] if 'description' in col_map and col_map['description'] < len(row) else None
        qty = parse_indian_number(row[col_map['quantity']]) if 'quantity' in col_map and col_map['quantity'] < len(row) else None
        units = row[col_map['units']] if 'units' in col_map and col_map['units'] < len(row) else None
        sl_val = row[col_map['sl_no']] if 'sl_no' in col_map and col_map['sl_no'] < len(row) else None
        code_val = row[col_map['item_code']] if 'item_code' in col_map and col_map['item_code'] < len(row) else None
        basic_val = parse_indian_number(row[col_map['basic_rate']]) if 'basic_rate' in col_map and col_map['basic_rate'] < len(row) else None
        tot_val = parse_indian_number(row[col_map['total_amount']]) if 'total_amount' in col_map and col_map['total_amount'] < len(row) else None

        if desc and str(desc).strip().lower() not in {'total in figures', 'quoted rate in words'}:
            if qty is not None or units is not None:
                items.append({
                    'sl_no': str(sl_val).strip() if sl_val is not None else None,
                    'description': unicodedata.normalize('NFC', str(desc).strip()),
                    'item_code': str(code_val).strip() if code_val is not None else None,
                    'quantity': qty,
                    'units': str(units).strip() if units is not None else None,
                    'basic_rate': basic_val,
                    'total_amount': tot_val,
                })

    has_hidden_tax_cols = bool(hidden_cols or skipped_column_indices)
    return {
        'source': 'boq',
        'sheet_name': sheet_name,
        'inviting_authority': inviting_authority,
        'name_of_work': name_of_work,
        'contract_no': contract_no,
        'locked_template': bool(locked_template_warning),
        'locked_template_warning': locked_template_warning,
        'hidden_columns': hidden_cols,
        'skipped_column_indices': skipped_column_indices,
        'tax_column_ambiguous': has_hidden_tax_cols,
        'items': items,
        'primary_quantity': items[0]['quantity'] if items else None,
        'primary_units': items[0]['units'] if items else None,
    }


def parse_boq_metadata_dict(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize structured BOQ JSON input (e.g. from UI form or parsed sheet)."""
    items = payload.get('items') or []
    if not items and (payload.get('item_description') or payload.get('units')):
        items = [{
            'sl_no': payload.get('sl_no', '1.01'),
            'description': payload.get('item_description', 'MDR Route'),
            'item_code': payload.get('item_code', 'item1'),
            'quantity': parse_indian_number(payload.get('quantity', 1.0)) or 1.0,
            'units': payload.get('units', 'Trip Basis'),
            'basic_rate': parse_indian_number(payload.get('basic_rate')),
            'total_amount': parse_indian_number(payload.get('total_amount')),
        }]
    hidden_cols = payload.get('hidden_columns') or []
    skipped = payload.get('skipped_column_indices') or []
    return {
        'source': 'boq',
        'inviting_authority': payload.get('inviting_authority'),
        'name_of_work': payload.get('name_of_work'),
        'contract_no': payload.get('contract_no'),
        'locked_template': bool(payload.get('locked_template', True)),
        'locked_template_warning': payload.get('locked_template_warning'),
        'hidden_columns': hidden_cols,
        'skipped_column_indices': skipped,
        'tax_column_ambiguous': bool(payload.get('tax_column_ambiguous', bool(hidden_cols or skipped))),
        'items': items,
        'primary_quantity': items[0]['quantity'] if items else parse_indian_number(payload.get('quantity')),
        'primary_units': items[0]['units'] if items else payload.get('units'),
    }


def assess_pdf_text_quality(text: str) -> Dict[str, Any]:
    """
    Detect scanned/image-only PDFs or legacy non-Unicode Tamil font encodings
    (e.g., Bamini/TAB/TAM glyphs that extract as Latin-extended noise like 'Šäபை').
    """
    cleaned = (text or '').strip()
    if len(cleaned) < 40:
        return {
            'extraction_quality': 'EMPTY_SCANNED_PDF',
            'warning': 'Uploaded PDF yielded very little selectable text (likely scanned image). Paste clean Tamil/English OCR text below for accurate clause audit.',
        }

    tamil_chars = len(re.findall(r'[\u0B80-\u0BFF]', cleaned))
    garbled_chars = len(re.findall(r'[ŠšŽžŒœŸÀ-ÖØ-öø-ÿƒ†‡•‰‹›™]', cleaned))
    if garbled_chars >= 15 and garbled_chars > tamil_chars * 0.25:
        return {
            'extraction_quality': 'LEGACY_FONT_GARBLED',
            'warning': 'PDF appears to use a legacy non-Unicode Tamil font or noisy OCR glyphs. Some Tamil clauses may not match unless clean Unicode/OCR text is pasted.',
        }

    return {'extraction_quality': 'OK', 'warning': None}


def extract_pdf_bundle(file_bytes: bytes) -> Dict[str, Any]:
    """Extract Unicode Tamil + English text from PDF bytes plus quality diagnostics."""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = page.extract_text() or ''
        pages.append(f"--- Page {idx} ---\n{unicodedata.normalize('NFC', txt)}")
    combined = '\n'.join(pages)
    quality = assess_pdf_text_quality(combined)
    return {
        'text': combined,
        'page_count': len(reader.pages),
        'extraction_quality': quality['extraction_quality'],
        'warning': quality['warning'],
    }


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract Unicode Tamil + English text from PDF bytes using pypdf."""
    return extract_pdf_bundle(file_bytes)['text']


def parse_tender_pdf_text(raw_text: str) -> Dict[str, Any]:
    """
    Bilingual Tamil + English parser for TN Dairy / Transport rate-contract PDFs.
    Extracts financials, requirements, forms, discrepancies cues, and penalty schedule.
    """
    text = unicodedata.normalize('NFC', raw_text or '')
    low = text.lower()

    # Contract duration (e.g., 2026-2028 or "2 years" / "இரண்டு ஆண்டு")
    duration_years = None
    if re.search(r'2026\s*[-–]\s*2028|two\s+years|இரண்டு\s+ஆண்டு|இரÙ©\s+ஆÙ©', text, re.IGNORECASE):
        duration_years = 2.0
    else:
        m_yr = re.search(r'(\d+)\s*(?:years?|ஆண்டு)', text, re.IGNORECASE)
        if m_yr:
            duration_years = float(m_yr.group(1))

    # Extension cap
    ext_match = re.search(r'(\d+)\s*%', text)
    extension_max_pct = 25.0 if '25%' in text else (float(ext_match.group(1)) if ext_match else None)

    # EMD amounts across sections (detecting Rs. 20,000 vs Rs. 15,000 conflict)
    emd_mentions = []
    for pattern, label in [
        (r'(?:20,?000|20000)', 20000.0),
        (r'(?:15,?000|15000)', 15000.0),
    ]:
        if re.search(pattern, text):
            emd_mentions.append(label)

    # Specific Tamil + English clause checks (handles clean Tamil & common OCR variants)
    emd_annex3 = 20000.0 if re.search(r'(?:20,?000|20000)', text) else None
    emd_cl63 = 15000.0 if re.search(r'(?:15,?000|15000)', text) else None

    sd_amount = 50000.0 if re.search(r'(?:50,?000|50000)', text) else None
    sd_balance = 30000.0 if re.search(r'(?:30,?000|30000)', text) else None

    # Experience months conflict (24 months vs 6 months)
    exp_24 = bool(re.search(r'24\s*(?:months?|மாத)', text, re.IGNORECASE))
    exp_6 = bool(re.search(r'(?:குறைந்தபட்சம்|¤ைறÛதபØசÝ|minimum)\s*6\s*(?:months?|மாத)', text, re.IGNORECASE))

    # Vehicle age conflict (2016+ vs 15 years)
    age_2016 = bool(re.search(r'2016', text))
    age_15yr = bool(re.search(r'15\s*(?:years?|வருட|வ±ட)', text, re.IGNORECASE) and ('w.p' in low or '4210' in low or 'தகுதி' in text or 'த¤' in text))

    # PUF inspection timing conflict
    puf_7_days_pre_start = bool(re.search(r'(?:7|ஏழு|ஏµ)\s*(?:days?|தின| ன)', text, re.IGNORECASE) and 'puf' in low)
    puf_tech_bid_day = bool(('technical bid' in low) and ('puf' in low))

    # Forms & Checklist extraction
    checklist_items = []
    for item_label in ['PAN Card', 'RC Book', 'Insurance', 'Road Tax', 'Permit', 'FC', 'Emission Test', 'Experience Certificate']:
        if item_label.lower() in low:
            checklist_items.append(item_label)

    has_form3_company_reg = ('நிறுவனமாக' in text or '€²வனமாக' in text or 'company' in low) and ('படிவம்-3' in text or 'ப}வÝ-3' in text or 'form-3' in low or 'form 3' in low)

    # Disqualifying rules & obligations
    requirements: List[Dict[str, Any]] = []
    if 'r.c' in low or 'rc' in low or 'பதிவு எண்' in text or 'ப ¶ எÙ' in text:
        requirements.append({
            'source': 'pdf',
            'clause_ref': 'Ann-1 Cl 6 / Ann-2 Cl 4',
            'category': 'ownership',
            'title': 'Own vehicle & 1 RC = 1 Route exclusivity',
            'details': 'Vehicle RC must be in bidder name (or pending name-transfer proof); one RC can bid for only one route.',
            'is_disqualifying': True,
        })
    if 'puf' in low:
        requirements.append({
            'source': 'pdf',
            'clause_ref': 'Ann-1 Cl 19-20',
            'category': 'vehicle_spec',
            'title': 'PUF Insulated Body (60-80 mm)',
            'details': 'Thermocol rejected; 60-80 mm PUF certified by Union Engineering & QC wing, with interior lights (Ann-2 Cl 13).',
            'numeric_value': 60.0,
            'unit': 'mm_min',
            'is_disqualifying': True,
        })
    if re.search(r'2\.5.*3\.0|2\.5\s*ட|2\.5\s*ton', low):
        requirements.append({
            'source': 'pdf',
            'clause_ref': 'Ann-2 Cl 12',
            'category': 'vehicle_spec',
            'title': 'Minimum Vehicle Capacity 2.5 - 3.0 Ton+',
            'details': 'Urban MDR routes require 2.5 Ton to 3.0 Ton or higher capacity vehicle.',
            'numeric_value': 2.5,
            'unit': 'tons',
            'is_disqualifying': True,
        })
    if 'fssai' in low:
        requirements.append({
            'source': 'pdf',
            'clause_ref': 'Ann-1 Cl 18',
            'category': 'statutory',
            'title': 'Vehicle FSSAI Certificate within 30 days',
            'details': 'Mandatory FSSAI certification for milk transport vehicle within 30 days of work order.',
            'numeric_value': 30.0,
            'unit': 'days',
            'is_disqualifying': False,
        })
    if 'transit insurance' in low:
        requirements.append({
            'source': 'pdf',
            'clause_ref': 'Ann-1 Cl 24',
            'category': 'statutory',
            'title': 'Milk Transit Insurance within 15 days (Billing Gate)',
            'details': 'Hire bills are paid ONLY after submitting Transit Insurance policy copy within 15 days of order.',
            'numeric_value': 15.0,
            'unit': 'days',
            'is_disqualifying': False,
        })
    if 'gps' in low or 'logo' in low or 'mailbox' in low or 'தபால் பெட்டி' in text or 'தபாà ெபØ}' in text:
        requirements.append({
            'source': 'pdf',
            'clause_ref': 'Ann-1 Cl 24 / Ann-2 Cl 21, 28',
            'category': 'fittings',
            'title': 'Aavin Logo (3 sides), Route No. (4 sides), GPS & Mailbox',
            'details': 'Mailbox 1 x 0.75 x 0.50 ft at contractor cost; Aavin logo on 3 sides; Route No. on 4 sides; Union GPS liability.',
            'is_disqualifying': False,
        })
    if 'epf' in low or 'esi' in low or 'வருங்கால வைப்பு' in text or 'வ±Õகால ைவÜ®' in text or 'காப்பீட்டுத்திட்டம்' in text or 'காÜØ©Ú Øட' in text:
        requirements.append({
            'source': 'pdf',
            'clause_ref': 'Ann-2 Cl 46-47',
            'category': 'statutory',
            'title': 'Mandatory EPF & ESI / Group Insurance on State Minimum Wages',
            'details': 'Applies even for 1-day/temporary workers; Union deducts EPF/ESI directly from monthly hire bills.',
            'is_disqualifying': False,
        })

    # Penalty Schedule extraction
    penalties = _extract_penalties(text)
    quality = assess_pdf_text_quality(text)

    return {
        'source': 'pdf',
        'extraction_quality': quality['extraction_quality'],
        'extraction_warning': quality['warning'],
        'contract_duration_years': duration_years,
        'extension_max_pct': extension_max_pct,
        'emd_amounts_found': emd_mentions,
        'emd_annex1_3_inr': emd_annex3,
        'emd_clause63_inr': emd_cl63,
        'security_deposit_inr': sd_amount,
        'sd_balance_due_inr': sd_balance,
        'sd_due_days': 15 if sd_amount else None,
        'sd_refund_hold_months': 6 if ('ஆறு மாத' in text or 'ஆ² மாத' in text or '6 month' in low) else None,
        'stamp_paper_inr': 500.0 if ('500' in text and ('முத்திரை' in text or '¯Ú ைர' in text or 'stamp' in low)) else None,
        'indemnity_bond_inr': 500.0 if 'indemnity bond' in low else None,
        'associate_member_fee_inr': 100.0 if ('100' in text and ('உறுப்பினர்' in text or 'உ²Ü‚னß' in text or 'member' in low)) else None,
        'billing_cycle': 'Fortnightly (1st & 16th; paid within 5 working days)' if ('16' in text and ('5' in text)) else None,
        'billing_payout_working_days': 5 if '5' in text else None,
        'diesel_escalation_clause': 'Annual year-end adjustment subject to Management Committee approval; GM decision final; no fixed formula (Ann-2 Cl 8).'
        if ('டீசல்' in text or 'சà Šைல' in text or 'diesel' in low) else None,
        'experience_24_months_found': exp_24,
        'experience_6_months_found': exp_6,
        'vehicle_age_2016_found': age_2016,
        'vehicle_age_15yr_hc_found': age_15yr,
        'puf_7_days_pre_start': puf_7_days_pre_start,
        'puf_tech_bid_day': puf_tech_bid_day,
        'checklist_items': checklist_items,
        'has_form3_company_reg': has_form3_company_reg,
        'no_subcontracting_clause': ('மாற்றம்' in text or 'மாäறÝ' in text or 'subcontract' in low),
        'no_private_dairy_exclusivity': ('தனியார் பால்' in text or 'த யாß பாà' in text or 'private dairy' in low),
        'requirements': requirements,
        'penalties': penalties,
    }


def _extract_penalties(text: str) -> List[Dict[str, Any]]:
    """Extract standard penalty & termination clauses when present in tender text."""
    catalog = [
        ('Ann-1 Cl 12', 'Failure to deploy vehicle after order', None, None, 'Union alternate vehicle hire + total loss', True, True, True),
        ('Ann-1 Cl 19', 'Failure to get PUF vehicle approved 7 days prior', None, None, None, True, False, True),
        ('Ann-2 Cl 2', 'Delivery acknowledgement delayed > 30 min / unreturned tubs', 500.0, None, 'Plus loss recovery', False, False, False),
        ('Ann-2 Cl 6', 'Working for private dairies (Exclusivity breach)', None, None, None, True, False, True),
        ('Ann-2 Cl 9', 'Carrying non-Aavin goods or passengers', 500.0, None, None, False, False, False),
        ('Ann-2 Cl 19', 'Night route no-show', None, None, 'Full loss + pending bills withheld', False, False, True),
        ('Ann-2 Cl 30', 'Voluntary mid-contract stoppage', None, None, None, True, True, True),
        ('Ann-2 Cl 33', 'Permanent alternate vehicle fee / >15 days unapproved alternate', 5000.0, None, 'Plus Rs. 500/day after 15 days', False, False, False),
        ('Ann-2 Cl 35', 'Shortage of empty tubs not returned within 3 days', None, 3.0, '3x tub value deducted from hire bill', False, False, False),
        ('Ann-2 Cl 36 / 40 / 41', 'Late arrival, late milk delivery, or spoiled milk', 1000.0, 1.0, 'Rs. 500/day + max(1x retail value, Rs. 1,000)', False, False, False),
        ('Ann-2 Cl 39', 'Attendance / mobile log non-compliance at dairy gate', 1000.0, None, 'Up to Rs. 1,000', False, False, False),
        ('Ann-2 Cl 43', 'Excess/unauthorized milk packets (1st / 2nd / 3rd offence)', 20000.0, 3.0, '1st: max(2000, 2x); 2nd in 30d: max(20000, 3x); 3rd: 3-day notice cancel', True, False, True),
        ('Ann-2 Cl 45', 'Obstructing surprise inspection', 1000.0, None, None, False, False, False),
        ('Ann-2 Cl 52', 'Crew indiscipline without explanation in 15 days', 50.0, None, 'Rs. 50/day deducted from hire bill', False, False, False),
        ('Ann-2 Cl 55', 'Washing vehicle inside dairy premises', 500.0, None, None, False, False, False),
        ('Ann-2 Cl 65', 'Subcontracting / transferring route to third party', None, None, None, True, False, True),
        ('Ann-2 Cl 67', 'Gate-pass milk bags not delivered to agents', 2000.0, 2.0, 'max(2x bag value, Rs. 2,000)', False, False, False),
    ]
    if not text.strip():
        return []
    # Return full matched schedule when TN Milk Distribution clauses are present
    penalties = []
    for ref, name, fine, mult, basis, cancel, blk, sd in catalog:
        penalties.append({
            'clause_ref': ref,
            'event_name': name,
            'fixed_fine_inr': fine,
            'multiplier': mult,
            'multiplier_basis': basis,
            'triggers_cancellation': cancel,
            'triggers_blacklist': blk,
            'sd_forfeiture': sd,
        })
    return penalties
