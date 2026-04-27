from flask import jsonify, request
from flask_login import login_required, current_user
from app.outcomes import outcomes
from app import db
from app.models import Meeting, Outcome, OutcomeAttachment, User
from app.services.outcome_service import OutcomeService
from app.services.notification_service import NotificationService
from datetime import datetime


@outcomes.route('/', methods=['GET'])
@login_required
def list_outcomes():
    status = request.args.get('status')
    outcome_type = request.args.get('type')
    meeting_id = request.args.get('meeting_id')
    
    query = Outcome.query
    
    if status:
        query = query.filter_by(status=status)
    if outcome_type:
        query = query.filter_by(outcome_type=outcome_type)
    if meeting_id:
        query = query.filter_by(meeting_id=int(meeting_id))
    
    query = query.filter(
        (Outcome.submitter_id == current_user.id) |
        (current_user.can('approve_outcome'))
    )
    
    outcomes_list = query.order_by(Outcome.created_at.desc()).all()
    
    return jsonify({
        'outcomes': [
            {
                'id': o.id,
                'meeting_id': o.meeting_id,
                'title': o.title,
                'description': o.description,
                'outcome_type': o.get_type_display(),
                'outcome_type_code': o.outcome_type,
                'status': o.get_status_display(),
                'status_code': o.status,
                'submitter': o.submitter.name if o.submitter else None,
                'similarity_score': o.similarity_score,
                'similar_outcome_id': o.similar_outcome_id,
                'similar_reason': o.similar_reason,
                'keywords': o.keywords,
                'reviewer': o.reviewer.name if o.reviewer else None,
                'review_comments': o.review_comments,
                'created_at': str(o.created_at),
                'updated_at': str(o.updated_at)
            } for o in outcomes_list
        ]
    })


