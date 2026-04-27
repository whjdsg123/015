from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
import pytz

scheduler = BackgroundScheduler(timezone=pytz.utc)


def init_scheduler(app):
    from app import db
    from app.models import Meeting, Task, Reservation, Equipment, EquipmentUsage
    from app.services.notification_service import NotificationService
    
    with app.app_context():
        def check_meeting_reminders():
            try:
                now = datetime.utcnow()
                notification_days = app.config.get('MEETING_NOTIFICATION_DAYS', [3, 1, 0])
                
                meetings = Meeting.query.filter(
                    Meeting.status == Meeting.STATUS_SCHEDULED,
                    Meeting.start_time > now
                ).all()
                
                for meeting in meetings:
                    if not meeting.start_time:
                        continue
                    
                    delta = meeting.start_time - now
                    days_until = delta.days
                    hours_until = delta.total_seconds() / 3600
                    
                    if days_until in notification_days:
                        NotificationService.send_meeting_reminder(meeting, days_until)
                    
                    if 0 < hours_until <= 2:
                        NotificationService.send_meeting_reminder(meeting, 0)
                
                db.session.commit()
            except Exception as e:
                app.logger.error(f'Error in check_meeting_reminders: {e}')
                db.session.rollback()
        
        def check_task_reminders():
            try:
                now = datetime.utcnow()
                
                tasks = Task.query.filter(
                    Task.status.in_([Task.STATUS_PENDING, Task.STATUS_IN_PROGRESS]),
                    Task.deadline.isnot(None),
                    Task.deadline > now
                ).all()
                
                for task in tasks:
                    if not task.deadline:
                        continue
                    
                    delta = task.deadline - now
                    hours_until = delta.total_seconds() / 3600
                    
                    if 0 < hours_until <= 24:
                        meeting = Meeting.query.get(task.meeting_id) if task.meeting_id else None
                        NotificationService.send_task_reminder(task, meeting, int(hours_until))
                
                db.session.commit()
            except Exception as e:
                app.logger.error(f'Error in check_task_reminders: {e}')
                db.session.rollback()
        
        def check_overdue_tasks():
            try:
                now = datetime.utcnow()
                
                tasks = Task.query.filter(
                    Task.status.in_([Task.STATUS_PENDING, Task.STATUS_IN_PROGRESS]),
                    Task.deadline.isnot(None),
                    Task.deadline < now
                ).all()
                
                for task in tasks:
                    if task.status != Task.STATUS_OVERDUE:
                        task.status = Task.STATUS_OVERDUE
                
                db.session.commit()
            except Exception as e:
                app.logger.error(f'Error in check_overdue_tasks: {e}')
                db.session.rollback()
        
        def check_auto_checkout():
            try:
                now = datetime.utcnow()
                
                reservations = Reservation.query.filter(
                    Reservation.status == Reservation.STATUS_IN_USE
                ).all()
                
                for reservation in reservations:
                    if reservation.end_time and reservation.end_time < now:
                        from app.services.room_service import RoomService
                        
                        usages = EquipmentUsage.query.filter_by(
                            reservation_id=reservation.id,
                            status=EquipmentUsage.STATUS_IN_USE
                        ).all()
                        
                        for usage in usages:
                            usage.end_usage()
                            equipment = Equipment.query.get(usage.equipment_id)
                            if equipment:
                                equipment.status = Equipment.STATUS_AVAILABLE
                        
                        reservation.status = Reservation.STATUS_COMPLETED
                        reservation.actual_end_time = now
                        
                        if reservation.actual_start_time and reservation.actual_end_time:
                            delta = reservation.actual_end_time - reservation.actual_start_time
                            reservation._duration_minutes = int(delta.total_seconds() / 60)
                        
                        from app.models import UsageLog
                        log = UsageLog(
                            reservation_id=reservation.id,
                            room_id=reservation.room_id,
                            user_id=reservation.user_id,
                            action=UsageLog.ACTION_CHECK_OUT,
                            details=f'系统自动签出，超时时间: {now}'
                        )
                        db.session.add(log)
                
                db.session.commit()
            except Exception as e:
                app.logger.error(f'Error in check_auto_checkout: {e}')
                db.session.rollback()
        
        def check_expired_reservations():
            try:
                now = datetime.utcnow()
                
                reservations = Reservation.query.filter(
                    Reservation.status == Reservation.STATUS_CONFIRMED,
                    Reservation.end_time < now - timedelta(hours=1)
                ).all()
                
                for reservation in reservations:
                    reservation.status = Reservation.STATUS_CANCELLED
                    reservation.review_comments = '预约已过期，系统自动取消'
                
                db.session.commit()
            except Exception as e:
                app.logger.error(f'Error in check_expired_reservations: {e}')
                db.session.rollback()
        
        def update_task_status():
            try:
                now = datetime.utcnow()
                
                tasks = Task.query.filter(
                    Task.status.in_([Task.STATUS_PENDING, Task.STATUS_IN_PROGRESS])
                ).all()
                
                for task in tasks:
                    task.check_overdue()
                
                db.session.commit()
            except Exception as e:
                app.logger.error(f'Error in update_task_status: {e}')
                db.session.rollback()
        
        def check_meeting_start():
            try:
                from app.services.meeting_service import MeetingService
                
                now = datetime.utcnow()
                five_minutes_later = now + timedelta(minutes=5)
                
                meetings = Meeting.query.filter(
                    Meeting.status == Meeting.STATUS_SCHEDULED,
                    Meeting.start_time <= five_minutes_later,
                    Meeting.start_time > now
                ).all()
                
                for meeting in meetings:
                    if meeting.budget and meeting.budget.status != 'frozen':
                        MeetingService._auto_freeze_budget(meeting)
                
                db.session.commit()
            except Exception as e:
                app.logger.error(f'Error in check_meeting_start: {e}')
                db.session.rollback()
        
        if not scheduler.running:
            scheduler.add_job(
                check_meeting_reminders,
                IntervalTrigger(minutes=30),
                id='meeting_reminders',
                name='会议提醒检查',
                replace_existing=True
            )
            
            scheduler.add_job(
                check_task_reminders,
                IntervalTrigger(minutes=30),
                id='task_reminders',
                name='任务提醒检查',
                replace_existing=True
            )
            
            scheduler.add_job(
                check_overdue_tasks,
                IntervalTrigger(minutes=60),
                id='overdue_tasks',
                name='逾期任务检查',
                replace_existing=True
            )
            
            scheduler.add_job(
                check_auto_checkout,
                IntervalTrigger(minutes=15),
                id='auto_checkout',
                name='自动签出检查',
                replace_existing=True
            )
            
            scheduler.add_job(
                check_expired_reservations,
                IntervalTrigger(minutes=60),
                id='expired_reservations',
                name='过期预约清理',
                replace_existing=True
            )
            
            scheduler.add_job(
                check_meeting_start,
                IntervalTrigger(minutes=5),
                id='meeting_start_check',
                name='会议开始前检查',
                replace_existing=True
            )
            
            scheduler.start()
            app.logger.info('Scheduler started with all jobs')


def shutdown_scheduler():
    if scheduler.running:
        scheduler.shutdown()
        print('Scheduler shut down')


def get_scheduler_status():
    jobs = []
    if scheduler.running:
        for job in scheduler.get_jobs():
            jobs.append({
                'id': job.id,
                'name': job.name,
                'next_run_time': str(job.next_run_time) if job.next_run_time else None,
                'trigger': str(job.trigger)
            })
    
    return {
        'running': scheduler.running,
        'jobs': jobs
    }
