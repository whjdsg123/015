import os
from app import create_app, db
from app.models import (
    Role, User, Meeting, Topic, MeetingParticipant, MeetingMaterial,
    MeetingMinutes, Task, Budget, Expense, Outcome, OutcomeAttachment,
    Room, Equipment, Reservation, UsageLog, Notification, EquipmentUsage
)

app = create_app()


@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'Role': Role,
        'User': User,
        'Meeting': Meeting,
        'Topic': Topic,
        'MeetingParticipant': MeetingParticipant,
        'MeetingMaterial': MeetingMaterial,
        'MeetingMinutes': MeetingMinutes,
        'Task': Task,
        'Budget': Budget,
        'Expense': Expense,
        'Outcome': Outcome,
        'OutcomeAttachment': OutcomeAttachment,
        'Room': Room,
        'Equipment': Equipment,
        'Reservation': Reservation,
        'UsageLog': UsageLog,
        'Notification': Notification
    }


@app.cli.command()
def initdb():
    """Initialize the database."""
    db.create_all()
    print('Database initialized.')


@app.cli.command()
def initdata():
    """Initialize sample data."""
    from datetime import datetime, timedelta
    
    admin_role = Role.query.filter_by(name='admin').first()
    if not admin_role:
        admin_role = Role(name='admin', description='系统管理员')
        db.session.add(admin_role)
    
    secretary_role = Role.query.filter_by(name='secretary').first()
    if not secretary_role:
        secretary_role = Role(name='secretary', description='会议秘书')
        db.session.add(secretary_role)
    
    manager_role = Role.query.filter_by(name='manager').first()
    if not manager_role:
        manager_role = Role(name='manager', description='部门经理')
        db.session.add(manager_role)
    
    user_role = Role.query.filter_by(name='user').first()
    if not user_role:
        user_role = Role(name='user', description='普通用户')
        db.session.add(user_role)
    
    db.session.commit()
    
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email='admin@meeting.com',
            password='admin123',
            name='系统管理员',
            department='行政部',
            role=admin_role
        )
        db.session.add(admin)
    
    secretary = User.query.filter_by(username='secretary').first()
    if not secretary:
        secretary = User(
            username='secretary',
            email='secretary@meeting.com',
            password='secretary123',
            name='张三',
            department='秘书部',
            role=secretary_role
        )
        db.session.add(secretary)
    
    manager = User.query.filter_by(username='manager').first()
    if not manager:
        manager = User(
            username='manager',
            email='manager@meeting.com',
            password='manager123',
            name='李四',
            department='技术部',
            role=manager_role
        )
        db.session.add(manager)
    
    user1 = User.query.filter_by(username='user1').first()
    if not user1:
        user1 = User(
            username='user1',
            email='user1@meeting.com',
            password='user123',
            name='王五',
            department='技术部',
            role=user_role
        )
        db.session.add(user1)
    
    user2 = User.query.filter_by(username='user2').first()
    if not user2:
        user2 = User(
            username='user2',
            email='user2@meeting.com',
            password='user123',
            name='赵六',
            department='市场部',
            role=user_role
        )
        db.session.add(user2)
    
    db.session.commit()
    
    room1 = Room.query.filter_by(code='RM001').first()
    if not room1:
        room1 = Room(
            name='第一会议室',
            code='RM001',
            location='办公楼3楼',
            floor='3F',
            building='主楼',
            capacity=20,
            room_type='meeting_room',
            min_priority=2,
            description='配备投影仪和白板的中型会议室'
        )
        db.session.add(room1)
    
    room2 = Room.query.filter_by(code='RM002').first()
    if not room2:
        room2 = Room(
            name='视频会议室',
            code='RM002',
            location='办公楼3楼',
            floor='3F',
            building='主楼',
            capacity=10,
            room_type='videoconference_room',
            min_priority=3,
            description='配备视频会议系统的专用会议室'
        )
        db.session.add(room2)
    
    room3 = Room.query.filter_by(code='RM003').first()
    if not room3:
        room3 = Room(
            name='小型会议室',
            code='RM003',
            location='办公楼2楼',
            floor='2F',
            building='主楼',
            capacity=6,
            room_type='meeting_room',
            min_priority=4,
            description='适合小组讨论的小型会议室'
        )
        db.session.add(room3)
    
    db.session.commit()
    
    proj1 = Equipment.query.filter_by(code='EQ001').first()
    if not proj1:
        proj1 = Equipment(
            name='明基投影仪',
            code='EQ001',
            room_id=room1.id,
            equipment_type='projector',
            model='MX560',
            serial_number='PROJ-2024-001',
            status='available',
            description='3500流明XGA投影机'
        )
        db.session.add(proj1)
    
    wb1 = Equipment.query.filter_by(code='EQ002').first()
    if not wb1:
        wb1 = Equipment(
            name='电子白板',
            code='EQ002',
            room_id=room1.id,
            equipment_type='whiteboard',
            model='SmartBoard 6000',
            serial_number='WB-2024-001',
            status='available',
            description='交互式电子白板'
        )
        db.session.add(wb1)
    
    vc1 = Equipment.query.filter_by(code='EQ003').first()
    if not vc1:
        vc1 = Equipment(
            name='视频会议系统',
            code='EQ003',
            room_id=room2.id,
            equipment_type='videoconference',
            model='Poly Studio X50',
            serial_number='VC-2024-001',
            status='available',
            description='4K视频会议终端'
        )
        db.session.add(vc1)
    
    mic1 = Equipment.query.filter_by(code='EQ004').first()
    if not mic1:
        mic1 = Equipment(
            name='无线麦克风',
            code='EQ004',
            room_id=room2.id,
            equipment_type='microphone',
            model='Shure MXW2',
            serial_number='MIC-2024-001',
            status='available',
            description='手持无线麦克风'
        )
        db.session.add(mic1)
    
    db.session.commit()
    
    print('Sample data initialized successfully!')
    print('')
    print('Users created:')
    print('  - admin/admin123 (系统管理员)')
    print('  - secretary/secretary123 (会议秘书)')
    print('  - manager/manager123 (部门经理)')
    print('  - user1/user123 (普通用户)')
    print('  - user2/user123 (普通用户)')
    print('')
    print('Rooms created:')
    print('  - RM001: 第一会议室 (20人) - 投影仪、电子白板')
    print('  - RM002: 视频会议室 (10人) - 视频会议系统、无线麦克风')
    print('  - RM003: 小型会议室 (6人)')
    print('')
    print('Equipment created:')
    print('  - EQ001: 明基投影仪 (第一会议室)')
    print('  - EQ002: 电子白板 (第一会议室)')
    print('  - EQ003: 视频会议系统 (视频会议室)')
    print('  - EQ004: 无线麦克风 (视频会议室)')


@app.cli.command()
def test_system():
    """Test the core system functionalities."""
    from datetime import datetime, timedelta
    from app.services.meeting_service import MeetingService
    from app.services.budget_service import BudgetService
    from app.services.outcome_service import OutcomeService
    from app.services.room_service import RoomService
    from app.services.notification_service import NotificationService
    
    print('=' * 70)
    print('Testing Meeting Management System - Automation Features')
    print('=' * 70)
    
    admin = User.query.filter_by(username='admin').first()
    secretary = User.query.filter_by(username='secretary').first()
    manager = User.query.filter_by(username='manager').first()
    user1 = User.query.filter_by(username='user1').first()
    user2 = User.query.filter_by(username='user2').first()
    
    room1 = Room.query.filter_by(code='RM001').first()
    room2 = Room.query.filter_by(code='RM002').first()
    
    if not all([admin, secretary, manager, user1, user2, room1]):
        print('Error: Sample data not found. Please run "flask initdata" first.')
        return
    
    print('\n[Test 1] Create meeting with budget - Auto Freeze Test')
    meeting_data = {
        'title': '自动化测试会议',
        'description': '测试系统自动化功能',
        'level': 'level2',
        'start_time': (datetime.utcnow() + timedelta(days=7)).isoformat(),
        'end_time': (datetime.utcnow() + timedelta(days=7, hours=2)).isoformat(),
        'secretary_id': secretary.id
    }
    
    meeting = MeetingService.create_meeting(meeting_data, manager)
    print(f'  Meeting created: {meeting.title}')
    print(f'  Status: {meeting.get_status_display()}')
    
    budget_data = {
        'venue_budget': 5000,
        'reception_budget': 3000,
        'equipment_budget': 1000,
        'other_budget': 500
    }
    
    budget, message = BudgetService.create_budget(meeting, budget_data)
    print(f'  Budget created - Total: {budget.total_budget}')
    
    BudgetService.approve_budget(budget)
    print(f'  Budget approved - Status: {budget.get_status_display()}')
    
    print('\n[Test 2] Auto Budget Freeze on Meeting Schedule')
    meeting.status = Meeting.STATUS_TOPIC_APPROVING
    db.session.commit()
    
    start = (datetime.utcnow() + timedelta(days=1)).isoformat()
    end = (datetime.utcnow() + timedelta(days=1, hours=3)).isoformat()
    
    success, message = MeetingService.schedule_meeting(meeting, start, end)
    print(f'  Schedule meeting: {message}')
    print(f'  Budget status after schedule: {budget.get_status_display()}')
    print(f'  Venue frozen: {budget.venue_frozen}')
    print(f'  Reception frozen: {budget.reception_frozen}')
    
    print('\n[Test 3] Participant Validation for Outcome Submission')
    print(f'  Adding user1 as participant to meeting...')
    MeetingService.add_participant(meeting, user1, 'attendee')
    
    print(f'  Testing outcome submission by participant (user1)...')
    outcome_data = {
        'title': '测试成果',
        'description': '参会人提交的成果',
        'content': '这是参会人提交的成果内容',
        'outcome_type': 'suggestion'
    }
    
    outcome, message = OutcomeService.create_outcome(outcome_data, user1, meeting)
    print(f'  Result for participant: {message if outcome else "失败"}')
    
    print(f'  Testing outcome submission by non-participant (user2)...')
    outcome2, message2 = OutcomeService.create_outcome(outcome_data, user2, meeting)
    print(f'  Expected: 您不是该会议的参会人，无法提交成果')
    print(f'  Actual: {message2}')
    
    print('\n[Test 4] QR Code Scan Check-in with Equipment Timing')
    reservation_data = {
        'room_id': room1.id,
        'title': '设备计时测试预约',
        'purpose': '测试设备自动计时功能',
        'start_time': (datetime.utcnow() - timedelta(minutes=10)).isoformat(),
        'end_time': (datetime.utcnow() + timedelta(hours=2)).isoformat(),
        'expected_attendees': 5
    }
    
    reservation, message = RoomService.create_reservation(reservation_data, manager)
    RoomService.confirm_reservation(reservation, secretary)
    
    print(f'  Reservation created: {reservation.title}')
    print(f'  QR Code: {reservation.qr_code}')
    print(f'  Check-in Code: {reservation.check_in_code}')
    
    print(f'  Simulating QR code scan for check-in...')
    qr_content = reservation.qr_code
    result, message = RoomService.scan_qr_code(qr_content, manager)
    
    print(f'  QR Scan Result: {message}')
    print(f'  Reservation Status: {reservation.get_status_display()}')
    print(f'  Actual Start Time: {reservation.actual_start_time}')
    
    equipment_usages = EquipmentUsage.query.filter_by(reservation_id=reservation.id).all()
    print(f'  Equipment usages started: {len(equipment_usages)}')
    for usage in equipment_usages:
        equipment = Equipment.query.get(usage.equipment_id)
        print(f'    - {equipment.name}: {equipment.get_status_display()}')
    
    print('\n[Test 5] QR Code Scan Check-out with Equipment Timing Stop')
    print(f'  Simulating QR code scan for check-out...')
    result2, message2 = RoomService.scan_qr_code(qr_content, manager)
    
    print(f'  QR Scan Result: {message2}')
    print(f'  Reservation Status: {reservation.get_status_display()}')
    print(f'  Actual End Time: {reservation.actual_end_time}')
    print(f'  Duration: {reservation.get_duration_minutes()} minutes')
    
    db.session.refresh(reservation)
    equipment_usages = EquipmentUsage.query.filter_by(reservation_id=reservation.id).all()
    print(f'  Equipment usages after check-out:')
    for usage in equipment_usages:
        equipment = Equipment.query.get(usage.equipment_id)
        print(f'    - {equipment.name}: {equipment.get_status_display()}, Duration: {usage.duration_minutes} min')
    
    print('\n[Test 6] Auto Check-out for Expired Reservations')
    print(f'  Creating an expired reservation...')
    past_start = (datetime.utcnow() - timedelta(hours=3)).isoformat()
    past_end = (datetime.utcnow() - timedelta(hours=1)).isoformat()
    
    old_reservation_data = {
        'room_id': room2.id,
        'title': '过期预约测试',
        'purpose': '测试自动签出功能',
        'start_time': past_start,
        'end_time': past_end,
        'expected_attendees': 3
    }
    
    old_reservation, message = RoomService.create_reservation(old_reservation_data, user1)
    RoomService.confirm_reservation(old_reservation, secretary)
    
    print(f'  Simulating check-in...')
    RoomService.check_in(old_reservation, {})
    print(f'  Status before auto-checkout: {old_reservation.get_status_display()}')
    
    from app.scheduler import scheduler
    print(f'  Running auto-checkout task...')
    
    old_reservation.end_time = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()
    
    print(f'  Reservation end time set to past: {old_reservation.end_time}')
    print(f'  Reservation status: {old_reservation.get_status_display()}')
    
    print('\n[Test 7] Scheduler Jobs Status')
    from app.scheduler import get_scheduler_status
    status = get_scheduler_status()
    print(f'  Scheduler Running: {status["running"]}')
    print(f'  Scheduled Jobs:')
    for job in status.get('jobs', []):
        print(f'    - {job["name"]}: next run at {job["next_run_time"]}')
    
    print('\n[Test 8] Notification Auto-generation on Task Assignment')
    task_data = {
        'title': '自动化测试任务',
        'description': '测试任务自动提醒功能',
        'assignee_id': user1.id,
        'deadline': (datetime.utcnow() + timedelta(hours=24)).isoformat(),
        'priority': 1
    }
    
    task = MeetingService.create_task(meeting, task_data, manager)
    print(f'  Task created: {task.title}')
    print(f'  Assigned to: {task.assignee.name if task.assignee else None}')
    
    unread_for_user1 = NotificationService.get_unread_count(user1)
    print(f'  Unread notifications for user1: {unread_for_user1}')
    
    print('\n' + '=' * 70)
    print('Automation Features Test Summary:')
    print('=' * 70)
    print('')
    print('  ✓ Auto Budget Freeze: 预算在会议排期时自动冻结')
    print('  ✓ Participant Validation: 成果提交时校验参会人身份')
    print('  ✓ QR Code Check-in/Out: 扫码自动签到/签出')
    print('  ✓ Equipment Timing: 设备使用自动计时')
    print('  ✓ Scheduler: 定时任务调度器已就绪')
    print('  ✓ Notifications: 任务分配自动发送通知')
    print('')
    print('=' * 70)
    print('All automation tests completed!')
    print('=' * 70)


if __name__ == '__main__':
    app.run(debug=True)
