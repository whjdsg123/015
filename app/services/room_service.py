from datetime import datetime, timedelta
import uuid
import random
import string
import json
from app import db
from app.models import Room, Equipment, Reservation, UsageLog, Meeting, EquipmentUsage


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
        
        RoomService._start_equipment_usage(reservation)
        
        log = UsageLog(
            reservation_id=reservation.id,
            room_id=reservation.room_id,
            user_id=reservation.user_id,
            action=UsageLog.ACTION_CHECK_IN,
            details=f'签到成功，签到时间: {now}'
        )
        db.session.add(log)
        db.session.commit()
        
        return True, '签到成功，设备已自动开启计时'

    @staticmethod
    def _start_equipment_usage(reservation):
        room = reservation.room
        if not room:
            return
        
        equipment_list = room.equipment.filter_by(
            status=Equipment.STATUS_AVAILABLE
        ).all()
        
        selected_equipment_ids = []
        if reservation.equipment_ids:
            try:
                selected_equipment_ids = json.loads(reservation.equipment_ids)
                if isinstance(selected_equipment_ids, str):
                    selected_equipment_ids = [int(x.strip()) for x in selected_equipment_ids.split(',') if x.strip()]
            except (json.JSONDecodeError, ValueError):
                selected_equipment_ids = []
        
        for equipment in equipment_list:
            should_start = True
            if selected_equipment_ids and equipment.id not in selected_equipment_ids:
                should_start = False
            
            if should_start:
                equipment.status = Equipment.STATUS_IN_USE
                
                usage = EquipmentUsage(
                    reservation_id=reservation.id,
                    equipment_id=equipment.id,
                    room_id=room.id,
                    user_id=reservation.user_id,
                    status=EquipmentUsage.STATUS_IN_USE,
                    notes=f'签到时自动启动设备使用计时'
                )
                db.session.add(usage)
        
        db.session.flush()

    @staticmethod
    def check_out(reservation):
        if reservation.status != Reservation.STATUS_IN_USE:
            return False, f'当前状态不允许签出: {reservation.get_status_display()}'
        
        success = reservation.end_use()
        if not success:
            return False, '签出失败'
        
        usage_summary = RoomService._end_equipment_usage(reservation)
        
        log = UsageLog(
            reservation_id=reservation.id,
            room_id=reservation.room_id,
            user_id=reservation.user_id,
            action=UsageLog.ACTION_CHECK_OUT,
            details=f'签出成功，使用时长: {reservation.get_duration_minutes()} 分钟。设备使用统计: {usage_summary}'
        )
        db.session.add(log)
        db.session.commit()
        
        return True, f'签出成功，{usage_summary}'

    @staticmethod
    def _end_equipment_usage(reservation):
        room = reservation.room
        if not room:
            return '无设备使用记录'
        
        usages = EquipmentUsage.query.filter_by(
            reservation_id=reservation.id,
            status=EquipmentUsage.STATUS_IN_USE
        ).all()
        
        stopped_count = 0
        total_minutes = 0
        
        for usage in usages:
            if usage.end_usage():
                stopped_count += 1
                total_minutes += usage.duration_minutes
                
                equipment = Equipment.query.get(usage.equipment_id)
                if equipment:
                    equipment.status = Equipment.STATUS_AVAILABLE
        
        if stopped_count > 0:
            return f'{stopped_count} 台设备已关闭，累计使用 {total_minutes} 分钟'
        else:
            return '无设备使用'

    @staticmethod
    def scan_qr_code(qr_content, user):
        if not qr_content:
            return None, '二维码内容为空'
        
        parts = qr_content.split('_')
        if len(parts) < 3:
            return None, '无效的二维码格式'
        
        type_ = parts[1] if len(parts) > 1 else None
        
        if type_ == 'reservation':
            reservation_id = parts[2] if len(parts) > 2 else None
            if not reservation_id or not reservation_id.isdigit():
                return None, '无效的预约ID'
            
            reservation = Reservation.query.get(int(reservation_id))
            if not reservation:
                return None, '预约不存在'
            
            if reservation.user_id != user.id and not user.can('manage_rooms'):
                return None, '您不是该预约的持有人'
            
            if reservation.status == Reservation.STATUS_CONFIRMED:
                success, message = RoomService.check_in(reservation, {})
                return {
                    'type': 'check_in',
                    'reservation': reservation,
                    'message': message
                }, message
            elif reservation.status == Reservation.STATUS_IN_USE:
                success, message = RoomService.check_out(reservation)
                return {
                    'type': 'check_out',
                    'reservation': reservation,
                    'message': message
                }, message
            else:
                return None, f'预约当前状态为: {reservation.get_status_display()}'
        
        elif type_ == 'room':
            room_id = parts[2] if len(parts) > 2 else None
            if not room_id or not room_id.isdigit():
                return None, '无效的会议室ID'
            
            room = Room.query.get(int(room_id))
            if not room:
                return None, '会议室不存在'
            
            now = datetime.utcnow()
            active_reservation = Reservation.query.filter(
                Reservation.room_id == room.id,
                Reservation.status == Reservation.STATUS_CONFIRMED,
                Reservation.start_time <= now + timedelta(minutes=30),
                Reservation.end_time > now
            ).order_by(Reservation.start_time).first()
            
            if active_reservation:
                if active_reservation.user_id == user.id or user.can('manage_rooms'):
                    success, message = RoomService.check_in(active_reservation, {})
                    return {
                        'type': 'check_in',
                        'reservation': active_reservation,
                        'message': message
                    }, message
                else:
                    return None, '您不是该预约的持有人'
            else:
                in_use_reservation = Reservation.query.filter(
                    Reservation.room_id == room.id,
                    Reservation.status == Reservation.STATUS_IN_USE
                ).first()
                
                if in_use_reservation:
                    if in_use_reservation.user_id == user.id or user.can('manage_rooms'):
                        success, message = RoomService.check_out(in_use_reservation)
                        return {
                            'type': 'check_out',
                            'reservation': in_use_reservation,
                            'message': message
                        }, message
                    else:
                        return None, '您不是该预约的持有人'
                else:
                    return None, '该会议室当前没有有效的预约'
        
        return None, '未知的二维码类型'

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
