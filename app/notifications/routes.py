from flask import jsonify, request
from flask_login import login_required, current_user
from app.notifications import notifications
from app import db
from app.models import Notification, Meeting, Task
from app.services.notification_service import NotificationService
from datetime import datetime


@notifications.route('/', methods=['GET'])
@login_required
def list_notifications():
    unread_only = request.args.get('unread_only', 'false').lower() == 'true'
    limit = request.args.get('limit', type=int)
    
    notifications_list = NotificationService.get_user_notifications(
        current_user, unread_only=unread_only, limit=limit
    )
    
    return jsonify({
        'notifications': [
            {
                'id': n.id,
                'meeting_id': n.meeting_id,
                'title': n.title,
                'content': n.content,
                'notification_type': n.get_type_display(),
                'notification_type_code': n.notification_type,
                'priority': n.get_priority_display(),
                'priority_code': n.priority,
                'is_read': n.is_read,
                'read_at': str(n.read_at) if n.read_at else None,
                'is_email_sent': n.is_email_sent,
                'email_sent_at': str(n.email_sent_at) if n.email_sent_at else None,
                'related_type': n.related_type,
                'related_id': n.related_id,
                'link_url': n.link_url,
                'created_at': str(n.created_at)
            } for n in notifications_list
        ],
        'unread_count': NotificationService.get_unread_count(current_user)
    })


@notifications.route('/unread-count', methods=['GET'])
@login_required
def get_unread_count():
    count = NotificationService.get_unread_count(current_user)
    
    return jsonify({
        'unread_count': count
    })


@notifications.route('/<int:notification_id>', methods=['GET'])
@login_required
def get_notification(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.user_id != current_user.id:
        return jsonify({'error': 'Permission denied'}), 403
    
    return jsonify({
        'notification': {
            'id': notification.id,
            'meeting_id': notification.meeting_id,
            'title': notification.title,
            'content': notification.content,
            'notification_type': notification.get_type_display(),
            'priority': notification.get_priority_display(),
            'is_read': notification.is_read,
            'read_at': str(notification.read_at) if notification.read_at else None,
            'related_type': notification.related_type,
            'related_id': notification.related_id,
            'link_url': notification.link_url,
            'created_at': str(notification.created_at)
        }
    })


@notifications.route('/<int:notification_id>/read', methods=['POST'])
@login_required
def mark_as_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.user_id != current_user.id:
        return jsonify({'error': 'Permission denied'}), 403
    
    success = NotificationService.mark_as_read(notification)
    db.session.commit()
    
    return jsonify({
        'message': 'Notification marked as read' if success else 'Notification already read',
        'is_read': notification.is_read
    })


@notifications.route('/read-all', methods=['POST'])
@login_required
def mark_all_as_read():
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).all()
    
    count = 0
    for notification in unread_notifications:
        if NotificationService.mark_as_read(notification):
            count += 1
    
    db.session.commit()
    
    return jsonify({
        'message': f'Marked {count} notifications as read',
        'marked_count': count
    })


@notifications.route('/types', methods=['GET'])
@login_required
def get_notification_types():
    from app.models import Notification
    
    types = {
        Notification.TYPE_MEETING_REMINDER: '会议提醒',
        Notification.TYPE_TOPIC_APPROVAL: '议题审批',
        Notification.TYPE_MINUTES_REVIEW: '纪要确认',
        Notification.TYPE_TASK_ASSIGNED: '任务分配',
        Notification.TYPE_TASK_REMINDER: '任务提醒',
        Notification.TYPE_BUDGET_APPROVAL: '预算审批',
        Notification.TYPE_OUTCOME_REVIEW: '成果审核',
        Notification.TYPE_RESERVATION: '预约通知',
        Notification.TYPE_SYSTEM: '系统通知'
    }
    
    return jsonify({
        'types': {code: name for code, name in types.items()}
    })


@notifications.route('/priorities', methods=['GET'])
@login_required
def get_priorities():
    from app.models import Notification
    
    priorities = {
        Notification.PRIORITY_URGENT: '紧急',
        Notification.PRIORITY_HIGH: '高',
        Notification.PRIORITY_MEDIUM: '中',
        Notification.PRIORITY_LOW: '低'
    }
    
    return jsonify({
        'priorities': {code: name for code, name in priorities.items()}
    })


@notifications.route('/send-meeting-reminders', methods=['POST'])
@login_required
def send_meeting_reminders():
    if not current_user.can('send_notifications'):
        return jsonify({'error': 'Permission denied'}), 403
    
    count = NotificationService.check_and_send_meeting_reminders()
    
    return jsonify({
        'message': f'Sent {count} meeting reminders',
        'sent_count': count
    })


@notifications.route('/send-task-reminders', methods=['POST'])
@login_required
def send_task_reminders():
    if not current_user.can('send_notifications'):
        return jsonify({'error': 'Permission denied'}), 403
    
    count = NotificationService.check_and_send_task_reminders()
    
    return jsonify({
        'message': f'Sent {count} task reminders',
        'sent_count': count
    })


@notifications.route('/send-test', methods=['POST'])
@login_required
def send_test_notification():
    data = request.get_json() or {}
    title = data.get('title', '测试通知')
    content = data.get('content', '这是一条测试通知消息。')
    
    notification = NotificationService.create_notification(
        current_user,
        title,
        content,
        notification_type='system',
        priority='medium'
    )
    
    return jsonify({
        'message': 'Test notification sent',
        'notification': {
            'id': notification.id,
            'title': notification.title,
            'content': notification.content
        }
    })
