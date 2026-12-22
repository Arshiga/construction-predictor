import html
import logging
from flask import Blueprint, request, jsonify
from sqlalchemy import func
from app import db, limiter
from app.models.database import Project, Prediction
from app.routes.auth import get_current_user, is_admin_session, login_required

bp = Blueprint('projects', __name__, url_prefix='/api/projects')
logger = logging.getLogger(__name__)

VALID_PROJECT_TYPES = {'residential', 'commercial', 'industrial', 'infrastructure'}
VALID_MATERIAL_QUALITY = {'economy', 'standard', 'premium'}
VALID_COMPLEXITY = {'low', 'medium', 'high'}
VALID_WEATHER_RISK = {'low', 'moderate', 'high'}


def _owns_or_admin(project: Project, user) -> bool:
    if is_admin_session():
        return True
    return bool(user and project.user_id == user.id)


def _validate_project_payload(data: dict, partial: bool = False):
    errors = []
    if not partial:
        required_fields = ['name', 'project_type', 'total_area_sqft', 'num_workers', 'planned_duration_days']
        missing_fields = [f for f in required_fields if f not in data]
        if missing_fields:
            return [f'Missing required fields: {missing_fields}']

    if 'project_type' in data and data.get('project_type') not in VALID_PROJECT_TYPES:
        errors.append(f"Invalid project_type. Must be one of: {', '.join(sorted(VALID_PROJECT_TYPES))}")

    if 'total_area_sqft' in data:
        try:
            area = float(data['total_area_sqft'])
            if area <= 0 or area > 10000000:
                errors.append("total_area_sqft must be between 1 and 10,000,000")
        except (ValueError, TypeError):
            errors.append("total_area_sqft must be a number")

    if 'num_workers' in data:
        try:
            workers = int(data['num_workers'])
            if workers <= 0 or workers > 50000:
                errors.append("num_workers must be between 1 and 50,000")
        except (ValueError, TypeError):
            errors.append("num_workers must be a number")

    if 'planned_duration_days' in data:
        try:
            days = int(data['planned_duration_days'])
            if days <= 0 or days > 36500:
                errors.append("planned_duration_days must be between 1 and 36,500")
        except (ValueError, TypeError):
            errors.append("planned_duration_days must be a number")

    if 'material_quality' in data and data['material_quality'] not in VALID_MATERIAL_QUALITY:
        errors.append(f"Invalid material_quality. Must be one of: {', '.join(sorted(VALID_MATERIAL_QUALITY))}")

    if 'complexity_level' in data and data['complexity_level'] not in VALID_COMPLEXITY:
        errors.append(f"Invalid complexity_level. Must be one of: {', '.join(sorted(VALID_COMPLEXITY))}")

    if 'weather_risk_zone' in data and data['weather_risk_zone'] not in VALID_WEATHER_RISK:
        errors.append(f"Invalid weather_risk_zone. Must be one of: {', '.join(sorted(VALID_WEATHER_RISK))}")

    return errors


@bp.route('', methods=['GET'])
@login_required
def get_projects():
    """Get projects belonging to the signed-in user (or all for admin)."""
    user = get_current_user()
    query = Project.query
    if not is_admin_session():
        query = query.filter_by(user_id=user.id)
    projects = query.order_by(Project.created_at.desc()).all()
    return jsonify([p.to_dict() for p in projects]), 200


