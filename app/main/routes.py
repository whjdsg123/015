from flask import render_template, jsonify, request
from flask_login import login_required, current_user
from app.main import main
from app.models import Meeting, Notification, Task
from app.services.notification_service import NotificationService
from datetime import datetime, timedelta


@main.route('/scheduler/status')
@login_required
def scheduler_status():
    if not current_user.can('send_notifications'):
        return jsonify({'error': 'Permission denied'}), 403
    
    from app.scheduler import get_scheduler_status
    status = get_scheduler_status()
    
    return jsonify(status)


@main.route('/scheduler/run-now/<job_id>', methods=['POST'])
@login_required
def run_scheduler_job_now(job_id):
    if not current_user.can('send_notifications'):
        return jsonify({'error': 'Permission denied'}), 403
    
    from app.scheduler import scheduler
    
    job = scheduler.get_job(job_id)
    if not job:
        return jsonify({'error': f'Job {job_id} not found'}), 404
    
    try:
        job.func()
        return jsonify({'message': f'Job {job_id} executed successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main.route('/')
@main.route('/index')
@login_required
def index():
    meetings = Meeting.query.filter(
        Meeting.status.in_([Meeting.STATUS_SCHEDULED, Meeting.STATUS_IN_PROGRESS])
    ).order_by(Meeting.start_time).limit(5).all()
    
    unread_notifications = NotificationService.get_user_notifications(
        current_user, unread_only=True, limit=10
    )
    
    tasks = Task.query.filter_by(
        assignee_id=current_user.id
    ).filter(
        Task.status.in_([Task.STATUS_PENDING, Task.STATUS_IN_PROGRESS])
    ).order_by(Task.deadline).limit(5).all()
    
    stats = {
        'upcoming_meetings': len([m for m in meetings if m.is_upcoming()]),
        'tasks_due': len(tasks),
        'unread_notifications': len(unread_notifications)
    }
    
    return jsonify({
        'message': 'Welcome to Meeting Management System',
        'user': current_user.username,
        'stats': stats,
        'meetings': [{'id': m.id, 'title': m.title, 'status': m.get_status_display()} for m in meetings],
        'tasks': [{'id': t.id, 'title': t.title, 'deadline': str(t.deadline) if t.deadline else None} for t in tasks]
    })


@main.route('/dashboard')
@login_required
def dashboard():
    from app.models import MeetingParticipant
    
    now = datetime.utcnow()
    
    upcoming_meetings = Meeting.query.filter(
        Meeting.status == Meeting.STATUS_SCHEDULED,
        Meeting.start_time > now
    ).order_by(Meeting.start_time).limit(5).all()
    
    ongoing_meetings = Meeting.query.filter_by(
        status=Meeting.STATUS_IN_PROGRESS
    ).all()
    
    pending_tasks = Task.query.filter_by(
        assignee_id=current_user.id
    ).filter(
        Task.status.in_([Task.STATUS_PENDING, Task.STATUS_IN_PROGRESS])
    ).order_by(Task.deadline).all()
    
    unread_count = NotificationService.get_unread_count(current_user)
    
    return jsonify({
        'upcoming_meetings': [
            {
                'id': m.id,
                'title': m.title,
                'start_time': str(m.start_time),
                'end_time': str(m.end_time),
                'location': m.location,
                'days_until': m.get_days_until_start()
            } for m in upcoming_meetings
        ],
        'ongoing_meetings': [
            {
                'id': m.id,
                'title': m.title,
                'start_time': str(m.start_time),
                'location': m.location
            } for m in ongoing_meetings
        ],
        'pending_tasks': [
            {
                'id': t.id,
                'title': t.title,
                'description': t.description,
                'deadline': str(t.deadline) if t.deadline else None,
                'priority': t.get_priority_display(),
                'status': t.get_status_display()
            } for t in pending_tasks
        ],
        'unread_notifications': unread_count
    })


@main.route('/health')
def health():
    return jsonify({'status': 'healthy', 'timestamp': datetime.utcnow().isoformat()})
