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
