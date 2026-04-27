from flask import jsonify, request
from flask_login import login_required, current_user
from app.rooms import rooms
from app import db
from app.models import Room, Equipment, Reservation, UsageLog, Meeting
from app.services.room_service import RoomService
from app.services.notification_service import NotificationService
from datetime import datetime, timedelta


@rooms.route('/', methods=['GET'])
@login_required
def list_rooms():
    status = request.args.get('status')
    room_type = request.args.get('type')
    capacity = request.args.get('capacity', type=int)
    
    query = Room.query
    
    if status:
        query = query.filter_by(status=status)
    if room_type:
        query = query.filter_by(room_type=room_type)
    if capacity:
        query = query.filter(Room.capacity >= capacity)
    
    rooms_list = query.order_by(Room.name).all()
    
    return jsonify({
        'rooms': [
            {
                'id': r.id,
                'name': r.name,
                'code': r.code,
                'location': r.location,
                'floor': r.floor,
                'building': r.building,
                'capacity': r.capacity,
                'room_type': r.get_room_type_display(),
                'room_type_code': r.room_type,
                'min_priority': r.min_priority,
                'status': r.get_status_display(),
                'status_code': r.status,
                'qr_code': r.qr_code,
                'description': r.description,
                'equipment_count': r.equipment.count()
            } for r in rooms_list
        ]
    })


@rooms.route('/available', methods=['GET'])
@login_required
def list_available_rooms():
    start_time = request.args.get('start_time')
    end_time = request.args.get('end_time')
    capacity = request.args.get('capacity', type=int)
    room_type = request.args.get('type')
    
    if not start_time or not end_time:
        return jsonify({'error': 'start_time and end_time are required'}), 400
    
    available_rooms = RoomService.get_available_rooms(
        start_time, end_time, capacity, room_type
    )
    
    return jsonify({
        'start_time': start_time,
        'end_time': end_time,
        'available_rooms': [
            {
                'id': r.id,
                'name': r.name,
                'code': r.code,
                'location': r.location,
                'capacity': r.capacity,
                'room_type': r.get_room_type_display(),
                'description': r.description
            } for r in available_rooms
        ]
    })


@rooms.route('/', methods=['POST'])
@login_required
def create_room():
    if not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    room, message = RoomService.create_room(data)
    
    if not room:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'room': {
            'id': room.id,
            'name': room.name,
            'code': room.code
        }
    }), 201


@rooms.route('/<int:room_id>', methods=['GET'])
@login_required
def get_room(room_id):
    room = Room.query.get_or_404(room_id)
    
    equipment = room.equipment.all()
    
    return jsonify({
        'room': {
            'id': room.id,
            'name': room.name,
            'code': room.code,
            'location': room.location,
            'floor': room.floor,
            'building': room.building,
            'capacity': room.capacity,
            'room_type': room.get_room_type_display(),
            'room_type_code': room.room_type,
            'min_priority': room.min_priority,
            'status': room.get_status_display(),
            'status_code': room.status,
            'qr_code': room.qr_code,
            'description': room.description
        },
        'equipment': [
            {
                'id': e.id,
                'name': e.name,
                'code': e.code,
                'equipment_type': e.get_equipment_type_display(),
                'model': e.model,
                'status': e.get_status_display()
            } for e in equipment
        ]
    })


@rooms.route('/<int:room_id>/availability', methods=['GET'])
@login_required
def check_room_availability(room_id):
    room = Room.query.get_or_404(room_id)
    
    start_time = request.args.get('start_time')
    end_time = request.args.get('end_time')
    
    if not start_time or not end_time:
        return jsonify({'error': 'start_time and end_time are required'}), 400
    
    is_available = RoomService.check_room_availability(room, start_time, end_time)
    
    return jsonify({
        'room_id': room.id,
        'room_name': room.name,
        'start_time': start_time,
        'end_time': end_time,
        'available': is_available
    })


