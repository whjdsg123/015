from flask import jsonify, request
from flask_login import login_required, current_user
from app.meetings import meetings
from app import db
from app.models import Meeting, Topic, MeetingMinutes, Task, MeetingParticipant, User
from app.services.meeting_service import MeetingService
from app.services.notification_service import NotificationService
from datetime import datetime


@meetings.route('/', methods=['GET'])
@login_required
def list_meetings():
    status = request.args.get('status')
    meetings_query = Meeting.query
    
    if status:
        meetings_query = meetings_query.filter_by(status=status)
    
    meetings_list = meetings_query.order_by(Meeting.created_at.desc()).all()
    
    return jsonify({
        'meetings': [
            {
                'id': m.id,
                'title': m.title,
                'description': m.description,
                'level': m.get_level_display(),
                'status': m.get_status_display(),
                'start_time': str(m.start_time) if m.start_time else None,
                'end_time': str(m.end_time) if m.end_time else None,
                'location': m.location,
                'creator': m.creator.name if m.creator else None
            } for m in meetings_list
        ]
    })


@meetings.route('/', methods=['POST'])
@login_required
def create_meeting():
    if not current_user.can('create_meeting'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    meeting, message = MeetingService.create_meeting(data, current_user)
    
    if not meeting:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'meeting': {
            'id': meeting.id,
            'title': meeting.title,
            'status': meeting.get_status_display()
        }
    }), 201


