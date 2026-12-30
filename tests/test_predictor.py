from app import create_app, db
from app.ml.predictor import CostDelayPredictor
from app.models.database import Project, User


def _make_test_app(tmp_path, csrf_enabled=False):
    return create_app(config_overrides={
        'SQLALCHEMY_DATABASE_URI': f"sqlite:///{tmp_path / 'test.db'}",
        'TESTING': True,
        'WTF_CSRF_ENABLED': csrf_enabled,
    })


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
    app = _make_test_app(tmp_path)
    client = app.test_client()

    health_resp = client.get('/health')
    assert health_resp.status_code == 200
    health_data = health_resp.get_json()
    assert health_data['database'] == 'connected'
    assert health_data['ml_models_loaded'] is True

    # Unauthenticated users cannot access private project list or mutate rates
    assert client.get('/api/projects').status_code == 401
    assert client.put('/api/rates/materials/cement_opc_43', json={'rate': 999}).status_code == 401


def test_multi_tenant_isolation_and_auth(tmp_path):
    app = _make_test_app(tmp_path)
    client_a = app.test_client()
    client_b = app.test_client()

    # Register User A
    reg_a = client_a.post('/api/auth/register', json={
        'email': 'alpha@contractors.in',
        'password': 'StrongPassword123',
        'full_name': 'Alpha Builder',
        'company_name': 'Alpha Infra',
    })
    assert reg_a.status_code == 201
    assert reg_a.get_json()['user']['plan'] == 'beta_free'

    # User A creates a project with HTML payload in name (should be escaped)
    proj_resp = client_a.post('/api/projects', json={
        'name': '<script>alert(1)</script>',
        'project_type': 'residential',
        'total_area_sqft': 1200,
        'num_workers': 10,
        'planned_duration_days': 120,
    })
    assert proj_resp.status_code == 201
    project_id = proj_resp.get_json()['id']
    assert '<script>' not in proj_resp.get_json()['name']

    # User A runs a prediction tied to their account
    pred_resp = client_a.post('/api/predictions/predict', json={
        'project_id': project_id,
        'project_type': 'residential',
        'total_area_sqft': 1200,
        'num_workers': 10,
        'planned_duration_days': 120,
    })
    assert pred_resp.status_code == 200
    prediction_id = pred_resp.get_json()['prediction_id']

    # Register User B — must NOT see or access User A's project or prediction
    reg_b = client_b.post('/api/auth/register', json={
        'email': 'beta@contractors.in',
        'password': 'StrongPassword123',
        'full_name': 'Beta Builder',
    })
    assert reg_b.status_code == 201

    assert client_b.get('/api/projects').get_json() == []
    assert client_b.get(f'/api/projects/{project_id}').status_code == 403
    assert client_b.delete(f'/api/projects/{project_id}').status_code == 403
    assert client_b.get(f'/api/predictions/{prediction_id}').status_code == 403
    assert client_b.get('/api/predictions/history').get_json() == []

    # User A can delete their own project
    assert client_a.delete(f'/api/projects/{project_id}').status_code == 200


def test_db_backed_rates_and_admin_update(tmp_path):
    app = _make_test_app(tmp_path)
    client = app.test_client()

    # Seed & fetch rates from DB
    summary = client.get('/api/rates/summary?region=west')
    assert summary.status_code == 200
    assert 'cement_opc_43' in summary.get_json()['materials']

    # Create admin user and sign in
    with app.app_context():
        admin = User(email='admin@contractors.in', full_name='Admin User', role='admin')
        admin.set_password('AdminPass123!')
        db.session.add(admin)
        db.session.commit()

    login_resp = client.post('/api/auth/login', json={
        'email': 'admin@contractors.in',
        'password': 'AdminPass123!',
    })
    assert login_resp.status_code == 200

    # Admin updates material rate -> persists in DB and generates alert
    upd = client.put('/api/rates/materials/cement_opc_43', json={'rate': 450})
    assert upd.status_code == 200
    upd_data = upd.get_json()
    assert upd_data['success'] is True
    assert upd_data['alert'] is not None

    alerts_resp = client.get('/api/rates/alerts?unread_only=true')
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.get_json()
    assert len(alerts) >= 1

    # Admin marks alert read
    mark_resp = client.post(f"/api/rates/alerts/{alerts[0]['id']}/read")
    assert mark_resp.status_code == 200