@rooms.route('/reservations', methods=['GET'])
@login_required
def list_reservations():
    room_id = request.args.get('room_id', type=int)
    status = request.args.get('status')
    my_only = request.args.get('my_only', 'false').lower() == 'true'
    
    query = Reservation.query
    
    if room_id:
        query = query.filter_by(room_id=room_id)
    if status:
        query = query.filter_by(status=status)
    if my_only:
        query = query.filter_by(user_id=current_user.id)
    
    reservations = query.order_by(Reservation.start_time).all()
    
    return jsonify({
        'reservations': [
            {
                'id': r.id,
                'meeting_id': r.meeting_id,
                'room_id': r.room_id,
                'room_name': r.room.name if r.room else None,
                'title': r.title,
                'purpose': r.purpose,
                'start_time': str(r.start_time),
                'end_time': str(r.end_time),
                'actual_start_time': str(r.actual_start_time) if r.actual_start_time else None,
                'actual_end_time': str(r.actual_end_time) if r.actual_end_time else None,
                'expected_attendees': r.expected_attendees,
                'status': r.get_status_display(),
                'status_code': r.status,
                'check_in_code': r.check_in_code,
                'priority': r.priority,
                'duration_minutes': r.get_scheduled_duration_minutes(),
                'actual_duration_minutes': r.get_duration_minutes(),
                'user': r.user.name if r.user else None,
                'created_at': str(r.created_at)
            } for r in reservations
        ]
    })


@rooms.route('/reservations', methods=['POST'])
@login_required
def create_reservation():
    data = request.get_json()
    
    reservation, message = RoomService.create_reservation(data, current_user)
    
    if not reservation:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'reservation': {
            'id': reservation.id,
            'room_name': reservation.room.name if reservation.room else None,
            'title': reservation.title,
            'start_time': str(reservation.start_time),
            'end_time': str(reservation.end_time),
            'status': reservation.get_status_display(),
            'check_in_code': reservation.check_in_code,
            'qr_code': reservation.qr_code
        }
    }), 201


@rooms.route('/reservations/<int:reservation_id>', methods=['GET'])
@login_required
def get_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if reservation.user_id != current_user.id and not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    return jsonify({
        'reservation': {
            'id': reservation.id,
            'meeting_id': reservation.meeting_id,
            'room_id': reservation.room_id,
            'room_name': reservation.room.name if reservation.room else None,
            'title': reservation.title,
            'purpose': reservation.purpose,
            'start_time': str(reservation.start_time),
            'end_time': str(reservation.end_time),
            'actual_start_time': str(reservation.actual_start_time) if reservation.actual_start_time else None,
            'actual_end_time': str(reservation.actual_end_time) if reservation.actual_end_time else None,
            'expected_attendees': reservation.expected_attendees,
            'equipment_ids': reservation.equipment_ids,
            'status': reservation.get_status_display(),
            'status_code': reservation.status,
            'qr_code': reservation.qr_code,
            'check_in_code': reservation.check_in_code,
            'priority': reservation.priority,
            'review_comments': reservation.review_comments,
            'user': {
                'id': reservation.user.id,
                'name': reservation.user.name
            } if reservation.user else None,
            'created_at': str(reservation.created_at)
        }
    })


