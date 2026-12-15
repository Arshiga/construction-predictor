import os
from app import create_app
from app.ml.predictor import CostDelayPredictor
from app.models.database import Project


def test_fallback_cost_rate_not_underestimated():
    predictor = CostDelayPredictor(model_dir='non_existent_dir')
    assert predictor.is_loaded is False
    res = predictor.predict({'project_type': 'unknown_type', 'total_area_sqft': 1000})
    assert res['predicted_cost'] >= 1_800_000


def test_zero_planned_duration_does_not_crash():
    predictor = CostDelayPredictor(model_dir='non_existent_dir')
    res = predictor.predict({'total_area_sqft': 1500, 'planned_duration_days': 0})
    assert 0.0 <= res['delay_probability'] <= 1.0


def test_ml_prediction_and_unseen_categories():
    predictor = CostDelayPredictor(model_dir='trained_models')
    assert predictor.is_loaded is True
    assert 'cost_mae' in predictor.metrics
    sample = {
        'project_type': 'residential',
        'location': 'UnseenCityName',
        'material_quality': 'standard',
        'complexity_level': 'medium',
        'weather_risk_zone': 'moderate',
        'soil_type': 'normal',
        'water_table_level': 'deep',
        'site_accessibility': 'easy',
        'foundation_type': 'isolated',
        'finishing_level': 'standard',
        'site_topography': 'flat',
        'total_area_sqft': 2000,
        'num_floors': 2,
        'num_workers': 15,
        'planned_duration_days': 180,
        'contractor_experience_years': 6,
        'distance_from_city_km': 10,
        'floor_height_ft': 10,
        'num_bathrooms': 3,
        'electrical_load_kw': 15,
        'has_basement': False,
    }
    res = predictor.predict(sample)
    assert res['cost_lower_bound'] <= res['predicted_cost'] <= res['cost_upper_bound']


def test_project_model_has_all_21_features():
    proj = Project(
        name='Test Villa',
        project_type='residential',
        location='Chennai',
        total_area_sqft=2400,
        num_workers=12,
        planned_duration_days=210,
    )
    data = proj.to_dict()
    all_features = (
        CostDelayPredictor.NUMERICAL_FEATURES
        + CostDelayPredictor.BOOLEAN_FEATURES
        + CostDelayPredictor.CATEGORICAL_FEATURES
    )
    for feat in all_features:
        assert feat in data


def test_health_and_protected_endpoints(tmp_path):
    app = create_app(config_overrides={
        'SQLALCHEMY_DATABASE_URI': f"sqlite:///{tmp_path / 'test.db'}",
        'TESTING': True,
    })
    client = app.test_client()

    health_resp = client.get('/health')
    assert health_resp.status_code == 200
    health_data = health_resp.get_json()
    assert health_data['database'] == 'connected'
    assert health_data['ml_models_loaded'] is True

    # Mutating material rates must require admin authentication
    rate_resp = client.put('/api/rates/materials/cement_opc_43', json={'rate': 999})
    assert rate_resp.status_code == 401

    # Project name HTML should be escaped on creation
    proj_resp = client.post('/api/projects', json={
        'name': '<script>alert(1)</script>',
        'project_type': 'residential',
        'total_area_sqft': 1200,
        'num_workers': 10,
        'planned_duration_days': 120,
    })
    assert proj_resp.status_code == 201
    assert '<script>' not in proj_resp.get_json()['name']
