import html
import logging
import re
from datetime import datetime, timezone
from functools import wraps
from flask import Blueprint, request, jsonify, session
from app import db, limiter
from app.models.database import User

bp = Blueprint('auth', __name__, url_prefix='/api/auth')
logger = logging.getLogger(__name__)

EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')


def get_current_user():
    """Return currently authenticated active User or None."""
    user_id = session.get('user_id')
    if not user_id:
        return None
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        session.pop('user_id', None)
        session.pop('user_role', None)
        return None
    return user


def is_admin_session() -> bool:
    """Return True if current session has admin privileges."""
    if session.get('admin_logged_in'):
        return True
    user = get_current_user()
    return bool(user and user.role == 'admin')


def login_required(f):
    """Require an authenticated user account for route access."""
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required. Please sign in.'}), 401
        return f(*args, **kwargs)
    return decorated


@bp.route('/register', methods=['POST'])
@limiter.limit("10 per minute")
def register():
    """Register a new contractor/estimator account."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    email = str(data.get('email', '')).strip().lower()
    password = data.get('password', '')
    full_name = str(data.get('full_name', '')).strip()
    company_name = str(data.get('company_name', '')).strip()

    if not EMAIL_PATTERN.match(email) or len(email) > 255:
        return jsonify({'error': 'Please enter a valid email address'}), 400

    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        return jsonify({'error': 'Password must be between 8 and 128 characters'}), 400

    if len(full_name) < 2:
        return jsonify({'error': 'Full name must be at least 2 characters'}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'An account with this email already exists'}), 409

    user = User(
        email=email,
        full_name=html.escape(full_name[:120]),
        company_name=html.escape(company_name[:200]) if company_name else None,
        role='user',
        last_login_at=datetime.now(timezone.utc),
    )
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    session['user_id'] = user.id
    session['user_role'] = user.role
    session.permanent = True
    logger.info("New user registered: id=%s", user.id)

    return jsonify({'success': True, 'user': user.to_dict()}), 201


@bp.route('/login', methods=['POST'])
@limiter.limit("10 per minute")
def login():
    """Authenticate an existing user account."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    email = str(data.get('email', '')).strip().lower()
    password = data.get('password', '')

    if not email or not isinstance(password, str) or not password:
        return jsonify({'error': 'Email and password are required'}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        logger.warning("Failed user login attempt for email=%s", email)
        return jsonify({'error': 'Invalid email or password'}), 401

    if not user.is_active:
        return jsonify({'error': 'Account is disabled. Contact support.'}), 403

    user.last_login_at = datetime.now(timezone.utc)
    db.session.commit()

    session['user_id'] = user.id
    session['user_role'] = user.role
    if user.role == 'admin':
        session['admin_logged_in'] = True
    session.permanent = True

    return jsonify({'success': True, 'user': user.to_dict()}), 200


@bp.route('/logout', methods=['POST'])
def logout():
    """Clear current user session."""
    session.pop('user_id', None)
    session.pop('user_role', None)
    session.pop('admin_logged_in', None)
    return jsonify({'success': True}), 200


@bp.route('/me', methods=['GET'])
def me():
    """Return current authenticated user profile."""
    user = get_current_user()
    if not user:
        return jsonify({'authenticated': False, 'user': None}), 200
    return jsonify({'authenticated': True, 'user': user.to_dict()}), 200
