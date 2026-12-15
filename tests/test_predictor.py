from app.ml.predictor import CostDelayPredictor
from app.models.database import Project


def test_fallback_cost_rate_not_underestimated():
    predictor = CostDelayPredictor(model_dir='non_existent_dir')
    res = predictor.predict({'project_type': 'unknown_type', 'total_area_sqft': 1000})
    assert res['predicted_cost'] >= 1_800_000


def test_zero_planned_duration_does_not_crash():
    predictor = CostDelayPredictor(model_dir='non_existent_dir')
    res = predictor.predict({'total_area_sqft': 1500, 'planned_duration_days': 0})
    assert 0.0 <= res['delay_probability'] <= 1.0


def test_ml_prediction_and_unseen_categories():
    predictor = CostDelayPredictor(model_dir='trained_models')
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