@bp.route('', methods=['POST'])
@login_required
@limiter.limit("20 per minute")
def create_project():
    """Create a new project scoped to the signed-in user."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    errors = _validate_project_payload(data, partial=False)
    if errors:
        return jsonify({'error': 'Validation failed', 'details': errors}), 400

    user = get_current_user()
    project = Project(
        user_id=user.id,
        name=html.escape(str(data['name']).strip()[:200]),
        project_type=data['project_type'],
        location=html.escape(str(data.get('location', 'Unknown')).strip()[:100]),
        total_area_sqft=float(data['total_area_sqft']),
        num_floors=max(1, int(data.get('num_floors', 1))),
        num_workers=int(data['num_workers']),
        planned_duration_days=int(data['planned_duration_days']),
        material_quality=data.get('material_quality', 'standard'),
        complexity_level=data.get('complexity_level', 'medium'),
        has_basement=bool(data.get('has_basement', False)),
        weather_risk_zone=data.get('weather_risk_zone', 'moderate'),
        contractor_experience_years=max(0, int(data.get('contractor_experience_years', 5))),
    )

    db.session.add(project)
    db.session.commit()
    logger.info("Project %s created by user %s", project.id, user.id)

    return jsonify(project.to_dict()), 201


@bp.route('/<int:project_id>', methods=['GET'])
@login_required
def get_project(project_id):
    """Get a specific project owned by the signed-in user."""
    project = db.session.get(Project, project_id)
    if not project:
        return jsonify({'error': 'Project not found'}), 404

    user = get_current_user()
    if not _owns_or_admin(project, user):
        return jsonify({'error': 'Forbidden'}), 403

    result = project.to_dict()
    predictions = Prediction.query.filter_by(project_id=project_id).order_by(
        Prediction.created_at.desc()
    ).all()
    result['predictions'] = [p.to_dict() for p in predictions]
    return jsonify(result), 200


@bp.route('/<int:project_id>', methods=['PUT'])
@login_required
def update_project(project_id):
    """Update a project owned by the signed-in user."""
    project = db.session.get(Project, project_id)
    if not project:
        return jsonify({'error': 'Project not found'}), 404

    user = get_current_user()
    if not _owns_or_admin(project, user):
        return jsonify({'error': 'Forbidden'}), 403

    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    errors = _validate_project_payload(data, partial=True)
    if errors:
        return jsonify({'error': 'Validation failed', 'details': errors}), 400

    if 'name' in data:
        project.name = html.escape(str(data['name']).strip()[:200])
    if 'location' in data:
        project.location = html.escape(str(data['location']).strip()[:100])

    updatable_fields = [
        'project_type', 'total_area_sqft', 'num_floors',
        'num_workers', 'planned_duration_days', 'material_quality',
        'complexity_level', 'has_basement', 'weather_risk_zone',
        'contractor_experience_years', 'actual_cost', 'actual_duration_days'
    ]
    for field in updatable_fields:
        if field in data:
            setattr(project, field, data[field])

    db.session.commit()
    logger.info("Project %s updated by user %s", project_id, user.id)
    return jsonify(project.to_dict()), 200


@bp.route('/<int:project_id>', methods=['DELETE'])
@login_required
def delete_project(project_id):
    """Delete a project owned by the signed-in user."""
    project = db.session.get(Project, project_id)
    if not project:
        return jsonify({'error': 'Project not found'}), 404

    user = get_current_user()
    if not _owns_or_admin(project, user):
        return jsonify({'error': 'Forbidden'}), 403

    Prediction.query.filter_by(project_id=project_id).delete()
    db.session.delete(project)
    db.session.commit()
    logger.info("Project %s deleted by user %s", project_id, user.id)

    return jsonify({'message': 'Project deleted successfully'}), 200


@bp.route('/<int:project_id>/complete', methods=['POST'])
@login_required
def complete_project(project_id):
    """Mark a project as complete with actual values."""
    project = db.session.get(Project, project_id)
    if not project:
        return jsonify({'error': 'Project not found'}), 404

    user = get_current_user()
    if not _owns_or_admin(project, user):
        return jsonify({'error': 'Forbidden'}), 403

    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    if 'actual_cost' not in data or 'actual_duration_days' not in data:
        return jsonify({'error': 'Both actual_cost and actual_duration_days are required'}), 400

    try:
        actual_cost = float(data['actual_cost'])
        if actual_cost <= 0:
            return jsonify({'error': 'actual_cost must be positive'}), 400
    except (ValueError, TypeError):
        return jsonify({'error': 'actual_cost must be a number'}), 400

    try:
        actual_days = int(data['actual_duration_days'])
        if actual_days <= 0:
            return jsonify({'error': 'actual_duration_days must be positive'}), 400
    except (ValueError, TypeError):
        return jsonify({'error': 'actual_duration_days must be a number'}), 400

    project.actual_cost = actual_cost
    project.actual_duration_days = actual_days
    db.session.commit()
    logger.info("Project %s marked complete by user %s", project_id, user.id)

    predictions = Prediction.query.filter_by(project_id=project_id).all()
    accuracy_report = []

    for pred in predictions:
        cost_error = abs(pred.predicted_cost - project.actual_cost) / project.actual_cost * 100
        delay_actual = project.actual_duration_days - project.planned_duration_days
        delay_error = abs(pred.predicted_delay_days - delay_actual)

        accuracy_report.append({
            'prediction_id': pred.id,
            'cost_error_percent': round(cost_error, 2),
            'delay_error_days': round(delay_error, 1),
            'predicted_cost': pred.predicted_cost,
            'actual_cost': project.actual_cost,
            'predicted_delay': pred.predicted_delay_days,
            'actual_delay': delay_actual
        })

    return jsonify({
        'project': project.to_dict(),
        'accuracy_report': accuracy_report
    }), 200


@bp.route('/stats', methods=['GET'])
def get_stats():
    """Get statistics scoped to the signed-in user (zeroed preview for guests)."""
    user = get_current_user()
    if not user and not is_admin_session():
        return jsonify({
            'authenticated': False,
            'total_projects': 0,
            'completed_projects': 0,
            'total_predictions': 0,
            'average_risk_score': 0,
            'project_type_distribution': {},
        }), 200

    project_query = Project.query
    prediction_query = Prediction.query
    avg_query = db.session.query(func.avg(Prediction.risk_score))
    type_query = db.session.query(Project.project_type, func.count(Project.id))

    if not is_admin_session():
        project_query = project_query.filter_by(user_id=user.id)
        prediction_query = prediction_query.filter_by(user_id=user.id)
        avg_query = avg_query.filter(Prediction.user_id == user.id)
        type_query = type_query.filter(Project.user_id == user.id)

    total_projects = project_query.count()
    completed_projects = project_query.filter(Project.actual_cost.isnot(None)).count()
    total_predictions = prediction_query.count()
    avg_risk = avg_query.scalar() or 0
    type_counts = type_query.group_by(Project.project_type).all()

    return jsonify({
        'authenticated': True,
        'total_projects': total_projects,
        'completed_projects': completed_projects,
        'total_predictions': total_predictions,
        'average_risk_score': round(avg_risk, 1),
        'project_type_distribution': {t: c for t, c in type_counts}
    }), 200