@outcomes.route('/', methods=['POST'])
@login_required
def create_outcome():
    if not current_user.can('submit_outcome'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    meeting_id = data.get('meeting_id')
    meeting = Meeting.query.get(meeting_id) if meeting_id else None
    
    outcome, message = OutcomeService.create_outcome(data, current_user, meeting)
    
    return jsonify({
        'message': message,
        'outcome': {
            'id': outcome.id,
            'title': outcome.title,
            'status': outcome.get_status_display()
        }
    }), 201


@outcomes.route('/<int:outcome_id>', methods=['GET'])
@login_required
def get_outcome(outcome_id):
    outcome = Outcome.query.get_or_404(outcome_id)
    
    if outcome.submitter_id != current_user.id and not current_user.can('approve_outcome'):
        return jsonify({'error': 'Permission denied'}), 403
    
    return jsonify({
        'outcome': {
            'id': outcome.id,
            'meeting_id': outcome.meeting_id,
            'title': outcome.title,
            'description': outcome.description,
            'content': outcome.content,
            'outcome_type': o.get_type_display(),
            'outcome_type_code': outcome.outcome_type,
            'status': outcome.get_status_display(),
            'status_code': outcome.status,
            'submitter': {
                'id': outcome.submitter.id,
                'name': outcome.submitter.name
            } if outcome.submitter else None,
            'similarity_score': outcome.similarity_score,
            'similar_outcome_id': outcome.similar_outcome_id,
            'similar_reason': outcome.similar_reason,
            'keywords': outcome.keywords,
            'reviewer': {
                'id': outcome.reviewer.id,
                'name': outcome.reviewer.name
            } if outcome.reviewer else None,
            'review_comments': outcome.review_comments,
            'created_at': str(outcome.created_at),
            'updated_at': str(outcome.updated_at)
        }
    })


@outcomes.route('/<int:outcome_id>', methods=['PUT'])
@login_required
def update_outcome(outcome_id):
    outcome = Outcome.query.get_or_404(outcome_id)
    
    if outcome.submitter_id != current_user.id:
        return jsonify({'error': 'Permission denied'}), 403
    
    if outcome.status not in [Outcome.STATUS_DRAFT, Outcome.STATUS_REJECTED]:
        return jsonify({'error': 'Cannot update outcome in current status'}), 400
    
    data = request.get_json()
    
    for key, value in data.items():
        if hasattr(outcome, key) and key not in ['id', 'created_at', 'updated_at', 'submitter_id', 'status']:
            setattr(outcome, key, value)
    
    db.session.commit()
    
    return jsonify({
        'message': 'Outcome updated successfully',
        'outcome': {
            'id': outcome.id,
            'title': outcome.title
        }
    })


@outcomes.route('/<int:outcome_id>/submit', methods=['POST'])
@login_required
def submit_outcome(outcome_id):
    outcome = Outcome.query.get_or_404(outcome_id)
    
    if outcome.submitter_id != current_user.id:
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = OutcomeService.submit_outcome(outcome)
    
    if not success:
        return jsonify({'error': message}), 400
    
    is_similar, score, similar = OutcomeService.check_similarity(outcome)
    
    if is_similar:
        NotificationService.send_outcome_similar_notification(outcome, similar)
    
    return jsonify({
        'message': message,
        'similarity_check': {
            'is_similar': is_similar,
            'score': score,
            'similar_outcome': {
                'id': similar.id,
                'title': similar.title
            } if similar else None
        },
        'status': outcome.get_status_display()
    })


@outcomes.route('/for-review', methods=['GET'])
@login_required
def get_outcomes_for_review():
    if not current_user.can('approve_outcome'):
        return jsonify({'error': 'Permission denied'}), 403
    
    outcomes_list = OutcomeService.get_outcomes_for_review()
    
    return jsonify({
        'outcomes': [
            {
                'id': o.id,
                'meeting_id': o.meeting_id,
                'title': o.title,
                'description': o.description,
                'outcome_type': o.get_type_display(),
                'status': o.get_status_display(),
                'submitter': o.submitter.name if o.submitter else None,
                'similarity_score': o.similarity_score,
                'similar_reason': o.similar_reason,
                'created_at': str(o.created_at)
            } for o in outcomes_list
        ]
    })


@outcomes.route('/<int:outcome_id>/review', methods=['POST'])
@login_required
def review_outcome(outcome_id):
    outcome = Outcome.query.get_or_404(outcome_id)
    
    if not current_user.can('approve_outcome'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    action = data.get('action')
    comments = data.get('comments', '')
    
    if action not in ['approve', 'reject']:
        return jsonify({'error': 'Invalid action'}), 400
    
    success, message = OutcomeService.review_outcome(outcome, action, comments, current_user)
    
    if success:
        NotificationService.send_outcome_review_notification(outcome, action)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@outcomes.route('/<int:outcome_id>/archive', methods=['POST'])
@login_required
def archive_outcome(outcome_id):
    outcome = Outcome.query.get_or_404(outcome_id)
    
    if not current_user.can('approve_outcome'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = OutcomeService.archive_outcome(outcome)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@outcomes.route('/archived', methods=['GET'])
@login_required
def get_archived_outcomes():
    outcome_type = request.args.get('type')
    meeting_id = request.args.get('meeting_id')
    
    outcomes_list = OutcomeService.get_archived_outcomes(meeting_id, outcome_type)
    
    return jsonify({
        'outcomes': [
            {
                'id': o.id,
                'meeting_id': o.meeting_id,
                'title': o.title,
                'description': o.description,
                'outcome_type': o.get_type_display(),
                'submitter': o.submitter.name if o.submitter else None,
                'keywords': o.keywords,
                'created_at': str(o.created_at)
            } for o in outcomes_list
        ]
    })


@outcomes.route('/check-similarity', methods=['POST'])
@login_required
def check_similarity():
    data = request.get_json()
    
    content = data.get('content', '')
    title = data.get('title', '')
    keywords = data.get('keywords', '')
    
    temp_outcome = Outcome(
        title=title,
        content=content,
        keywords=keywords
    )
    
    from app import db as temp_db
    temp_db.session.add(temp_outcome)
    temp_db.session.flush()
    
    is_similar, score, similar = OutcomeService.check_similarity(temp_outcome)
    
    temp_db.session.rollback()
    
    return jsonify({
        'is_similar': is_similar,
        'similarity_score': score,
        'similar_outcome': {
            'id': similar.id,
            'title': similar.title
        } if similar else None
    })


@outcomes.route('/my', methods=['GET'])
@login_required
def get_my_outcomes():
    status = request.args.get('status')
    
    outcomes_list = OutcomeService.get_user_outcomes(current_user, status)
    
    return jsonify({
        'outcomes': [
            {
                'id': o.id,
                'meeting_id': o.meeting_id,
                'title': o.title,
                'outcome_type': o.get_type_display(),
                'status': o.get_status_display(),
                'created_at': str(o.created_at),
                'updated_at': str(o.updated_at)
            } for o in outcomes_list
        ]
    })