@meetings.route('/<int:meeting_id>', methods=['GET'])
@login_required
def get_meeting(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    return jsonify({
        'meeting': {
            'id': meeting.id,
            'title': meeting.title,
            'description': meeting.description,
            'level': meeting.get_level_display(),
            'level_code': meeting.level,
            'status': meeting.get_status_display(),
            'status_code': meeting.status,
            'start_time': str(meeting.start_time) if meeting.start_time else None,
            'end_time': str(meeting.end_time) if meeting.end_time else None,
            'location': meeting.location,
            'expected_attendees': meeting.expected_attendees,
            'actual_attendees': meeting.actual_attendees,
            'creator': {
                'id': meeting.creator.id,
                'name': meeting.creator.name
            } if meeting.creator else None,
            'created_at': str(meeting.created_at)
        }
    })


@meetings.route('/<int:meeting_id>', methods=['PUT'])
@login_required
def update_meeting(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if meeting.creator_id != current_user.id and not current_user.can('create_meeting'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    meeting = MeetingService.update_meeting(meeting, data)
    
    return jsonify({
        'message': 'Meeting updated successfully',
        'meeting': {
            'id': meeting.id,
            'title': meeting.title
        }
    })


@meetings.route('/<int:meeting_id>/start-topic-collection', methods=['POST'])
@login_required
def start_topic_collection(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not current_user.can('approve_topic'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = MeetingService.start_topic_collection(meeting)
    
    if not success:
        return jsonify({'error': message}), 400
    
    return jsonify({'message': message})


@meetings.route('/<int:meeting_id>/topics', methods=['GET'])
@login_required
def list_topics(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    topics = meeting.topics.order_by(Topic.order, Topic.created_at).all()
    
    return jsonify({
        'topics': [
            {
                'id': t.id,
                'title': t.title,
                'description': t.description,
                'proposer_name': t.proposer_name,
                'proposer_department': t.proposer_department,
                'status': t.get_status_display(),
                'status_code': t.status,
                'estimated_duration': t.estimated_duration,
                'order': t.order,
                'created_at': str(t.created_at)
            } for t in topics
        ]
    })


@meetings.route('/<int:meeting_id>/topics', methods=['POST'])
@login_required
def submit_topic(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not current_user.can('submit_topic'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    topic, message = MeetingService.submit_topic(meeting, data, current_user)
    
    if not topic:
        return jsonify({'error': message}), 400
    
    NotificationService.send_topic_submitted_notification(topic, meeting)
    
    return jsonify({
        'message': message,
        'topic': {
            'id': topic.id,
            'title': topic.title,
            'status': topic.get_status_display()
        }
    }), 201


@meetings.route('/<int:meeting_id>/topics/<int:topic_id>/review', methods=['POST'])
@login_required
def review_topic(meeting_id, topic_id):
    topic = Topic.query.get_or_404(topic_id)
    
    if not current_user.can('approve_topic'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    action = data.get('action')
    comments = data.get('comments', '')
    
    if action not in ['approve', 'reject']:
        return jsonify({'error': 'Invalid action'}), 400
    
    success, message = MeetingService.review_topic(topic, action, comments, current_user)
    
    if success:
        NotificationService.send_topic_review_notification(topic, action)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@meetings.route('/<int:meeting_id>/participants', methods=['GET'])
@login_required
def list_participants(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    participants = meeting.participants.all()
    
    return jsonify({
        'participants': [
            {
                'id': p.id,
                'user_id': p.user_id,
                'user_name': p.user.name if p.user else None,
                'role': p.get_role_display(),
                'status': p.get_status_display(),
                'is_actual_attendee': p.is_actual_attendee,
                'sign_in_time': str(p.sign_in_time) if p.sign_in_time else None
            } for p in participants
        ]
    })


@meetings.route('/<int:meeting_id>/participants', methods=['POST'])
@login_required
def add_participant(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not current_user.can('create_meeting'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    user_id = data.get('user_id')
    role = data.get('role', 'attendee')
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    participant, message = MeetingService.add_participant(meeting, user, role)
    
    return jsonify({
        'message': message,
        'participant': {
            'id': participant.id,
            'user_name': user.name
        }
    })


@meetings.route('/<int:meeting_id>/start', methods=['POST'])
@login_required
def start_meeting(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not current_user.can('create_meeting'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = MeetingService.start_meeting(meeting)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@meetings.route('/<int:meeting_id>/complete', methods=['POST'])
@login_required
def complete_meeting(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not current_user.can('create_meeting'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = MeetingService.complete_meeting(meeting)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@meetings.route('/<int:meeting_id>/minutes', methods=['GET'])
@login_required
def get_minutes(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    minutes = meeting.minutes
    
    if not minutes:
        return jsonify({'minutes': None})
    
    return jsonify({
        'minutes': {
            'id': minutes.id,
            'content': minutes.content,
            'summary': minutes.summary,
            'status': minutes.get_status_display(),
            'status_code': minutes.status,
            'author': minutes.author.name if minutes.author else None,
            'reviewer': minutes.reviewer.name if minutes.reviewer else None,
            'review_comments': minutes.review_comments,
            'created_at': str(minutes.created_at),
            'updated_at': str(minutes.updated_at)
        }
    })


@meetings.route('/<int:meeting_id>/minutes', methods=['POST'])
@login_required
def create_minutes(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    data = request.get_json()
    
    minutes = MeetingService.create_minutes(meeting, data, current_user)
    
    return jsonify({
        'message': 'Minutes saved successfully',
        'minutes': {
            'id': minutes.id,
            'status': minutes.get_status_display()
        }
    })


@meetings.route('/<int:meeting_id>/minutes/submit', methods=['POST'])
@login_required
def submit_minutes(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not meeting.minutes:
        return jsonify({'error': 'No minutes found'}), 404
    
    success, message = MeetingService.submit_minutes_for_review(meeting.minutes)
    
    if success:
        NotificationService.send_minutes_for_review_notification(meeting.minutes, meeting)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@meetings.route('/<int:meeting_id>/minutes/review', methods=['POST'])
@login_required
def review_minutes(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not meeting.minutes:
        return jsonify({'error': 'No minutes found'}), 404
    
    if not current_user.can('approve_topic'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    action = data.get('action')
    comments = data.get('comments', '')
    
    if action not in ['approve', 'reject']:
        return jsonify({'error': 'Invalid action'}), 400
    
    success, message = MeetingService.review_minutes(meeting.minutes, action, comments, current_user)
    
    if success:
        NotificationService.send_minutes_review_notification(meeting.minutes, action)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@meetings.route('/<int:meeting_id>/tasks', methods=['GET'])
@login_required
def list_tasks(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    tasks = meeting.tasks.order_by(Task.deadline).all()
    
    return jsonify({
        'tasks': [
            {
                'id': t.id,
                'title': t.title,
                'description': t.description,
                'status': t.get_status_display(),
                'status_code': t.status,
                'assignee': t.assignee.name if t.assignee else None,
                'deadline': str(t.deadline) if t.deadline else None,
                'priority': t.get_priority_display(),
                'progress': t.progress
            } for t in tasks
        ]
    })


@meetings.route('/<int:meeting_id>/tasks', methods=['POST'])
@login_required
def create_task(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    data = request.get_json()
    
    task = MeetingService.create_task(meeting, data, current_user)
    
    if task.assignee_id:
        NotificationService.send_task_assigned_notification(task, meeting)
    
    return jsonify({
        'message': 'Task created successfully',
        'task': {
            'id': task.id,
            'title': task.title
        }
    }), 201


@meetings.route('/<int:meeting_id>/archive', methods=['POST'])
@login_required
def archive_meeting(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not current_user.can('create_meeting'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = MeetingService.archive_meeting(meeting)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400
