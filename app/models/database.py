from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    """Registered SaaS users (contractors, estimators, admins)"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    company_name = db.Column(db.String(200), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='user')  # user | admin
    plan = db.Column(db.String(40), nullable=False, default='beta_free')  # beta_free | pro_monthly | enterprise
    subscription_status = db.Column(db.String(30), nullable=False, default='active')
    razorpay_customer_id = db.Column(db.String(100), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True)

    projects = db.relationship('Project', backref='owner', lazy=True)
    predictions = db.relationship('Prediction', backref='owner', lazy=True)

    def set_password(self, raw_password: str):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'full_name': self.full_name,
            'company_name': self.company_name,
            'role': self.role,
            'plan': self.plan,
            'subscription_status': self.subscription_status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login_at': self.last_login_at.isoformat() if self.last_login_at else None,
        }


class MaterialRate(db.Model):
    """Database-backed regional material rates and price history"""
    __tablename__ = 'material_rates'

    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.String(80), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    unit = db.Column(db.String(50), nullable=False)
    brand_rates = db.Column(db.JSON, nullable=False, default=dict)
    regional_rates = db.Column(db.JSON, nullable=False, default=dict)
    history = db.Column(db.JSON, nullable=False, default=list)
    alert_threshold = db.Column(db.Float, nullable=False, default=5.0)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    def to_dict(self):
        return {
            'name': self.name,
            'category': self.category,
            'unit': self.unit,
            'brand_rates': self.brand_rates or {},
            'regional_rates': self.regional_rates or {},
            'history': self.history or [],
            'alert_threshold': self.alert_threshold,
        }


class LaborRate(db.Model):
    """Database-backed regional labor rates and history"""
    __tablename__ = 'labor_rates'

    id = db.Column(db.Integer, primary_key=True)
    labor_id = db.Column(db.String(80), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    unit = db.Column(db.String(50), nullable=False)
    regional_rates = db.Column(db.JSON, nullable=False, default=dict)
    history = db.Column(db.JSON, nullable=False, default=list)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    def to_dict(self):
        return {
            'name': self.name,
            'unit': self.unit,
            'regional_rates': self.regional_rates or {},
            'history': self.history or [],
        }


class PriceAlert(db.Model):
    """Database-backed material price change alerts"""
    __tablename__ = 'price_alerts'

    id = db.Column(db.Integer, primary_key=True)
    alert_uid = db.Column(db.String(80), unique=True, nullable=False, index=True)
    material_id = db.Column(db.String(80), nullable=False, index=True)
    alert_type = db.Column(db.String(30), nullable=False)
    old_rate = db.Column(db.Float, nullable=False)
    new_rate = db.Column(db.Float, nullable=False)
    change_percent = db.Column(db.Float, nullable=False)
    threshold = db.Column(db.Float, nullable=False, default=5.0)
    date_label = db.Column(db.String(40), nullable=False)
    read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)

    def to_dict(self):
        return {
            'id': self.alert_uid,
            'material_id': self.material_id,
            'type': self.alert_type,
            'old_rate': self.old_rate,
            'new_rate': self.new_rate,
            'change_percent': self.change_percent,
            'threshold': self.threshold,
            'date': self.date_label,
            'read': self.read,
        }


class PriceReport(db.Model):
    """Crowdsourced price reports from users"""
    __tablename__ = 'price_reports'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    material_name = db.Column(db.String(100), nullable=False)
    material_category = db.Column(db.String(50), nullable=False)
    price = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(30), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    region = db.Column(db.String(50), nullable=False)
    brand = db.Column(db.String(100), nullable=True)
    reporter_name = db.Column(db.String(100), nullable=True)
    reporter_type = db.Column(db.String(50), nullable=True)
    notes = db.Column(db.String(500), nullable=True)
    verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'material_name': self.material_name,
            'material_category': self.material_category,
            'price': self.price,
            'unit': self.unit,
            'city': self.city,
            'region': self.region,
            'brand': self.brand,
            'reporter_name': self.reporter_name,
            'reporter_type': self.reporter_type,
            'notes': self.notes,
            'verified': self.verified,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    @staticmethod
    def get_avg_price(material_category, city=None, region=None, days=30):
        """Get average price for a material in a city/region over last N days"""
        cutoff = utcnow() - timedelta(days=days)
        query = PriceReport.query.filter(
            PriceReport.material_category == material_category,
            PriceReport.created_at >= cutoff
        )
        if city:
            query = query.filter(PriceReport.city == city)
        elif region:
            query = query.filter(PriceReport.region == region)

        reports = query.all()
        if not reports:
            return None

        avg_price = sum(r.price for r in reports) / len(reports)
        return {
            'avg_price': round(avg_price, 2),
            'min_price': min(r.price for r in reports),
            'max_price': max(r.price for r in reports),
            'report_count': len(reports),
            'latest_report': max(r.created_at for r in reports).isoformat(),
            'city': city,
            'region': region,
        }


class Project(db.Model):
    """Model for construction projects (synced with all 21 ML model features)"""
    __tablename__ = 'projects'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    name = db.Column(db.String(200), nullable=False)
    project_type = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    total_area_sqft = db.Column(db.Float, nullable=False)
    num_floors = db.Column(db.Integer, default=1)
    num_workers = db.Column(db.Integer, nullable=False)
    planned_duration_days = db.Column(db.Integer, nullable=False)
    material_quality = db.Column(db.String(20), default='standard')
    complexity_level = db.Column(db.String(20), default='medium')
    has_basement = db.Column(db.Boolean, default=False)
    weather_risk_zone = db.Column(db.String(20), default='moderate')
    contractor_experience_years = db.Column(db.Integer, default=5)

    # Site and engineering features synced with CostDelayPredictor
    soil_type = db.Column(db.String(30), default='normal')
    water_table_level = db.Column(db.String(30), default='deep')
    site_accessibility = db.Column(db.String(30), default='easy')
    foundation_type = db.Column(db.String(30), default='isolated')
    finishing_level = db.Column(db.String(30), default='standard')
    site_topography = db.Column(db.String(30), default='flat')
    distance_from_city_km = db.Column(db.Float, default=5.0)
    floor_height_ft = db.Column(db.Float, default=10.0)
    num_bathrooms = db.Column(db.Integer, default=2)
    electrical_load_kw = db.Column(db.Float, default=10.0)

    # Actual values (filled after project completion)
    actual_cost = db.Column(db.Float, nullable=True)
    actual_duration_days = db.Column(db.Integer, nullable=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    # Relationships
    predictions = db.relationship('Prediction', backref='project', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'project_type': self.project_type,
            'location': self.location,
            'total_area_sqft': self.total_area_sqft,
            'num_floors': self.num_floors,
            'num_workers': self.num_workers,
            'planned_duration_days': self.planned_duration_days,
            'material_quality': self.material_quality,
            'complexity_level': self.complexity_level,
            'has_basement': self.has_basement,
            'weather_risk_zone': self.weather_risk_zone,
            'contractor_experience_years': self.contractor_experience_years,
            'soil_type': self.soil_type,
            'water_table_level': self.water_table_level,
            'site_accessibility': self.site_accessibility,
            'foundation_type': self.foundation_type,
            'finishing_level': self.finishing_level,
            'site_topography': self.site_topography,
            'distance_from_city_km': self.distance_from_city_km,
            'floor_height_ft': self.floor_height_ft,
            'num_bathrooms': self.num_bathrooms,
            'electrical_load_kw': self.electrical_load_kw,
            'actual_cost': self.actual_cost,
            'actual_duration_days': self.actual_duration_days,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class Prediction(db.Model):
    """Model for storing predictions made"""
    __tablename__ = 'predictions'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=True)

    input_data = db.Column(db.JSON, nullable=False)
    predicted_cost = db.Column(db.Float, nullable=False)
    predicted_delay_days = db.Column(db.Float, nullable=False)
    delay_probability = db.Column(db.Float, nullable=False)
    risk_score = db.Column(db.Float, nullable=False)

    cost_lower_bound = db.Column(db.Float)
    cost_upper_bound = db.Column(db.Float)
    delay_lower_bound = db.Column(db.Float)
    delay_upper_bound = db.Column(db.Float)
    risk_factors = db.Column(db.JSON)

    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'project_id': self.project_id,
            'input_data': self.input_data,
            'predicted_cost': self.predicted_cost,
            'predicted_delay_days': self.predicted_delay_days,
            'delay_probability': self.delay_probability,
            'risk_score': self.risk_score,
            'cost_lower_bound': self.cost_lower_bound,
            'cost_upper_bound': self.cost_upper_bound,
            'delay_lower_bound': self.delay_lower_bound,
            'delay_upper_bound': self.delay_upper_bound,
            'risk_factors': self.risk_factors,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class Feedback(db.Model):
    """Model for storing user feedback on predictions"""
    __tablename__ = 'feedbacks'

    id = db.Column(db.Integer, primary_key=True)
    prediction_id = db.Column(db.Integer, db.ForeignKey('predictions.id'), nullable=False)
    is_useful = db.Column(db.Boolean, nullable=False)
    comment = db.Column(db.String(1000), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'prediction_id': self.prediction_id,
            'is_useful': self.is_useful,
            'comment': self.comment,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class Tender(db.Model):
    """Normalized multi-domain tender record (construction, transport rate contract, generic)."""
    __tablename__ = 'tenders'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    tender_type = db.Column(db.String(40), nullable=False, default='transport_rate_contract', index=True)
    tender_ref_no = db.Column(db.String(120), nullable=True, index=True)
    contract_no = db.Column(db.String(120), nullable=True, index=True)
    title = db.Column(db.String(250), nullable=False)
    work_description = db.Column(db.Text, nullable=True)
    inviting_authority = db.Column(db.String(300), nullable=True)
    product_category = db.Column(db.String(120), nullable=True)
    sub_category = db.Column(db.String(120), nullable=True)
    contract_type = db.Column(db.String(80), nullable=True)
    tenderer_class = db.Column(db.String(80), nullable=True)
    location = db.Column(db.String(250), nullable=True)
    pincode = db.Column(db.String(20), nullable=True)
    bid_validity_days = db.Column(db.Integer, nullable=True)
    period_of_work_days = db.Column(db.Integer, nullable=True)
    contract_duration_years = db.Column(db.Float, nullable=True)
    extension_max_pct = db.Column(db.Float, nullable=True, default=25.0)
    allow_nda = db.Column(db.Boolean, nullable=True)
    allow_preferential = db.Column(db.Boolean, nullable=True)
    loa_loi_flag = db.Column(db.Boolean, nullable=True)
    critical_dates = db.Column(db.JSON, nullable=False, default=dict)
    boq_metadata = db.Column(db.JSON, nullable=False, default=dict)
    raw_sources = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    requirements = db.relationship('TenderRequirement', backref='tender', lazy=True, cascade='all, delete-orphan')
    financials = db.relationship('TenderFinancial', backref='tender', uselist=False, lazy=True, cascade='all, delete-orphan')
    penalties = db.relationship('TenderPenalty', backref='tender', lazy=True, cascade='all, delete-orphan')
    route_inputs = db.relationship('RouteOperationalInput', backref='tender', lazy=True, cascade='all, delete-orphan')
    discrepancies = db.relationship('TenderDiscrepancy', backref='tender', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'tender_type': self.tender_type,
            'tender_ref_no': self.tender_ref_no,
            'contract_no': self.contract_no,
            'title': self.title,
            'work_description': self.work_description,
            'inviting_authority': self.inviting_authority,
            'product_category': self.product_category,
            'sub_category': self.sub_category,
            'contract_type': self.contract_type,
            'tenderer_class': self.tenderer_class,
            'location': self.location,
            'pincode': self.pincode,
            'bid_validity_days': self.bid_validity_days,
            'period_of_work_days': self.period_of_work_days,
            'contract_duration_years': self.contract_duration_years,
            'extension_max_pct': self.extension_max_pct,
            'allow_nda': self.allow_nda,
            'allow_preferential': self.allow_preferential,
            'loa_loi_flag': self.loa_loi_flag,
            'critical_dates': self.critical_dates or {},
            'boq_metadata': self.boq_metadata or {},
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class TenderRequirement(db.Model):
    """Extracted technical, ownership, statutory, and checklist requirements."""
    __tablename__ = 'tender_requirements'

    id = db.Column(db.Integer, primary_key=True)
    tender_id = db.Column(db.Integer, db.ForeignKey('tenders.id'), nullable=False, index=True)
    source = db.Column(db.String(40), nullable=False)
    clause_ref = db.Column(db.String(80), nullable=True)
    category = db.Column(db.String(60), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    details = db.Column(db.Text, nullable=True)
    numeric_value = db.Column(db.Float, nullable=True)
    unit = db.Column(db.String(40), nullable=True)
    is_disqualifying = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'source': self.source,
            'clause_ref': self.clause_ref,
            'category': self.category,
            'title': self.title,
            'details': self.details,
            'numeric_value': self.numeric_value,
            'unit': self.unit,
            'is_disqualifying': self.is_disqualifying,
        }


class TenderFinancial(db.Model):
    """Financial deposits, billing terms, tax rules, and compliance outlays."""
    __tablename__ = 'tender_financials'

    id = db.Column(db.Integer, primary_key=True)
    tender_id = db.Column(db.Integer, db.ForeignKey('tenders.id'), nullable=False, index=True)
    tender_value_inr = db.Column(db.Float, nullable=True)
    emd_amount_inr = db.Column(db.Float, nullable=True)
    emd_alt_amount_inr = db.Column(db.Float, nullable=True)
    emd_fee_type = db.Column(db.String(40), nullable=True)
    emd_exemption_allowed = db.Column(db.Boolean, nullable=True)
    ebg_required = db.Column(db.Boolean, nullable=True)
    min_direct_emd_inr = db.Column(db.Float, nullable=True)
    security_deposit_inr = db.Column(db.Float, nullable=True)
    sd_balance_due_inr = db.Column(db.Float, nullable=True)
    sd_due_days = db.Column(db.Integer, nullable=True)
    sd_refund_hold_months = db.Column(db.Integer, nullable=True)
    sd_interest_rate_pct = db.Column(db.Float, nullable=True, default=0.0)
    stamp_paper_inr = db.Column(db.Float, nullable=True)
    indemnity_bond_inr = db.Column(db.Float, nullable=True)
    associate_member_fee_inr = db.Column(db.Float, nullable=True)
    billing_cycle = db.Column(db.String(60), nullable=True)
    billing_payout_working_days = db.Column(db.Integer, nullable=True)
    diesel_escalation_clause = db.Column(db.Text, nullable=True)
    gst_inclusive_flag = db.Column(db.Boolean, nullable=True)
    gst_rate_pct = db.Column(db.Float, nullable=True)
    tds_pct = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            'tender_value_inr': self.tender_value_inr,
            'emd_amount_inr': self.emd_amount_inr,
            'emd_alt_amount_inr': self.emd_alt_amount_inr,
            'emd_fee_type': self.emd_fee_type,
            'emd_exemption_allowed': self.emd_exemption_allowed,
            'ebg_required': self.ebg_required,
            'min_direct_emd_inr': self.min_direct_emd_inr,
            'security_deposit_inr': self.security_deposit_inr,
            'sd_balance_due_inr': self.sd_balance_due_inr,
            'sd_due_days': self.sd_due_days,
            'sd_refund_hold_months': self.sd_refund_hold_months,
            'sd_interest_rate_pct': self.sd_interest_rate_pct,
            'stamp_paper_inr': self.stamp_paper_inr,
            'indemnity_bond_inr': self.indemnity_bond_inr,
            'associate_member_fee_inr': self.associate_member_fee_inr,
            'billing_cycle': self.billing_cycle,
            'billing_payout_working_days': self.billing_payout_working_days,
            'diesel_escalation_clause': self.diesel_escalation_clause,
            'gst_inclusive_flag': self.gst_inclusive_flag,
            'gst_rate_pct': self.gst_rate_pct,
            'tds_pct': self.tds_pct,
        }


class TenderPenalty(db.Model):
    """Penalty, fine, suspension, and termination/blacklist clauses."""
    __tablename__ = 'tender_penalties'

    id = db.Column(db.Integer, primary_key=True)
    tender_id = db.Column(db.Integer, db.ForeignKey('tenders.id'), nullable=False, index=True)
    clause_ref = db.Column(db.String(80), nullable=False)
    event_name = db.Column(db.String(250), nullable=False)
    fixed_fine_inr = db.Column(db.Float, nullable=True)
    multiplier = db.Column(db.Float, nullable=True)
    multiplier_basis = db.Column(db.String(120), nullable=True)
    triggers_cancellation = db.Column(db.Boolean, nullable=False, default=False)
    triggers_blacklist = db.Column(db.Boolean, nullable=False, default=False)
    sd_forfeiture = db.Column(db.Boolean, nullable=False, default=False)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            'clause_ref': self.clause_ref,
            'event_name': self.event_name,
            'fixed_fine_inr': self.fixed_fine_inr,
            'multiplier': self.multiplier,
            'multiplier_basis': self.multiplier_basis,
            'triggers_cancellation': self.triggers_cancellation,
            'triggers_blacklist': self.triggers_blacklist,
            'sd_forfeiture': self.sd_forfeiture,
            'notes': self.notes,
        }


class RouteOperationalInput(db.Model):
    """User-supplied operational and fleet cost parameters for transport rate estimation."""
    __tablename__ = 'route_operational_inputs'

    id = db.Column(db.Integer, primary_key=True)
    tender_id = db.Column(db.Integer, db.ForeignKey('tenders.id'), nullable=False, index=True)
    route_name = db.Column(db.String(150), nullable=True)
    route_distance_km = db.Column(db.Float, nullable=True)
    trips_per_day = db.Column(db.Float, nullable=True)
    shift_mode = db.Column(db.String(20), nullable=True)
    operating_days_per_year = db.Column(db.Integer, nullable=True, default=365)
    payload_tons = db.Column(db.Float, nullable=True)
    crates_per_trip = db.Column(db.Integer, nullable=True)
    stops_count = db.Column(db.Integer, nullable=True)
    diesel_price_per_liter = db.Column(db.Float, nullable=True)
    vehicle_mileage_kmpl = db.Column(db.Float, nullable=True)
    driver_monthly_wage = db.Column(db.Float, nullable=True)
    helper_monthly_wage = db.Column(db.Float, nullable=True)
    loader_cost_per_trip = db.Column(db.Float, nullable=True, default=0.0)
    toll_per_trip = db.Column(db.Float, nullable=True, default=0.0)
    monthly_maintenance_inr = db.Column(db.Float, nullable=True)
    tyre_cost_per_km = db.Column(db.Float, nullable=True)
    motor_insurance_annual_inr = db.Column(db.Float, nullable=True)
    transit_insurance_annual_inr = db.Column(db.Float, nullable=True)
    road_tax_fc_permit_annual_inr = db.Column(db.Float, nullable=True)
    vehicle_emi_or_depr_monthly_inr = db.Column(db.Float, nullable=True)
    working_capital_interest_pct = db.Column(db.Float, nullable=True, default=12.0)
    billing_delay_days = db.Column(db.Integer, nullable=True, default=20)
    epf_esi_applicable = db.Column(db.Boolean, nullable=False, default=True)
    puf_fabrication_cost_inr = db.Column(db.Float, nullable=True, default=0.0)
    gps_branding_mailbox_fssai_cost_inr = db.Column(db.Float, nullable=True, default=0.0)
    target_margin_pct = db.Column(db.Float, nullable=True, default=12.0)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            'route_name': self.route_name,
            'route_distance_km': self.route_distance_km,
            'trips_per_day': self.trips_per_day,
            'shift_mode': self.shift_mode,
            'operating_days_per_year': self.operating_days_per_year,
            'payload_tons': self.payload_tons,
            'crates_per_trip': self.crates_per_trip,
            'stops_count': self.stops_count,
            'diesel_price_per_liter': self.diesel_price_per_liter,
            'vehicle_mileage_kmpl': self.vehicle_mileage_kmpl,
            'driver_monthly_wage': self.driver_monthly_wage,
            'helper_monthly_wage': self.helper_monthly_wage,
            'loader_cost_per_trip': self.loader_cost_per_trip,
            'toll_per_trip': self.toll_per_trip,
            'monthly_maintenance_inr': self.monthly_maintenance_inr,
            'tyre_cost_per_km': self.tyre_cost_per_km,
            'motor_insurance_annual_inr': self.motor_insurance_annual_inr,
            'transit_insurance_annual_inr': self.transit_insurance_annual_inr,
            'road_tax_fc_permit_annual_inr': self.road_tax_fc_permit_annual_inr,
            'vehicle_emi_or_depr_monthly_inr': self.vehicle_emi_or_depr_monthly_inr,
            'working_capital_interest_pct': self.working_capital_interest_pct,
            'billing_delay_days': self.billing_delay_days,
            'epf_esi_applicable': self.epf_esi_applicable,
            'puf_fabrication_cost_inr': self.puf_fabrication_cost_inr,
            'gps_branding_mailbox_fssai_cost_inr': self.gps_branding_mailbox_fssai_cost_inr,
            'target_margin_pct': self.target_margin_pct,
        }


class TenderDiscrepancy(db.Model):
    """Cross-source contradictions, missing checklist items, and compliance traps."""
    __tablename__ = 'tender_discrepancies'

    id = db.Column(db.Integer, primary_key=True)
    tender_id = db.Column(db.Integer, db.ForeignKey('tenders.id'), nullable=False, index=True)
    code = db.Column(db.String(60), nullable=False)
    severity = db.Column(db.String(20), nullable=False)  # HIGH | MEDIUM | LOW
    category = db.Column(db.String(40), nullable=False)
    title = db.Column(db.String(250), nullable=False)
    source_a = db.Column(db.String(250), nullable=True)
    source_b = db.Column(db.String(250), nullable=True)
    description = db.Column(db.Text, nullable=False)
    pre_bid_question = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            'code': self.code,
            'severity': self.severity,
            'category': self.category,
            'title': self.title,
            'source_a': self.source_a,
            'source_b': self.source_b,
            'description': self.description,
            'pre_bid_question': self.pre_bid_question,
        }


class HistoricalTransportAward(db.Model):
    """Empty-ready table for future supervised ML training on real awarded L1 transport bids."""
    __tablename__ = 'historical_transport_awards'

    id = db.Column(db.Integer, primary_key=True)
    tender_ref_no = db.Column(db.String(120), nullable=True, index=True)
    authority = db.Column(db.String(250), nullable=False)
    district = db.Column(db.String(120), nullable=False)
    route_name = db.Column(db.String(150), nullable=False)
    contract_duration_years = db.Column(db.Float, nullable=False, default=2.0)
    tender_value_inr = db.Column(db.Float, nullable=True)
    route_distance_km = db.Column(db.Float, nullable=False)
    trips_per_day = db.Column(db.Float, nullable=False, default=1.0)
    payload_tons = db.Column(db.Float, nullable=False, default=2.5)
    puf_required = db.Column(db.Boolean, nullable=False, default=True)
    diesel_price_at_bid = db.Column(db.Float, nullable=False)
    awarded_l1_rate_per_trip = db.Column(db.Float, nullable=False)
    awarded_year = db.Column(db.Integer, nullable=False)
    num_bidders = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)


class PasswordResetToken(db.Model):
    """Single-use expiring tokens for user password resets."""
    __tablename__ = 'password_reset_tokens'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)
