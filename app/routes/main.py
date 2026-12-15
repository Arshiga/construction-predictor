from flask import Blueprint, render_template, jsonify
from sqlalchemy import text
from app import db

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """Serve the main dashboard"""
    return render_template('index.html')


@main_bp.route('/terms')
def terms():
    """Serve Terms of Service page"""
    return render_template('legal/terms.html')


@main_bp.route('/privacy')
def privacy():
    """Serve Privacy Policy page"""
    return render_template('legal/privacy.html')


@main_bp.route('/disclaimer')
def disclaimer():
    """Serve Engineering Estimate & Data Disclaimer page"""
    return render_template('legal/disclaimer.html')


@main_bp.route('/health')
def health():
    """Health check endpoint verifying database and ML model readiness."""
    db_ok = True
    try:
        db.session.execute(text('SELECT 1'))
    except Exception:
        db_ok = False

    from app.routes.predictions import predictor
    ml_loaded = bool(getattr(predictor, 'is_loaded', False))

    status_code = 200 if db_ok else 503
    return jsonify({
        'status': 'healthy' if db_ok else 'unhealthy',
        'service': 'construction-cost-predictor',
        'database': 'connected' if db_ok else 'error',
        'ml_models_loaded': ml_loaded,
    }), status_code
