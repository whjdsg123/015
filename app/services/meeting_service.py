from datetime import datetime
from app import db
from app.models import (
    Meeting, Topic, MeetingParticipant, MeetingMaterial, 
    MeetingMinutes, Task, User, Notification
)


class MeetingService:
    @staticmethod
    def create_meeting(data, creator):
        meeting = Meeting(
            title=data.get('title'),
            description=data.get('description'),
            level=data.get('level', 'level4'),
            creator_id=creator.id,
            secretary_id=data.get('secretary_id')
        )
        
        if data.get('start_time'):
            meeting.start_time = datetime.fromisoformat(data['start_time'])
        if data.get('end_time'):
            meeting.end_time = datetime.fromisoformat(data['end_time'])
        
        meeting.status = Meeting.STATUS_DRAFT
        
        db.session.add(meeting)
        db.session.commit()
        
        return meeting

    @staticmethod
    def update_meeting(meeting, data):
        for key, value in data.items():
            if key in ['start_time', 'end_time'] and value:
                setattr(meeting, key, datetime.fromisoformat(value))
            elif hasattr(meeting, key) and key not in ['id', 'created_at', 'updated_at']:
                setattr(meeting, key, value)
        
        db.session.commit()
        return meeting

    @staticmethod
    def start_topic_collection(meeting):
        if meeting.status == Meeting.STATUS_DRAFT:
            meeting.status = Meeting.STATUS_TOPIC_COLLECTING
            db.session.commit()
            return True, '已开始议题征集'
        return False, f'当前状态不允许开始议题征集: {meeting.get_status_display()}'

    @staticmethod
    def submit_topic(meeting, data, submitter):
        if meeting.status != Meeting.STATUS_TOPIC_COLLECTING:
            return None, '当前会议不处于议题征集阶段'
        
        topic = Topic(
            meeting_id=meeting.id,
            title=data.get('title'),
            description=data.get('description'),
            proposer_id=submitter.id,
            proposer_name=submitter.name,
            proposer_department=submitter.department,
            estimated_duration=data.get('estimated_duration', 30)
        )
        
        db.session.add(topic)
        db.session.commit()
        
        return topic, '议题提交成功'

    @staticmethod
    def review_topic(topic, action, comments, reviewer):
        if action == 'approve':
            topic.status = Topic.STATUS_APPROVED
        elif action == 'reject':
            topic.status = Topic.STATUS_REJECTED
        else:
            return False, '无效的操作'
        
        topic.reviewer_id = reviewer.id
        topic.reviewed_at = datetime.utcnow()
        topic.review_comments = comments
        
        db.session.commit()
        
        return True, f'议题已{topic.get_status_display()}'

    @staticmethod
    def schedule_meeting(meeting, start_time, end_time, room_id=None):
        if meeting.status == Meeting.STATUS_TOPIC_APPROVING:
            meeting.start_time = datetime.fromisoformat(start_time)
            meeting.end_time = datetime.fromisoformat(end_time)
            meeting.room_id = room_id
            meeting.status = Meeting.STATUS_SCHEDULED
            
            MeetingService._auto_freeze_budget(meeting)
            
            db.session.commit()
            return True, '会议已排期，预算已自动冻结'
        return False, f'当前状态不允许排期: {meeting.get_status_display()}'

    @staticmethod
    def _auto_freeze_budget(meeting):
        if meeting.budget:
            budget = meeting.budget
            if budget.status == 'approved':
                budget.status = 'frozen'
                
                if budget.venue_budget > 0:
                    budget.venue_frozen = budget.venue_budget - budget.venue_used
                if budget.reception_budget > 0:
                    budget.reception_frozen = budget.reception_budget - budget.reception_used
                if budget.equipment_budget > 0:
                    budget.equipment_frozen = budget.equipment_budget - budget.equipment_used
                if budget.other_budget > 0:
                    budget.other_frozen = budget.other_budget - budget.other_used
                
                db.session.flush()

    @staticmethod
    def add_participant(meeting, user, role='attendee'):
        existing = MeetingParticipant.query.filter_by(
            meeting_id=meeting.id,
            user_id=user.id
        ).first()
        
        if existing:
            return existing, '该用户已添加为参会人'
        
        participant = MeetingParticipant(
            meeting_id=meeting.id,
            user_id=user.id,
            role=role
        )
        
        meeting.expected_attendees += 1
        
        db.session.add(participant)
        db.session.commit()
        
        return participant, '参会人添加成功'

    @staticmethod
    def start_meeting(meeting):
        if meeting.status == Meeting.STATUS_SCHEDULED:
            meeting.status = Meeting.STATUS_IN_PROGRESS
            
            if meeting.budget and meeting.budget.status != 'frozen':
                MeetingService._auto_freeze_budget(meeting)
            
            db.session.commit()
            return True, '会议已开始，预算已冻结'
        return False, f'当前状态不允许开始会议: {meeting.get_status_display()}'

    @staticmethod
    def complete_meeting(meeting):
        if meeting.status == Meeting.STATUS_IN_PROGRESS:
            meeting.status = Meeting.STATUS_COMPLETED
            db.session.commit()
            return True, '会议已结束'
        return False, f'当前状态不允许结束会议: {meeting.get_status_display()}'

    @staticmethod
    def create_minutes(meeting, data, author):
        minutes = MeetingMinutes.query.filter_by(meeting_id=meeting.id).first()
        
        if minutes:
            minutes.content = data.get('content', minutes.content)
            minutes.summary = data.get('summary', minutes.summary)
        else:
            minutes = MeetingMinutes(
                meeting_id=meeting.id,
                content=data.get('content'),
                summary=data.get('summary'),
                author_id=author.id,
                status=MeetingMinutes.STATUS_DRAFT
            )
            db.session.add(minutes)
        
        db.session.commit()
        return minutes

    @staticmethod
    def submit_minutes_for_review(minutes):
        if minutes.status == MeetingMinutes.STATUS_DRAFT:
            minutes.status = MeetingMinutes.STATUS_PENDING_REVIEW
            db.session.commit()
            return True, '纪要已提交待确认'
        return False, '当前状态不允许提交'

    @staticmethod
    def review_minutes(minutes, action, comments, reviewer):
        if minutes.status != MeetingMinutes.STATUS_PENDING_REVIEW:
            return False, '当前状态不允许审核'
        
        if action == 'approve':
            minutes.status = MeetingMinutes.STATUS_REVIEWED
        elif action == 'reject':
            minutes.status = MeetingMinutes.STATUS_DRAFT
        else:
            return False, '无效的操作'
        
        minutes.reviewer_id = reviewer.id
        minutes.reviewed_at = datetime.utcnow()
        minutes.review_comments = comments
        
        db.session.commit()
        return True, f'纪要已{minutes.get_status_display()}'

    @staticmethod
    def create_task(meeting, data, creator):
        task = Task(
            meeting_id=meeting.id,
            title=data.get('title'),
            description=data.get('description'),
            creator_id=creator.id,
            assignee_id=data.get('assignee_id'),
            priority=data.get('priority', 2)
        )
        
        if data.get('deadline'):
            task.deadline = datetime.fromisoformat(data['deadline'])
        
        db.session.add(task)
        db.session.commit()
        
        return task

    @staticmethod
    def update_task(task, data):
        for key, value in data.items():
            if key == 'deadline' and value:
                task.deadline = datetime.fromisoformat(value)
            elif hasattr(task, key) and key not in ['id', 'created_at', 'updated_at']:
                setattr(task, key, value)
        
        task.check_overdue()
        db.session.commit()
        return task

    @staticmethod
    def archive_meeting(meeting):
        if meeting.status == Meeting.STATUS_COMPLETED:
            minutes = MeetingMinutes.query.filter_by(meeting_id=meeting.id).first()
            if minutes and minutes.status == MeetingMinutes.STATUS_REVIEWED:
                meeting.status = Meeting.STATUS_ARCHIVED
                minutes.status = MeetingMinutes.STATUS_ARCHIVED
                db.session.commit()
                return True, '会议已归档'
            return False, '请先完成会议纪要审核'
        return False, f'当前状态不允许归档: {meeting.get_status_display()}'

    @staticmethod
    def get_meetings_by_status(status=None):
        query = Meeting.query
        if status:
            query = query.filter_by(status=status)
        return query.order_by(Meeting.created_at.desc()).all()

    @staticmethod
    def get_upcoming_meetings(days=7):
        from datetime import timedelta
        now = datetime.utcnow()
        end_date = now + timedelta(days=days)
        
        return Meeting.query.filter(
            Meeting.status == Meeting.STATUS_SCHEDULED,
            Meeting.start_time >= now,
            Meeting.start_time <= end_date
        ).order_by(Meeting.start_time).all()

    @staticmethod
    def get_user_meetings(user):
        participations = MeetingParticipant.query.filter_by(user_id=user.id).all()
        meeting_ids = [p.meeting_id for p in participations]
        
        created = Meeting.query.filter_by(creator_id=user.id).all()
        created_ids = [m.id for m in created]
        
        all_ids = set(meeting_ids + created_ids)
        
        return Meeting.query.filter(Meeting.id.in_(all_ids)).order_by(
            Meeting.created_at.desc()
        ).all()
