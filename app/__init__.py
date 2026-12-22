import os
import logging
from datetime import timedelta
from flask import Flask, jsonify, request, session
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect, CSRFError
from config import Config

db = SQLAlchemy()
migrate = Migrate()
limiter = Limiter(key_func=get_remote_address, default_limits=["200 per hour"])
csrf = CSRFProtect()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_app(config_class=Config, config_overrides=None):
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, 'templates'),
        static_folder=os.path.join(BASE_DIR, 'static'),
    )
    app.config.from_object(config_class)
    if config_overrides:
        app.config.update(config_overrides)

    log_level = getattr(logging, app.config.get('LOG_LEVEL', 'INFO'), logging.INFO)
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )
    app.logger.setLevel(log_level)

    is_production = app.config.get('IS_PRODUCTION', False)
    allowed_origins = app.config.get('ALLOWED_ORIGINS', '')
    if allowed_origins:
        origins = [o.strip() for o in allowed_origins.split(',') if o.strip()]
    elif is_production:
        origins = []
        app.logger.warning("ALLOWED_ORIGINS is not set in production; cross-origin API requests are disabled.")
    else:
        origins = ['http://localhost:5000', 'http://127.0.0.1:5000']

    CORS(app, resources={r"/api/*": {"origins": origins}}, supports_credentials=True)

    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(
        seconds=app.config.get('PERMANENT_SESSION_LIFETIME', 1800)
    )

    @app.before_request
    def make_session_permanent():
        session.permanent = True

    @app.after_request
    def set_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if is_production:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        return response

    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    csrf.init_app(app)

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        if request.path.startswith('/api/') or request.is_json:
            return jsonify({'error': 'CSRF token missing or invalid. Please refresh the page.'}), 400
        return e.description, 400

    from app.routes import predictions, projects, rates, admin, auth, tenders
    app.register_blueprint(auth.bp)
    app.register_blueprint(predictions.bp)
    app.register_blueprint(projects.bp)
    app.register_blueprint(rates.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(tenders.bp)

    from app.routes.main import main_bp
    app.register_blueprint(main_bp)

    migrations_dir = os.path.join(BASE_DIR, 'migrations')
    auto_create = app.config.get('TESTING') or os.environ.get('AUTO_CREATE_TABLES', 'false').lower() == 'true'
    if auto_create or not os.path.isdir(migrations_dir):
        with app.app_context():
            db.create_all()

    app.logger.info("Application started (env=%s)", app.config.get('ENVIRONMENT', 'development'))
    return app
