from datetime import datetime, timedelta
import uuid
import random
import string
from app import db
from app.models import Room, Equipment, Reservation, UsageLog, Meeting


class RoomService:
    @staticmethod
    def create_room(data):
        room = Room(
            name=data.get('name'),
            code=data.get('code'),
            location=data.get('location'),
            floor=data.get('floor'),
            building=data.get('building'),
            capacity=data.get('capacity', 10),
            room_type=data.get('room_type', 'meeting_room'),
            min_priority=data.get('min_priority', 4),
            status=Room.STATUS_AVAILABLE,
            description=data.get('description')
        )
        
        room.qr_code = RoomService._generate_qr_content('room', room.id if room.id else 'new')
        
        db.session.add(room)
        db.session.commit()
        
        room.qr_code = RoomService._generate_qr_content('room', room.id)
        db.session.commit()
        
        return room, '会议室创建成功'

    @staticmethod
    def update_room(room, data):
        for key, value in data.items():
            if hasattr(room, key) and key not in ['id', 'created_at', 'updated_at', 'qr_code']:
                setattr(room, key, value)
        
        db.session.commit()
        return room, '会议室更新成功'

    @staticmethod
    def get_available_rooms(start_time, end_time, capacity=None, room_type=None):
        start = datetime.fromisoformat(start_time) if isinstance(start_time, str) else start_time
        end = datetime.fromisoformat(end_time) if isinstance(end_time, str) else end_time
        
        query = Room.query.filter_by(status=Room.STATUS_AVAILABLE)
        
        if capacity:
            query = query.filter(Room.capacity >= capacity)
        if room_type:
            query = query.filter_by(room_type=room_type)
        
        rooms = query.all()
        
        available_rooms = []
        for room in rooms:
            if room.is_available(start, end):
                available_rooms.append(room)
        
        return available_rooms

    @staticmethod
    def check_room_availability(room, start_time, end_time, exclude_reservation_id=None):
        start = datetime.fromisoformat(start_time) if isinstance(start_time, str) else start_time
        end = datetime.fromisoformat(end_time) if isinstance(end_time, str) else end_time
        
        return room.is_available(start, end, exclude_reservation_id)

    @staticmethod
    def create_reservation(data, user, meeting=None):
        room_id = data.get('room_id')
        room = Room.query.get(room_id)
        
        if not room:
            return None, '会议室不存在'
        
        if room.status != Room.STATUS_AVAILABLE:
            return None, f'会议室状态不可用: {room.get_status_display()}'
        
        start_time = datetime.fromisoformat(data.get('start_time'))
        end_time = datetime.fromisoformat(data.get('end_time'))
        
        if not RoomService.check_room_availability(room, start_time, end_time):
            return None, '该时间段会议室已被预约'
        
        user_priority = RoomService._get_user_priority(user)
        if room.min_priority < user_priority:
            return None, f'您没有权限预约此会议室（需要优先级{room.min_priority}）'
        
        reservation = Reservation(
            meeting_id=meeting.id if meeting else data.get('meeting_id'),
            room_id=room.id,
            user_id=user.id,
            title=data.get('title', room.name),
            purpose=data.get('purpose'),
            start_time=start_time,
            end_time=end_time,
            expected_attendees=data.get('expected_attendees', 0),
            equipment_ids=data.get('equipment_ids'),
            priority=user_priority,
            status=Reservation.STATUS_PENDING
        )
        
        reservation.check_in_code = RoomService._generate_check_in_code()
        
        db.session.add(reservation)
        db.session.commit()
        
        reservation.qr_code = RoomService._generate_qr_content('reservation', reservation.id)
        db.session.commit()
        
        return reservation, '预约成功'

    @staticmethod
    def confirm_reservation(reservation, reviewer):
        if reservation.status != Reservation.STATUS_PENDING:
            return False, f'当前状态不允许确认: {reservation.get_status_display()}'
        
        if not RoomService.check_room_availability(
            reservation.room, 
            reservation.start_time, 
            reservation.end_time,
            exclude_reservation_id=reservation.id
        ):
            return False, '该时间段会议室已被其他预约占用'
        
        reservation.status = Reservation.STATUS_CONFIRMED
        reservation.reviewer_id = reviewer.id
        reservation.reviewed_at = datetime.utcnow()
        
        db.session.commit()
        
        return True, '预约已确认'

    @staticmethod
    def cancel_reservation(reservation, reason=''):
        if reservation.status not in [Reservation.STATUS_PENDING, Reservation.STATUS_CONFIRMED]:
            return False, f'当前状态不允许取消: {reservation.get_status_display()}'
        
        reservation.status = Reservation.STATUS_CANCELLED
        db.session.commit()
        
        return True, '预约已取消'

    @staticmethod
    def check_in(reservation, check_in_data):
        if reservation.status != Reservation.STATUS_CONFIRMED:
            return False, f'当前状态不允许签到: {reservation.get_status_display()}'
        
        now = datetime.utcnow()
        
        if reservation.start_time - timedelta(minutes=30) > now:
            return False, '签到时间未到，请提前30分钟内签到'
        
        if reservation.end_time < now:
            return False, '预约已过期，无法签到'
        
        success = reservation.start_use()
        if not success:
            return False, '签到失败'
        
        log = UsageLog(
            reservation_id=reservation.id,
            room_id=reservation.room_id,
            user_id=reservation.user_id,
            action=UsageLog.ACTION_CHECK_IN,
            details=f'签到成功，签到时间: {now}'
        )
        db.session.add(log)
        db.session.commit()
        
        return True, '签到成功'

    @staticmethod
    def check_out(reservation):
        if reservation.status != Reservation.STATUS_IN_USE:
            return False, f'当前状态不允许签出: {reservation.get_status_display()}'
        
        success = reservation.end_use()
        if not success:
            return False, '签出失败'
        
        log = UsageLog(
            reservation_id=reservation.id,
            room_id=reservation.room_id,
            user_id=reservation.user_id,
            action=UsageLog.ACTION_CHECK_OUT,
            details=f'签出成功，使用时长: {reservation.get_duration_minutes()} 分钟'
        )
        db.session.add(log)
        db.session.commit()
        
        return True, '签出成功'

    @staticmethod
    def extend_reservation(reservation, new_end_time):
        if reservation.status not in [Reservation.STATUS_CONFIRMED, Reservation.STATUS_IN_USE]:
            return False, f'当前状态不允许延期: {reservation.get_status_display()}'
        
        new_end = datetime.fromisoformat(new_end_time) if isinstance(new_end_time, str) else new_end_time
        
        if new_end <= reservation.end_time:
            return False, '延期时间必须晚于原结束时间'
        
        if not RoomService.check_room_availability(
            reservation.room,
            reservation.end_time,
            new_end,
            exclude_reservation_id=reservation.id
        ):
            return False, '延期时间段已被占用'
        
        old_end = reservation.end_time
        reservation.end_time = new_end
        db.session.commit()
        
        log = UsageLog(
            reservation_id=reservation.id,
            room_id=reservation.room_id,
            user_id=reservation.user_id,
            action=UsageLog.ACTION_EXTEND,
            details=f'延期成功，从 {old_end} 延期至 {new_end}'
        )
        db.session.add(log)
        db.session.commit()
        
        return True, '延期成功'

    @staticmethod
    def get_room_usage_logs(room):
        return UsageLog.query.filter_by(room_id=room.id).order_by(
            UsageLog.created_at.desc()
        ).all()

    @staticmethod
    def get_user_reservations(user, status=None):
        query = Reservation.query.filter_by(user_id=user.id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(Reservation.created_at.desc()).all()

    @staticmethod
    def get_room_reservations(room, status=None, start_time=None, end_time=None):
        query = Reservation.query.filter_by(room_id=room.id)
        
        if status:
            query = query.filter_by(status=status)
        if start_time:
            start = datetime.fromisoformat(start_time) if isinstance(start_time, str) else start_time
            query = query.filter(Reservation.start_time >= start)
        if end_time:
            end = datetime.fromisoformat(end_time) if isinstance(end_time, str) else end_time
            query = query.filter(Reservation.end_time <= end)
        
        return query.order_by(Reservation.start_time).all()

    @staticmethod
    def add_equipment(room, data):
        equipment = Equipment(
            room_id=room.id,
            name=data.get('name'),
            code=data.get('code'),
            equipment_type=data.get('equipment_type', 'other'),
            model=data.get('model'),
            serial_number=data.get('serial_number'),
            status=Equipment.STATUS_AVAILABLE,
            description=data.get('description')
        )
        
        db.session.add(equipment)
        db.session.commit()
        
        return equipment, '设备添加成功'

    @staticmethod
    def _generate_qr_content(type_, id_):
        return f'meeting_{type_}_{id_}_{uuid.uuid4().hex[:8]}'

    @staticmethod
    def _generate_check_in_code():
        return ''.join(random.choices(string.digits, k=6))

    @staticmethod
    def _get_user_priority(user):
        if not user.role:
            return 4
        
        priority_map = {
            'admin': 1,
            'secretary': 2,
            'manager': 3,
            'user': 4
        }
        
        return priority_map.get(user.role.name, 4)