@rooms.route('/reservations/<int:reservation_id>/confirm', methods=['POST'])
@login_required
def confirm_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = RoomService.confirm_reservation(reservation, current_user)
    
    if success:
        NotificationService.send_reservation_notification(reservation, 'confirm')
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@rooms.route('/reservations/<int:reservation_id>/cancel', methods=['POST'])
@login_required
def cancel_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if reservation.user_id != current_user.id and not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json() or {}
    reason = data.get('reason', '')
    
    if reason:
        reservation.review_comments = reason
    
    success, message = RoomService.cancel_reservation(reservation, reason)
    
    if success:
        NotificationService.send_reservation_notification(reservation, 'cancel')
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@rooms.route('/reservations/<int:reservation_id>/check-in', methods=['POST'])
@login_required
def check_in(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if reservation.user_id != current_user.id and not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json() or {}
    check_in_code = data.get('check_in_code')
    
    if check_in_code and check_in_code != reservation.check_in_code:
        return jsonify({'error': 'Invalid check-in code'}), 400
    
    success, message = RoomService.check_in(reservation, data)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@rooms.route('/reservations/<int:reservation_id>/check-out', methods=['POST'])
@login_required
def check_out(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if reservation.user_id != current_user.id and not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = RoomService.check_out(reservation)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@rooms.route('/reservations/<int:reservation_id>/extend', methods=['POST'])
@login_required
def extend_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if reservation.user_id != current_user.id and not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    new_end_time = data.get('new_end_time')
    
    if not new_end_time:
        return jsonify({'error': 'new_end_time is required'}), 400
    
    success, message = RoomService.extend_reservation(reservation, new_end_time)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@rooms.route('/<int:room_id>/equipment', methods=['GET'])
@login_required
def list_room_equipment(room_id):
    room = Room.query.get_or_404(room_id)
    
    equipment = room.equipment.all()
    
    return jsonify({
        'room_id': room.id,
        'room_name': room.name,
        'equipment': [
            {
                'id': e.id,
                'name': e.name,
                'code': e.code,
                'equipment_type': e.get_equipment_type_display(),
                'model': e.model,
                'serial_number': e.serial_number,
                'status': e.get_status_display(),
                'description': e.description
            } for e in equipment
        ]
    })


@rooms.route('/<int:room_id>/equipment', methods=['POST'])
@login_required
def add_equipment(room_id):
    room = Room.query.get_or_404(room_id)
    
    if not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    equipment, message = RoomService.add_equipment(room, data)
    
    return jsonify({
        'message': message,
        'equipment': {
            'id': equipment.id,
            'name': equipment.name,
            'code': equipment.code
        }
    }), 201


@rooms.route('/<int:room_id>/usage-logs', methods=['GET'])
@login_required
def get_room_usage_logs(room_id):
    room = Room.query.get_or_404(room_id)
    
    if not current_user.can('manage_rooms'):
        return jsonify({'error': 'Permission denied'}), 403
    
    logs = RoomService.get_room_usage_logs(room)
    
    return jsonify({
        'room_id': room.id,
        'room_name': room.name,
        'usage_logs': [
            {
                'id': l.id,
                'reservation_id': l.reservation_id,
                'action': l.get_action_display(),
                'details': l.details,
                'user': l.user.name if l.user else None,
                'created_at': str(l.created_at)
            } for l in logs
        ]
    })


@rooms.route('/scan-qr', methods=['POST'])
@login_required
def scan_qr_code():
    data = request.get_json()
    qr_content = data.get('qr_content')
    
    if not qr_content:
        return jsonify({'error': 'qr_content is required'}), 400
    
    result, message = RoomService.scan_qr_code(qr_content, current_user)
    
    if not result:
        return jsonify({'error': message}), 400
    
    reservation = result.get('reservation')
    action_type = result.get('type')
    
    return jsonify({
        'type': action_type,
        'message': message,
        'reservation': {
            'id': reservation.id,
            'room_name': reservation.room.name if reservation.room else None,
            'title': reservation.title,
            'status': reservation.get_status_display(),
            'actual_start_time': str(reservation.actual_start_time) if reservation.actual_start_time else None,
            'actual_end_time': str(reservation.actual_end_time) if reservation.actual_end_time else None,
            'duration_minutes': reservation.get_duration_minutes()
        } if reservation else None
    })


@rooms.route('/equipment-usages', methods=['GET'])
@login_required
def list_equipment_usages():
    from app.models import EquipmentUsage
    
    reservation_id = request.args.get('reservation_id', type=int)
    equipment_id = request.args.get('equipment_id', type=int)
    
    query = EquipmentUsage.query
    
    if reservation_id:
        query = query.filter_by(reservation_id=reservation_id)
    if equipment_id:
        query = query.filter_by(equipment_id=equipment_id)
    
    query = query.order_by(EquipmentUsage.start_time.desc())
    usages = query.all()
    
    return jsonify({
        'equipment_usages': [
            {
                'id': u.id,
                'reservation_id': u.reservation_id,
                'equipment_id': u.equipment_id,
                'equipment_name': Equipment.query.get(u.equipment_id).name if u.equipment_id else None,
                'room_id': u.room_id,
                'user': u.user.name if u.user else None,
                'start_time': str(u.start_time),
                'end_time': str(u.end_time) if u.end_time else None,
                'duration_minutes': u.duration_minutes,
                'status': u.get_status_display(),
                'notes': u.notes
            } for u in usages
        ]
    })