def test_legal_pages_and_modular_index(tmp_path):
    app = _make_test_app(tmp_path)
    client = app.test_client()

    for path in ['/terms', '/privacy', '/disclaimer']:
        resp = client.get(path)
        assert resp.status_code == 200

    index_resp = client.get('/')
    assert index_resp.status_code == 200
    body = index_resp.get_data(as_text=True)
    assert 'static/js/modules/core.js' in body
    assert 'static/js/modules/tenders.js' in body
    assert 'static/js/main.js' not in body


def test_govt_estimate_validation_and_history_delete(tmp_path):
    app = _make_test_app(tmp_path)
    client_a = app.test_client()
    client_b = app.test_client()

    # Negative dimensions on govt-estimate must return 400
    bad_resp = client_a.post('/api/predictions/govt-estimate', json={
        'work_type': 'building',
        'total_area_sqft': -100,
    })
    assert bad_resp.status_code == 400

    # Register user A and create a prediction
    assert client_a.post('/api/auth/register', json={
        'email': 'hist_a@contractors.in',
        'password': 'StrongPassword123',
        'full_name': 'Hist A',
    }).status_code == 201

    pred = client_a.post('/api/predictions/predict', json={
        'project_type': 'residential',
        'total_area_sqft': 1000,
        'num_workers': 10,
        'planned_duration_days': 120,
    })
    assert pred.status_code == 200
    pred_id = pred.get_json()['prediction_id']

    # User B cannot delete User A's prediction
    assert client_b.post('/api/auth/register', json={
        'email': 'hist_b@contractors.in',
        'password': 'StrongPassword123',
        'full_name': 'Hist B',
    }).status_code == 201
    assert client_b.delete(f'/api/predictions/{pred_id}').status_code == 403

    # User A clears their own history
    clr = client_a.delete('/api/predictions/history')
    assert clr.status_code == 200
    assert clr.get_json()['deleted'] == 1
    assert client_a.get('/api/predictions/history').get_json() == []


def test_csrf_enforced_and_password_reset_flow(tmp_path):
    # Verify CSRF blocks mutating API calls when token is omitted
    csrf_app = _make_test_app(tmp_path, csrf_enabled=True)
    csrf_client = csrf_app.test_client()
    blocked = csrf_client.post('/api/auth/register', json={
        'email': 'nocsrf@contractors.in',
        'password': 'StrongPassword123',
        'full_name': 'No CSRF',
    })
    assert blocked.status_code == 400
    assert 'CSRF' in blocked.get_json()['error']

    # Verify password reset flow end-to-end
    app = _make_test_app(tmp_path, csrf_enabled=False)
    client = app.test_client()
    assert client.post('/api/auth/register', json={
        'email': 'resetme@contractors.in',
        'password': 'OldPassword123',
        'full_name': 'Reset User',
    }).status_code == 201

    forgot = client.post('/api/auth/forgot-password', json={'email': 'resetme@contractors.in'})
    assert forgot.status_code == 200
    token = forgot.get_json()['dev_reset_token']
    assert token

    reset = client.post('/api/auth/reset-password', json={
        'token': token,
        'new_password': 'NewStrongPassword456',
    })
    assert reset.status_code == 200

    # Token is single-use
    reuse = client.post('/api/auth/reset-password', json={
        'token': token,
        'new_password': 'AnotherPassword789',
    })
    assert reuse.status_code == 400

    # Old password fails, new password succeeds
    assert client.post('/api/auth/login', json={
        'email': 'resetme@contractors.in',
        'password': 'OldPassword123',
    }).status_code == 401
    assert client.post('/api/auth/login', json={
        'email': 'resetme@contractors.in',
        'password': 'NewStrongPassword456',
    }).status_code == 200
