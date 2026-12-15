from datetime import datetime, timedelta
from app import db


class PriceReport(db.Model):
    """Crowdsourced price reports from users"""
    __tablename__ = 'price_reports'

    id = db.Column(db.Integer, primary_key=True)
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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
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
        cutoff = datetime.utcnow() - timedelta(days=days)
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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    predictions = db.relationship('Prediction', backref='project', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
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

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'prediction_id': self.prediction_id,
            'is_useful': self.is_useful,
            'comment': self.comment,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }