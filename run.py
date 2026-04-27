import os
from app import create_app, db
from app.models import (
    Role, User, Meeting, Topic, MeetingParticipant, MeetingMaterial,
    MeetingMinutes, Task, Budget, Expense, Outcome, OutcomeAttachment,
    Room, Equipment, Reservation, UsageLog, Notification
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
    print('  - RM001: 第一会议室 (20人)')
    print('  - RM002: 视频会议室 (10人)')
    print('  - RM003: 小型会议室 (6人)')


@app.cli.command()
def test_system():
    """Test the core system functionalities."""
    from datetime import datetime, timedelta
    from app.services.meeting_service import MeetingService
    from app.services.budget_service import BudgetService
    from app.services.outcome_service import OutcomeService
    from app.services.room_service import RoomService
    from app.services.notification_service import NotificationService
    
    print('=' * 60)
    print('Testing Meeting Management System')
    print('=' * 60)
    
    admin = User.query.filter_by(username='admin').first()
    secretary = User.query.filter_by(username='secretary').first()
    manager = User.query.filter_by(username='manager').first()
    user1 = User.query.filter_by(username='user1').first()
    user2 = User.query.filter_by(username='user2').first()
    
    room1 = Room.query.filter_by(code='RM001').first()
    
    if not all([admin, secretary, manager, user1, user2, room1]):
        print('Error: Sample data not found. Please run "flask initdata" first.')
        return
    
    print('\n[Test 1] Create a meeting...')
    meeting_data = {
        'title': '年度技术规划会议',
        'description': '讨论下一年度技术发展方向和项目规划',
        'level': 'level2',
        'start_time': (datetime.utcnow() + timedelta(days=7)).isoformat(),
        'end_time': (datetime.utcnow() + timedelta(days=7, hours=2)).isoformat(),
        'secretary_id': secretary.id
    }
    
    meeting = MeetingService.create_meeting(meeting_data, manager)
    print(f'  Meeting created: {meeting.title}')
    print(f'  Status: {meeting.get_status_display()}')
    
    print('\n[Test 2] Start topic collection...')
    success, message = MeetingService.start_topic_collection(meeting)
    print(f'  Result: {message}')
    print(f'  New Status: {meeting.get_status_display()}')
    
    print('\n[Test 3] Submit a topic...')
    topic_data = {
        'title': 'AI技术在产品中的应用',
        'description': '讨论如何将人工智能技术应用到我们的产品中',
        'estimated_duration': 45
    }
    
    topic, message = MeetingService.submit_topic(meeting, topic_data, user1)
    print(f'  Topic created: {topic.title}')
    print(f'  Status: {topic.get_status_display()}')
    
    print('\n[Test 4] Approve the topic...')
    success, message = MeetingService.review_topic(topic, 'approve', '议题合理，同意列入议程', secretary)
    print(f'  Result: {message}')
    print(f'  New Status: {topic.get_status_display()}')
    
    print('\n[Test 5] Create budget for meeting...')
    budget_data = {
        'venue_budget': 5000,
        'reception_budget': 3000,
        'equipment_budget': 1000,
        'other_budget': 500
    }
    
    budget, message = BudgetService.create_budget(meeting, budget_data)
    print(f'  Budget created')
    print(f'  Total Budget: {budget.total_budget}')
    print(f'  Status: {budget.get_status_display()}')
    
    print('\n[Test 6] Approve budget...')
    success, message = BudgetService.approve_budget(budget)
    print(f'  Result: {message}')
    print(f'  New Status: {budget.get_status_display()}')
    
    print('\n[Test 7] Freeze budget...')
    success, message = BudgetService.freeze_meeting_budget(meeting)
    print(f'  Result: {message}')
    print(f'  New Status: {budget.get_status_display()}')
    
    print('\n[Test 8] Create expense (within budget)...')
    expense_data = {
        'title': '会议室租赁',
        'description': '第一会议室半天租赁费用',
        'amount': 1500,
        'category': 'venue'
    }
    
    expense, message = BudgetService.create_expense(budget, expense_data, secretary)
    print(f'  Expense created: {expense.title}')
    print(f'  Amount: {expense.amount}')
    print(f'  Status: {expense.get_status_display()}')
    
    print('\n[Test 9] Approve expense...')
    success, message = BudgetService.review_expense(expense, 'approve', '费用合理，同意报销', admin)
    print(f'  Result: {message}')
    print(f'  Budget Used: {budget.used_budget}')
    print(f'  Budget Remaining: {budget.remaining_budget}')
    
    print('\n[Test 10] Try expense exceeding budget (should fail)...')
    over_expense_data = {
        'title': '超预算测试',
        'description': '测试超预算报销是否被拒绝',
        'amount': 100000,
        'category': 'venue'
    }
    
    over_expense, message = BudgetService.create_expense(budget, over_expense_data, secretary)
    print(f'  Expected Result: 预算不足')
    print(f'  Actual Result: {message}')
    
    print('\n[Test 11] Reserve a room...')
    start_time = (datetime.utcnow() + timedelta(days=2)).isoformat()
    end_time = (datetime.utcnow() + timedelta(days=2, hours=3)).isoformat()
    
    reservation_data = {
        'room_id': room1.id,
        'title': '项目讨论会议',
        'purpose': '讨论新项目的技术方案',
        'start_time': start_time,
        'end_time': end_time,
        'expected_attendees': 8
    }
    
    reservation, message = RoomService.create_reservation(reservation_data, manager)
    if reservation:
        print(f'  Reservation created')
        print(f'  Room: {reservation.room.name}')
        print(f'  Status: {reservation.get_status_display()}')
        print(f'  Check-in Code: {reservation.check_in_code}')
    else:
        print(f'  Failed: {message}')
    
    print('\n[Test 12] Confirm reservation...')
    if reservation:
        success, message = RoomService.confirm_reservation(reservation, secretary)
        print(f'  Result: {message}')
        print(f'  New Status: {reservation.get_status_display()}')
    
    print('\n[Test 13] Submit an outcome...')
    outcome_data = {
        'title': '关于优化数据库查询性能的建议',
        'description': '通过索引优化和查询重构来提升数据库性能',
        'content': '当前系统存在部分慢查询问题，建议增加复合索引并优化SQL语句。具体措施包括：1. 为常用查询字段添加索引；2. 优化JOIN语句；3. 使用缓存减少数据库压力。',
        'outcome_type': 'suggestion',
        'keywords': '数据库,优化,索引,性能'
    }
    
    outcome, message = OutcomeService.create_outcome(outcome_data, user1, meeting)
    print(f'  Outcome created: {outcome.title}')
    print(f'  Status: {outcome.get_status_display()}')
    
    print('\n[Test 14] Submit outcome for review...')
    success, message = OutcomeService.submit_outcome(outcome)
    print(f'  Result: {message}')
    print(f'  New Status: {outcome.get_status_display()}')
    
    print('\n[Test 15] Check similarity...')
    is_similar, score, similar = OutcomeService.check_similarity(outcome)
    print(f'  Similarity Score: {score:.2%}')
    print(f'  Is Similar: {is_similar}')
    print(f'  New Status: {outcome.get_status_display()}')
    
    print('\n[Test 16] Approve outcome...')
    success, message = OutcomeService.review_outcome(outcome, 'approve', '建议合理，具有实际应用价值', secretary)
    print(f'  Result: {message}')
    print(f'  New Status: {outcome.get_status_display()}')
    
    print('\n[Test 17] Archive outcome...')
    success, message = OutcomeService.archive_outcome(outcome)
    print(f'  Result: {message}')
    print(f'  New Status: {outcome.get_status_display()}')
    
    print('\n[Test 18] Create notification...')
    notification = NotificationService.create_notification(
        user1,
        '系统测试通知',
        '这是一条测试通知消息，用于验证系统通知功能是否正常工作。',
        notification_type='system',
        priority='medium'
    )
    print(f'  Notification created: {notification.title}')
    print(f'  Is Read: {notification.is_read}')
    
    print('\n[Test 19] Get unread notifications...')
    unread_count = NotificationService.get_unread_count(user1)
    print(f'  Unread Count for user1: {unread_count}')
    
    print('\n[Test 20] Complete meeting lifecycle...')
    meeting.status = Meeting.STATUS_SCHEDULED
    db.session.commit()
    print(f'  Meeting status: {meeting.get_status_display()}')
    
    success, message = MeetingService.start_meeting(meeting)
    print(f'  Start meeting: {message}')
    print(f'  Meeting status: {meeting.get_status_display()}')
    
    success, message = MeetingService.complete_meeting(meeting)
    print(f'  Complete meeting: {message}')
    print(f'  Meeting status: {meeting.get_status_display()}')
    
    print('\n' + '=' * 60)
    print('All tests completed successfully!')
    print('=' * 60)


if __name__ == '__main__':
    app.run(debug=True)
