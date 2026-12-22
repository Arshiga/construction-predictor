import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _resolve_database_uri() -> str:
    uri = os.environ.get('DATABASE_URL') or f'sqlite:///{os.path.join(BASE_DIR, "construction.db")}'
    if uri.startswith('postgres://'):
        uri = uri.replace('postgres://', 'postgresql://', 1)
    return uri


class Config:
    ENVIRONMENT = os.environ.get('FLASK_ENV', os.environ.get('ENVIRONMENT', 'development')).lower()
    IS_PRODUCTION = ENVIRONMENT == 'production'

    # Require explicit SECRET_KEY in production so multi-worker sessions stay valid
    SECRET_KEY = os.environ.get('SECRET_KEY')
    if not SECRET_KEY:
        if IS_PRODUCTION:
            raise RuntimeError("SECRET_KEY environment variable must be set in production")
        SECRET_KEY = secrets.token_hex(32)

    SQLALCHEMY_DATABASE_URI = _resolve_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}

    # Session security
    PERMANENT_SESSION_LIFETIME = int(os.environ.get('PERMANENT_SESSION_LIFETIME', 1800))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = IS_PRODUCTION
    WTF_CSRF_ENABLED = os.environ.get('WTF_CSRF_ENABLED', 'true').lower() == 'true'
    WTF_CSRF_TIME_LIMIT = 3600

    # CORS allowed origins (comma-separated)
    ALLOWED_ORIGINS = os.environ.get('ALLOWED_ORIGINS', '').strip()

    # ML Model paths
    MODEL_DIR = os.path.join(BASE_DIR, 'trained_models')
    COST_MODEL_PATH = os.path.join(MODEL_DIR, 'cost_model.joblib')
    DELAY_MODEL_PATH = os.path.join(MODEL_DIR, 'delay_model.joblib')
    PREPROCESSOR_PATH = os.path.join(MODEL_DIR, 'preprocessor.joblib')

    # Rate limiting (use Redis in production multi-worker setups)
    RATELIMIT_DEFAULT = os.environ.get('RATELIMIT_DEFAULT', '200 per hour')
    RATELIMIT_STORAGE_URI = (
        os.environ.get('RATELIMIT_STORAGE_URI')
        or os.environ.get('REDIS_URL')
        or 'memory://'
    )

    # Logging
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()

    # Billing / Razorpay readiness (disabled during Free Beta)
    BILLING_ENABLED = os.environ.get('BILLING_ENABLED', 'false').lower() == 'true'
    RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', '').strip()
    RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', '').strip()
    RAZORPAY_WEBHOOK_SECRET = os.environ.get('RAZORPAY_WEBHOOK_SECRET', '').strip()
