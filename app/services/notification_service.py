from datetime import datetime, timedelta
from flask import current_app, url_for
from app import db
from app.models import Notification, Meeting, Task, MeetingMinutes, Topic, Outcome, Reservation, User


class NotificationService:
    @staticmethod
    def create_notification(user, title, content, notification_type='system', **kwargs):
        notification = Notification(
            user_id=user.id,
            meeting_id=kwargs.get('meeting_id'),
            title=title,
            content=content,
            notification_type=notification_type,
            priority=kwargs.get('priority', 'medium'),
            related_type=kwargs.get('related_type'),
            related_id=kwargs.get('related_id'),
            link_url=kwargs.get('link_url')
        )
        
        db.session.add(notification)
        db.session.commit()
        
        return notification

    @staticmethod
    def create_notifications_for_users(users, title, content, notification_type='system', **kwargs):
        notifications = []
        for user in users:
            notification = Notification(
                user_id=user.id,
                meeting_id=kwargs.get('meeting_id'),
                title=title,
                content=content,
                notification_type=notification_type,
                priority=kwargs.get('priority', 'medium'),
                related_type=kwargs.get('related_type'),
                related_id=kwargs.get('related_id'),
                link_url=kwargs.get('link_url')
            )
            notifications.append(notification)
            db.session.add(notification)
        
        db.session.commit()
        return notifications

    @staticmethod
    def mark_as_read(notification):
        return notification.mark_as_read()

    @staticmethod
    def get_user_notifications(user, unread_only=False, limit=None):
        query = Notification.query.filter_by(user_id=user.id)
        
        if unread_only:
            query = query.filter_by(is_read=False)
        
        query = query.order_by(Notification.created_at.desc())
        
        if limit:
            query = query.limit(limit)
        
        return query.all()

    @staticmethod
    def get_unread_count(user):
        return Notification.query.filter_by(user_id=user.id, is_read=False).count()

    @staticmethod
    def send_meeting_reminder(meeting, days_before):
        from app.models import MeetingParticipant
        
        participants = MeetingParticipant.query.filter_by(
            meeting_id=meeting.id,
            status=MeetingParticipant.STATUS_ACCEPTED
        ).all()
        
        users = [p.user for p in participants if p.user]
        
        if days_before == 0:
            title = f'会议即将开始: {meeting.title}'
            content = f'您预约的会议 \"{meeting.title}\" 即将开始。\n时间: {meeting.start_time}\n地点: {meeting.location or "待确认"}'
        else:
            title = f'会议提醒: {meeting.title}'
            content = f'您预约的会议 \"{meeting.title}\" 将在 {days_before} 天后开始。\n时间: {meeting.start_time}\n地点: {meeting.location or "待确认"}'
        
        link_url = f'/meetings/{meeting.id}'
        
        NotificationService.create_notifications_for_users(
            users, title, content,
            notification_type=Notification.TYPE_MEETING_REMINDER,
            meeting_id=meeting.id,
            priority='high' if days_before <= 1 else 'medium',
            related_type='meeting',
            related_id=meeting.id,
            link_url=link_url
        )
        
        return len(users)

    @staticmethod
    def send_topic_submitted_notification(topic, meeting):
        secretaries = User.query.join(User.role).filter(
            User.role.has(name='secretary')
        ).all()
        
        title = f'新议题提交: {topic.title}'
        content = f'会议 \"{meeting.title}\" 收到新的议题提交。\n议题: {topic.title}\n提交人: {topic.proposer_name}'
        
        link_url = f'/meetings/{meeting.id}/topics/{topic.id}'
        
        NotificationService.create_notifications_for_users(
            secretaries, title, content,
            notification_type=Notification.TYPE_TOPIC_APPROVAL,
            meeting_id=meeting.id,
            priority='medium',
            related_type='topic',
            related_id=topic.id,
            link_url=link_url
        )
        
        return len(secretaries)

    @staticmethod
    def send_topic_review_notification(topic, action):
        user = User.query.get(topic.proposer_id)
        if not user:
            return 0
        
        meeting = Meeting.query.get(topic.meeting_id)
        status_text = '通过' if action == 'approve' else '驳回'
        
        title = f'议题审核结果: {topic.title}'
        content = f'您提交的议题 \"{topic.title}\" 已被{status_text}。\n会议: {meeting.title if meeting else "未知会议"}\n审核意见: {topic.review_comments or "无"}'
        
        NotificationService.create_notification(
            user, title, content,
            notification_type=Notification.TYPE_TOPIC_APPROVAL,
            meeting_id=topic.meeting_id,
            priority='high',
            related_type='topic',
            related_id=topic.id
        )
        
        return 1

    @staticmethod
    def send_minutes_for_review_notification(minutes, meeting):
        secretary = User.query.get(minutes.author_id)
        if not secretary:
            return 0
        
        title = f'会议纪要待确认: {meeting.title}'
        content = f'会议 \"{meeting.title}\" 的纪要已提交，等待您确认。\n请及时查看并确认会议纪要内容。'
        
        link_url = f'/meetings/{meeting.id}/minutes'
        
        NotificationService.create_notification(
            secretary, title, content,
            notification_type=Notification.TYPE_MINUTES_REVIEW,
            meeting_id=meeting.id,
            priority='high',
            related_type='minutes',
            related_id=minutes.id,
            link_url=link_url
        )
        
        return 1

    @staticmethod
    def send_minutes_review_notification(minutes, action):
        author = User.query.get(minutes.author_id)
        if not author:
            return 0
        
        meeting = Meeting.query.get(minutes.meeting_id)
        status_text = '确认通过' if action == 'approve' else '驳回修改'
        
        title = f'纪要审核结果: {meeting.title}'
        content = f'您提交的会议 \"{meeting.title}\" 的纪要已被{status_text}。\n审核意见: {minutes.review_comments or "无"}'
        
        NotificationService.create_notification(
            author, title, content,
            notification_type=Notification.TYPE_MINUTES_REVIEW,
            meeting_id=minutes.meeting_id,
            priority='high',
            related_type='minutes',
            related_id=minutes.id
        )
        
        return 1

    @staticmethod
    def send_task_assigned_notification(task, meeting):
        assignee = User.query.get(task.assignee_id)
        if not assignee:
            return 0
        
        deadline_text = f'截止时间: {task.deadline}' if task.deadline else '无截止时间'
        
        title = f'新任务分配: {task.title}'
        content = f'您被分配了一个新任务。\n任务: {task.title}\n会议: {meeting.title if meeting else "相关会议"}\n{deadline_text}\n优先级: {task.get_priority_display()}'
        
        link_url = f'/tasks/{task.id}'
        
        NotificationService.create_notification(
            assignee, title, content,
            notification_type=Notification.TYPE_TASK_ASSIGNED,
            meeting_id=task.meeting_id,
            priority='high',
            related_type='task',
            related_id=task.id,
            link_url=link_url
        )
        
        return 1

    @staticmethod
    def send_task_reminder(task, meeting, hours_before):
        assignee = User.query.get(task.assignee_id)
        if not assignee:
            return 0
        
        time_text = f'{hours_before} 小时后' if hours_before > 0 else '即将'
        
        title = f'任务即将到期: {task.title}'
        content = f'您的任务 \"{task.title}\" {time_text}到期。\n会议: {meeting.title if meeting else "相关会议"}\n截止时间: {task.deadline}'
        
        link_url = f'/tasks/{task.id}'
        
        NotificationService.create_notification(
            assignee, title, content,
            notification_type=Notification.TYPE_TASK_REMINDER,
            meeting_id=task.meeting_id,
            priority='urgent',
            related_type='task',
            related_id=task.id,
            link_url=link_url
        )
        
        return 1

    @staticmethod
    def send_outcome_similar_notification(outcome, similar_outcome):
        secretaries = User.query.join(User.role).filter(
            User.role.has(name='secretary')
        ).all()
        
        title = f'成果疑似重复: {outcome.title}'
        content = f'提交的成果 \"{outcome.title}\" 疑似与已有成果重复。\n相似度: {outcome.similarity_score:.2%}\n相似成果: {similar_outcome.title if similar_outcome else "未知"}'
        
        link_url = f'/outcomes/{outcome.id}'
        
        NotificationService.create_notifications_for_users(
            secretaries, title, content,
            notification_type=Notification.TYPE_OUTCOME_REVIEW,
            meeting_id=outcome.meeting_id,
            priority='high',
            related_type='outcome',
            related_id=outcome.id,
            link_url=link_url
        )
        
        return len(secretaries)

    @staticmethod
    def send_outcome_review_notification(outcome, action):
        submitter = User.query.get(outcome.submitter_id)
        if not submitter:
            return 0
        
        status_text = '通过' if action == 'approve' else '驳回'
        
        title = f'成果审核结果: {outcome.title}'
        content = f'您提交的成果 \"{outcome.title}\" 已被{status_text}。\n审核意见: {outcome.review_comments or "无"}'
        
        NotificationService.create_notification(
            submitter, title, content,
            notification_type=Notification.TYPE_OUTCOME_REVIEW,
            meeting_id=outcome.meeting_id,
            priority='high',
            related_type='outcome',
            related_id=outcome.id
        )
        
        return 1

    @staticmethod
    def send_reservation_notification(reservation, action):
        user = User.query.get(reservation.user_id)
        if not user:
            return 0
        
        room = reservation.room
        if action == 'confirm':
            title = f'预约已确认: {room.name}'
            content = f'您的会议室预约已确认。\n会议室: {room.name}\n时间: {reservation.start_time} - {reservation.end_time}\n签到码: {reservation.check_in_code}'
        elif action == 'cancel':
            title = f'预约已取消: {room.name}'
            content = f'您的会议室预约已被取消。\n会议室: {room.name}\n原预约时间: {reservation.start_time} - {reservation.end_time}\n取消原因: {reservation.review_comments or "无"}'
        elif action == 'deny':
            title = f'预约被拒绝: {room.name}'
            content = f'您的会议室预约申请被拒绝。\n会议室: {room.name}\n申请时间: {reservation.start_time} - {reservation.end_time}\n拒绝原因: {reservation.review_comments or "无"}'
        else:
            title = f'预约状态更新: {room.name}'
            content = f'您的会议室预约状态已更新。\n会议室: {room.name}\n状态: {reservation.get_status_display()}'
        
        link_url = f'/rooms/reservations/{reservation.id}'
        
        NotificationService.create_notification(
            user, title, content,
            notification_type=Notification.TYPE_RESERVATION,
            priority='medium',
            related_type='reservation',
            related_id=reservation.id,
            link_url=link_url
        )
        
        return 1

    @staticmethod
    def check_and_send_meeting_reminders():
        from datetime import datetime
        
        now = datetime.utcnow()
        notification_days = current_app.config.get('MEETING_NOTIFICATION_DAYS', [3, 1, 0])
        
        meetings = Meeting.query.filter(
            Meeting.status == Meeting.STATUS_SCHEDULED,
            Meeting.start_time > now
        ).all()
        
        total_sent = 0
        for meeting in meetings:
            if not meeting.start_time:
                continue
            
            days_until = (meeting.start_time - now).days
            
            if days_until in notification_days:
                sent = NotificationService.send_meeting_reminder(meeting, days_until)
                total_sent += sent
        
        return total_sent

    @staticmethod
    def check_and_send_task_reminders():
        from datetime import datetime, timedelta
        
        now = datetime.utcnow()
        
        tasks = Task.query.filter(
            Task.status.in_([Task.STATUS_PENDING, Task.STATUS_IN_PROGRESS]),
            Task.deadline.isnot(None),
            Task.deadline > now
        ).all()
        
        total_sent = 0
        for task in task:
            if not task.deadline:
                continue
            
            hours_until = (task.deadline - now).total_seconds() / 3600
            
            if 0 < hours_until <= 24:
                meeting = Meeting.query.get(task.meeting_id) if task.meeting_id else None
                sent = NotificationService.send_task_reminder(task, meeting, int(hours_until))
                total_sent += sent
        
        return total_sent
