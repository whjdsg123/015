from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager


class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True)
    description = db.Column(db.String(256))
    users = db.relationship('User', backref='role', lazy='dynamic')

    def __repr__(self):
        return f'<Role {self.name}>'


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True)
    email = db.Column(db.String(128), unique=True, index=True)
    password_hash = db.Column(db.String(256))
    name = db.Column(db.String(64))
    department = db.Column(db.String(128))
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    meetings_created = db.relationship('Meeting', backref='creator', lazy='dynamic')
    tasks_created = db.relationship('Task', backref='creator', lazy='dynamic', foreign_keys='Task.creator_id')
    tasks_assigned = db.relationship('Task', backref='assignee', lazy='dynamic', foreign_keys='Task.assignee_id')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    meeting_participations = db.relationship('MeetingParticipant', backref='user', lazy='dynamic')
    outcomes = db.relationship('Outcome', backref='submitter', lazy='dynamic')
    reservations = db.relationship('Reservation', backref='user', lazy='dynamic')

    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')

    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)

    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)

    def can(self, permission):
        if self.role:
            permissions = {
                'admin': ['create_meeting', 'approve_topic', 'manage_budget', 'approve_outcome', 'manage_rooms', 'send_notifications', 'view_all'],
                'secretary': ['create_meeting', 'approve_topic', 'approve_outcome', 'send_notifications', 'view_related'],
                'manager': ['create_meeting', 'view_related'],
                'user': ['submit_topic', 'submit_outcome', 'view_related']
            }
            return permission in permissions.get(self.role.name, [])
        return False

    def __repr__(self):
        return f'<User {self.username}>'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class Meeting(db.Model):
    __tablename__ = 'meetings'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text)
    
    MEETING_LEVELS = {
        'level1': {'name': '一级会议', 'budget_limit': 100000, 'room_priority': 1},
        'level2': {'name': '二级会议', 'budget_limit': 50000, 'room_priority': 2},
        'level3': {'name': '三级会议', 'budget_limit': 20000, 'room_priority': 3},
        'level4': {'name': '四级会议', 'budget_limit': 5000, 'room_priority': 4}
    }
    level = db.Column(db.String(20), default='level4')
    
    STATUS_DRAFT = 'draft'
    STATUS_TOPIC_COLLECTING = 'topic_collecting'
    STATUS_TOPIC_APPROVING = 'topic_approving'
    STATUS_SCHEDULED = 'scheduled'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_COMPLETED = 'completed'
    STATUS_ARCHIVED = 'archived'
    STATUS_CANCELLED = 'cancelled'
    
    status = db.Column(db.String(32), default=STATUS_DRAFT)
    
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    location = db.Column(db.String(256))
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'))
    
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    secretary_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    expected_attendees = db.Column(db.Integer, default=0)
    actual_attendees = db.Column(db.Integer)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    topics = db.relationship('Topic', backref='meeting', lazy='dynamic')
    participants = db.relationship('MeetingParticipant', backref='meeting', lazy='dynamic')
    materials = db.relationship('MeetingMaterial', backref='meeting', lazy='dynamic')
    minutes = db.relationship('MeetingMinutes', backref='meeting', uselist=False, lazy=True)
    tasks = db.relationship('Task', backref='meeting', lazy='dynamic')
    outcomes = db.relationship('Outcome', backref='meeting', lazy='dynamic')
    budget = db.relationship('Budget', backref='meeting', uselist=False, lazy=True)
    notifications = db.relationship('Notification', backref='meeting', lazy='dynamic')
    reservation = db.relationship('Reservation', backref='meeting', uselist=False, lazy=True)

    def get_budget_limit(self):
        return self.MEETING_LEVELS.get(self.level, {}).get('budget_limit', 5000)

    def get_room_priority(self):
        return self.MEETING_LEVELS.get(self.level, {}).get('room_priority', 4)

    def get_status_display(self):
        status_names = {
            self.STATUS_DRAFT: '草稿',
            self.STATUS_TOPIC_COLLECTING: '议题征集中',
            self.STATUS_TOPIC_APPROVING: '议题审批中',
            self.STATUS_SCHEDULED: '已排期',
            self.STATUS_IN_PROGRESS: '进行中',
            self.STATUS_COMPLETED: '已结束',
            self.STATUS_ARCHIVED: '已归档',
            self.STATUS_CANCELLED: '已取消'
        }
        return status_names.get(self.status, self.status)

    def get_level_display(self):
        return self.MEETING_LEVELS.get(self.level, {}).get('name', '四级会议')

    def is_upcoming(self):
        if self.status == self.STATUS_SCHEDULED and self.start_time:
            return self.start_time > datetime.utcnow()
        return False

    def get_days_until_start(self):
        if self.start_time:
            delta = self.start_time - datetime.utcnow()
            return delta.days if delta.days >= 0 else -1
        return -1

    def __repr__(self):
        return f'<Meeting {self.title}>'


class Topic(db.Model):
    __tablename__ = 'topics'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text)
    proposer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    proposer_name = db.Column(db.String(64))
    proposer_department = db.Column(db.String(128))
    
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    
    status = db.Column(db.String(32), default=STATUS_PENDING)
    review_comments = db.Column(db.Text)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_at = db.Column(db.DateTime)
    
    order = db.Column(db.Integer, default=0)
    estimated_duration = db.Column(db.Integer, default=30)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_status_display(self):
        status_names = {
            self.STATUS_PENDING: '待审批',
            self.STATUS_APPROVED: '已通过',
            self.STATUS_REJECTED: '已驳回'
        }
        return status_names.get(self.status, self.status)

    def __repr__(self):
        return f'<Topic {self.title}>'


class MeetingParticipant(db.Model):
    __tablename__ = 'meeting_participants'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    ROLE_ATTENDEE = 'attendee'
    ROLE_ORGANIZER = 'organizer'
    ROLE_SECRETARY = 'secretary'
    ROLE_GUEST = 'guest'
    
    role = db.Column(db.String(32), default=ROLE_ATTENDEE)
    
    STATUS_INVITED = 'invited'
    STATUS_ACCEPTED = 'accepted'
    STATUS_DECLINED = 'declined'
    STATUS_TENTATIVE = 'tentative'
    
    status = db.Column(db.String(32), default=STATUS_INVITED)
    
    is_actual_attendee = db.Column(db.Boolean, default=False)
    sign_in_time = db.Column(db.DateTime)
    sign_out_time = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_role_display(self):
        role_names = {
            self.ROLE_ATTENDEE: '参会人',
            self.ROLE_ORGANIZER: '组织者',
            self.ROLE_SECRETARY: '秘书',
            self.ROLE_GUEST: '嘉宾'
        }
        return role_names.get(self.role, self.role)

    def get_status_display(self):
        status_names = {
            self.STATUS_INVITED: '已邀请',
            self.STATUS_ACCEPTED: '已接受',
            self.STATUS_DECLINED: '已拒绝',
            self.STATUS_TENTATIVE: '暂定'
        }
        return status_names.get(self.status, self.status)

    def __repr__(self):
        return f'<MeetingParticipant Meeting:{self.meeting_id}, User:{self.user_id}>'


class MeetingMaterial(db.Model):
    __tablename__ = 'meeting_materials'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    
    filename = db.Column(db.String(256), nullable=False)
    original_filename = db.Column(db.String(256), nullable=False)
    file_path = db.Column(db.String(512), nullable=False)
    file_size = db.Column(db.Integer)
    file_type = db.Column(db.String(64))
    
    MATERIAL_TYPE_AGENDA = 'agenda'
    MATERIAL_TYPE_PPT = 'ppt'
    MATERIAL_TYPE_REPORT = 'report'
    MATERIAL_TYPE_OTHER = 'other'
    
    material_type = db.Column(db.String(32), default=MATERIAL_TYPE_OTHER)
    
    description = db.Column(db.Text)
    uploader_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def get_material_type_display(self):
        type_names = {
            self.MATERIAL_TYPE_AGENDA: '议程',
            self.MATERIAL_TYPE_PPT: '演示文稿',
            self.MATERIAL_TYPE_REPORT: '报告',
            self.MATERIAL_TYPE_OTHER: '其他'
        }
        return type_names.get(self.material_type, self.material_type)

    def __repr__(self):
        return f'<MeetingMaterial {self.original_filename}>'


class MeetingMinutes(db.Model):
    __tablename__ = 'meeting_minutes'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    
    content = db.Column(db.Text)
    summary = db.Column(db.Text)
    
    STATUS_DRAFT = 'draft'
    STATUS_PENDING_REVIEW = 'pending_review'
    STATUS_REVIEWED = 'reviewed'
    STATUS_ARCHIVED = 'archived'
    
    status = db.Column(db.String(32), default=STATUS_DRAFT)
    
    author_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_at = db.Column(db.DateTime)
    review_comments = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_status_display(self):
        status_names = {
            self.STATUS_DRAFT: '草稿',
            self.STATUS_PENDING_REVIEW: '待确认',
            self.STATUS_REVIEWED: '已确认',
            self.STATUS_ARCHIVED: '已归档'
        }
        return status_names.get(self.status, self.status)

    def __repr__(self):
        return f'<MeetingMinutes Meeting:{self.meeting_id}>'


class Task(db.Model):
    __tablename__ = 'tasks'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text)
    
    STATUS_PENDING = 'pending'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_COMPLETED = 'completed'
    STATUS_OVERDUE = 'overdue'
    STATUS_CANCELLED = 'cancelled'
    
    status = db.Column(db.String(32), default=STATUS_PENDING)
    
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    assignee_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    deadline = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    progress = db.Column(db.Integer, default=0)
    priority = db.Column(db.Integer, default=2)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_status_display(self):
        status_names = {
            self.STATUS_PENDING: '待执行',
            self.STATUS_IN_PROGRESS: '执行中',
            self.STATUS_COMPLETED: '已完成',
            self.STATUS_OVERDUE: '已逾期',
            self.STATUS_CANCELLED: '已取消'
        }
        return status_names.get(self.status, self.status)

    def get_priority_display(self):
        priority_names = {
            1: '高',
            2: '中',
            3: '低'
        }
        return priority_names.get(self.priority, '中')

    def check_overdue(self):
        if self.status != self.STATUS_COMPLETED and self.deadline:
            if self.deadline < datetime.utcnow():
                self.status = self.STATUS_OVERDUE
                return True
        return False

    def __repr__(self):
        return f'<Task {self.title}>'


class Budget(db.Model):
    __tablename__ = 'budgets'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    
    total_budget = db.Column(db.Float, default=0)
    used_budget = db.Column(db.Float, default=0)
    remaining_budget = db.Column(db.Float, default=0)
    
    venue_budget = db.Column(db.Float, default=0)
    venue_used = db.Column(db.Float, default=0)
    venue_frozen = db.Column(db.Float, default=0)
    
    reception_budget = db.Column(db.Float, default=0)
    reception_used = db.Column(db.Float, default=0)
    reception_frozen = db.Column(db.Float, default=0)
    
    equipment_budget = db.Column(db.Float, default=0)
    equipment_used = db.Column(db.Float, default=0)
    equipment_frozen = db.Column(db.Float, default=0)
    
    other_budget = db.Column(db.Float, default=0)
    other_used = db.Column(db.Float, default=0)
    other_frozen = db.Column(db.Float, default=0)
    
    STATUS_DRAFT = 'draft'
    STATUS_APPROVED = 'approved'
    STATUS_FROZEN = 'frozen'
    STATUS_COMPLETED = 'completed'
    
    status = db.Column(db.String(32), default=STATUS_DRAFT)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    expenses = db.relationship('Expense', backref='budget', lazy='dynamic')

    def get_status_display(self):
        status_names = {
            self.STATUS_DRAFT: '草稿',
            self.STATUS_APPROVED: '已审批',
            self.STATUS_FROZEN: '已冻结',
            self.STATUS_COMPLETED: '已完成'
        }
        return status_names.get(self.status, self.status)

    def freeze_budget(self, category, amount):
        if category == 'venue':
            available = self.venue_budget - self.venue_used - self.venue_frozen
            if amount > available:
                return False, f'场地预算不足，可用金额: {available}'
            self.venue_frozen += amount
        elif category == 'reception':
            available = self.reception_budget - self.reception_used - self.reception_frozen
            if amount > available:
                return False, f'接待预算不足，可用金额: {available}'
            self.reception_frozen += amount
        elif category == 'equipment':
            available = self.equipment_budget - self.equipment_used - self.equipment_frozen
            if amount > available:
                return False, f'设备预算不足，可用金额: {available}'
            self.equipment_frozen += amount
        elif category == 'other':
            available = self.other_budget - self.other_used - self.other_frozen
            if amount > available:
                return False, f'其他预算不足，可用金额: {available}'
            self.other_frozen += amount
        
        self._update_total()
        return True, '冻结成功'

    def unfreeze_budget(self, category, amount):
        if category == 'venue':
            if amount > self.venue_frozen:
                return False, f'场地冻结金额不足，当前冻结: {self.venue_frozen}'
            self.venue_frozen -= amount
        elif category == 'reception':
            if amount > self.reception_frozen:
                return False, f'接待冻结金额不足，当前冻结: {self.reception_frozen}'
            self.reception_frozen -= amount
        elif category == 'equipment':
            if amount > self.equipment_frozen:
                return False, f'设备冻结金额不足，当前冻结: {self.equipment_frozen}'
            self.equipment_frozen -= amount
        elif category == 'other':
            if amount > self.other_frozen:
                return False, f'其他冻结金额不足，当前冻结: {self.other_frozen}'
            self.other_frozen -= amount
        
        self._update_total()
        return True, '解冻成功'

    def use_budget(self, category, amount):
        if category == 'venue':
            available = self.venue_budget - self.venue_used
            if amount > available:
                return False, f'场地预算超支，剩余金额: {available}'
            if amount <= self.venue_frozen:
                self.venue_frozen -= amount
            self.venue_used += amount
        elif category == 'reception':
            available = self.reception_budget - self.reception_used
            if amount > available:
                return False, f'接待预算超支，剩余金额: {available}'
            if amount <= self.reception_frozen:
                self.reception_frozen -= amount
            self.reception_used += amount
        elif category == 'equipment':
            available = self.equipment_budget - self.equipment_used
            if amount > available:
                return False, f'设备预算超支，剩余金额: {available}'
            if amount <= self.equipment_frozen:
                self.equipment_frozen -= amount
            self.equipment_used += amount
        elif category == 'other':
            available = self.other_budget - self.other_used
            if amount > available:
                return False, f'其他预算超支，剩余金额: {available}'
            if amount <= self.other_frozen:
                self.other_frozen -= amount
            self.other_used += amount
        
        self._update_total()
        return True, '使用成功'

    def _update_total(self):
        self.total_budget = (
            self.venue_budget + self.reception_budget + 
            self.equipment_budget + self.other_budget
        )
        self.used_budget = (
            self.venue_used + self.reception_used + 
            self.equipment_used + self.other_used
        )
        self.remaining_budget = self.total_budget - self.used_budget

    def get_available_by_category(self, category):
        if category == 'venue':
            return self.venue_budget - self.venue_used - self.venue_frozen
        elif category == 'reception':
            return self.reception_budget - self.reception_used - self.reception_frozen
        elif category == 'equipment':
            return self.equipment_budget - self.equipment_used - self.equipment_frozen
        elif category == 'other':
            return self.other_budget - self.other_used - self.other_frozen
        return 0

    def __repr__(self):
        return f'<Budget Meeting:{self.meeting_id}, Total:{self.total_budget}>'


class Expense(db.Model):
    __tablename__ = 'expenses'
    id = db.Column(db.Integer, primary_key=True)
    budget_id = db.Column(db.Integer, db.ForeignKey('budgets.id'))
    
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text)
    amount = db.Column(db.Float, nullable=False)
    
    CATEGORY_VENUE = 'venue'
    CATEGORY_RECEPTION = 'reception'
    CATEGORY_EQUIPMENT = 'equipment'
    CATEGORY_OTHER = 'other'
    
    category = db.Column(db.String(32), nullable=False)
    
    STATUS_DRAFT = 'draft'
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_PAID = 'paid'
    
    status = db.Column(db.String(32), default=STATUS_DRAFT)
    
    invoice_number = db.Column(db.String(128))
    receipt_path = db.Column(db.String(512))
    
    applicant_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_at = db.Column(db.DateTime)
    review_comments = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_category_display(self):
        category_names = {
            self.CATEGORY_VENUE: '场地',
            self.CATEGORY_RECEPTION: '接待',
            self.CATEGORY_EQUIPMENT: '设备',
            self.CATEGORY_OTHER: '其他'
        }
        return category_names.get(self.category, self.category)

    def get_status_display(self):
        status_names = {
            self.STATUS_DRAFT: '草稿',
            self.STATUS_PENDING: '待审批',
            self.STATUS_APPROVED: '已审批',
            self.STATUS_REJECTED: '已驳回',
            self.STATUS_PAID: '已支付'
        }
        return status_names.get(self.status, self.status)

    def __repr__(self):
        return f'<Expense {self.title}, Amount:{self.amount}>'


class Outcome(db.Model):
    __tablename__ = 'outcomes'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    submitter_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text)
    content = db.Column(db.Text)
    
    TYPE_PAPER = 'paper'
    TYPE_SUGGESTION = 'suggestion'
    TYPE_PROPOSAL = 'proposal'
    TYPE_OTHER = 'other'
    
    outcome_type = db.Column(db.String(32), default=TYPE_OTHER)
    
    STATUS_DRAFT = 'draft'
    STATUS_SUBMITTED = 'submitted'
    STATUS_CHECKING = 'checking'
    STATUS_SIMILAR = 'similar'
    STATUS_PENDING_REVIEW = 'pending_review'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_ARCHIVED = 'archived'
    
    status = db.Column(db.String(32), default=STATUS_DRAFT)
    
    similarity_score = db.Column(db.Float)
    similar_outcome_id = db.Column(db.Integer, db.ForeignKey('outcomes.id'))
    similar_reason = db.Column(db.Text)
    
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_at = db.Column(db.DateTime)
    review_comments = db.Column(db.Text)
    
    keywords = db.Column(db.String(512))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_type_display(self):
        type_names = {
            self.TYPE_PAPER: '论文',
            self.TYPE_SUGGESTION: '建议',
            self.TYPE_PROPOSAL: '提案',
            self.TYPE_OTHER: '其他'
        }
        return type_names.get(self.outcome_type, self.outcome_type)

    def get_status_display(self):
        status_names = {
            self.STATUS_DRAFT: '草稿',
            self.STATUS_SUBMITTED: '已提交',
            self.STATUS_CHECKING: '查重中',
            self.STATUS_SIMILAR: '疑似重复',
            self.STATUS_PENDING_REVIEW: '待审核',
            self.STATUS_APPROVED: '已通过',
            self.STATUS_REJECTED: '已驳回',
            self.STATUS_ARCHIVED: '已入库'
        }
        return status_names.get(self.status, self.status)

    def __repr__(self):
        return f'<Outcome {self.title}>'


class OutcomeAttachment(db.Model):
    __tablename__ = 'outcome_attachments'
    id = db.Column(db.Integer, primary_key=True)
    outcome_id = db.Column(db.Integer, db.ForeignKey('outcomes.id'))
    
    filename = db.Column(db.String(256), nullable=False)
    original_filename = db.Column(db.String(256), nullable=False)
    file_path = db.Column(db.String(512), nullable=False)
    file_size = db.Column(db.Integer)
    file_type = db.Column(db.String(64))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<OutcomeAttachment {self.original_filename}>'


class Room(db.Model):
    __tablename__ = 'rooms'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    code = db.Column(db.String(32), unique=True)
    
    location = db.Column(db.String(256))
    floor = db.Column(db.String(32))
    building = db.Column(db.String(128))
    
    capacity = db.Column(db.Integer, default=10)
    
    TYPE_MEETING_ROOM = 'meeting_room'
    TYPE_VIDEOCONFERENCE_ROOM = 'videoconference_room'
    TYPE_TRAINING_ROOM = 'training_room'
    TYPE_OTHER = 'other'
    
    room_type = db.Column(db.String(32), default=TYPE_MEETING_ROOM)
    
    min_priority = db.Column(db.Integer, default=4)
    
    STATUS_AVAILABLE = 'available'
    STATUS_MAINTENANCE = 'maintenance'
    STATUS_DISABLED = 'disabled'
    
    status = db.Column(db.String(32), default=STATUS_AVAILABLE)
    
    qr_code = db.Column(db.String(512))
    
    description = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    equipment = db.relationship('Equipment', backref='room', lazy='dynamic')
    reservations = db.relationship('Reservation', backref='room', lazy='dynamic')
    meetings = db.relationship('Meeting', backref='room_obj', lazy='dynamic')

    def get_room_type_display(self):
        type_names = {
            self.TYPE_MEETING_ROOM: '会议室',
            self.TYPE_VIDEOCONFERENCE_ROOM: '视频会议室',
            self.TYPE_TRAINING_ROOM: '培训室',
            self.TYPE_OTHER: '其他'
        }
        return type_names.get(self.room_type, self.room_type)

    def get_status_display(self):
        status_names = {
            self.STATUS_AVAILABLE: '可用',
            self.STATUS_MAINTENANCE: '维护中',
            self.STATUS_DISABLED: '禁用'
        }
        return status_names.get(self.status, self.status)

    def is_available(self, start_time, end_time, exclude_reservation_id=None):
        if self.status != self.STATUS_AVAILABLE:
            return False
        
        from app import db
        
        query = Reservation.query.filter(
            Reservation.room_id == self.id,
            Reservation.status.in_([Reservation.STATUS_PENDING, Reservation.STATUS_CONFIRMED, Reservation.STATUS_IN_USE]),
            Reservation.start_time < end_time,
            Reservation.end_time > start_time
        )
        
        if exclude_reservation_id:
            query = query.filter(Reservation.id != exclude_reservation_id)
        
        conflicting = query.first()
        return conflicting is None

    def __repr__(self):
        return f'<Room {self.name}>'


class Equipment(db.Model):
    __tablename__ = 'equipment'
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'))
    
    name = db.Column(db.String(128), nullable=False)
    code = db.Column(db.String(32), unique=True)
    
    TYPE_PROJECTOR = 'projector'
    TYPE_WHITEBOARD = 'whiteboard'
    TYPE_VIDEOCONFERENCE = 'videoconference'
    TYPE_MICROPHONE = 'microphone'
    TYPE_SPEAKER = 'speaker'
    TYPE_COMPUTER = 'computer'
    TYPE_OTHER = 'other'
    
    equipment_type = db.Column(db.String(32), default=TYPE_OTHER)
    
    model = db.Column(db.String(128))
    serial_number = db.Column(db.String(128))
    
    STATUS_AVAILABLE = 'available'
    STATUS_MAINTENANCE = 'maintenance'
    STATUS_DISABLED = 'disabled'
    STATUS_IN_USE = 'in_use'
    
    status = db.Column(db.String(32), default=STATUS_AVAILABLE)
    
    description = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_equipment_type_display(self):
        type_names = {
            self.TYPE_PROJECTOR: '投影仪',
            self.TYPE_WHITEBOARD: '白板',
            self.TYPE_VIDEOCONFERENCE: '视频会议设备',
            self.TYPE_MICROPHONE: '麦克风',
            self.TYPE_SPEAKER: '音箱',
            self.TYPE_COMPUTER: '电脑',
            self.TYPE_OTHER: '其他'
        }
        return type_names.get(self.equipment_type, self.equipment_type)

    def get_status_display(self):
        status_names = {
            self.STATUS_AVAILABLE: '可用',
            self.STATUS_MAINTENANCE: '维护中',
            self.STATUS_DISABLED: '禁用',
            self.STATUS_IN_USE: '使用中'
        }
        return status_names.get(self.status, self.status)

    def __repr__(self):
        return f'<Equipment {self.name}>'


class Reservation(db.Model):
    __tablename__ = 'reservations'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    title = db.Column(db.String(256), nullable=False)
    purpose = db.Column(db.Text)
    
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    actual_start_time = db.Column(db.DateTime)
    actual_end_time = db.Column(db.DateTime)
    
    expected_attendees = db.Column(db.Integer, default=0)
    
    equipment_ids = db.Column(db.Text)
    
    STATUS_PENDING = 'pending'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_IN_USE = 'in_use'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_DENIED = 'denied'
    
    status = db.Column(db.String(32), default=STATUS_PENDING)
    
    qr_code = db.Column(db.String(512))
    check_in_code = db.Column(db.String(16))
    
    priority = db.Column(db.Integer, default=4)
    
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_at = db.Column(db.DateTime)
    review_comments = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_status_display(self):
        status_names = {
            self.STATUS_PENDING: '待确认',
            self.STATUS_CONFIRMED: '已确认',
            self.STATUS_IN_USE: '使用中',
            self.STATUS_COMPLETED: '已完成',
            self.STATUS_CANCELLED: '已取消',
            self.STATUS_DENIED: '已拒绝'
        }
        return status_names.get(self.status, self.status)

    def get_duration_minutes(self):
        if self.actual_end_time and self.actual_start_time:
            delta = self.actual_end_time - self.actual_start_time
            return int(delta.total_seconds() / 60)
        return 0

    def get_scheduled_duration_minutes(self):
        if self.end_time and self.start_time:
            delta = self.end_time - self.start_time
            return int(delta.total_seconds() / 60)
        return 0

    def start_use(self):
        if self.status == self.STATUS_CONFIRMED:
            self.status = self.STATUS_IN_USE
            self.actual_start_time = datetime.utcnow()
            return True
        return False

    def end_use(self):
        if self.status == self.STATUS_IN_USE:
            self.status = self.STATUS_COMPLETED
            self.actual_end_time = datetime.utcnow()
            return True
        return False

    def __repr__(self):
        return f'<Reservation Room:{self.room_id}, {self.start_time}>'


class UsageLog(db.Model):
    __tablename__ = 'usage_logs'
    id = db.Column(db.Integer, primary_key=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey('reservations.id'))
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    ACTION_CHECK_IN = 'check_in'
    ACTION_CHECK_OUT = 'check_out'
    ACTION_EXTEND = 'extend'
    ACTION_OTHER = 'other'
    
    action = db.Column(db.String(32), nullable=False)
    
    details = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def get_action_display(self):
        action_names = {
            self.ACTION_CHECK_IN: '签到',
            self.ACTION_CHECK_OUT: '签出',
            self.ACTION_EXTEND: '延期',
            self.ACTION_OTHER: '其他'
        }
        return action_names.get(self.action, self.action)

    def __repr__(self):
        return f'<UsageLog {self.action}, Reservation:{self.reservation_id}>'


class EquipmentUsage(db.Model):
    __tablename__ = 'equipment_usages'
    id = db.Column(db.Integer, primary_key=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey('reservations.id'))
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'))
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    start_time = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    end_time = db.Column(db.DateTime)
    duration_minutes = db.Column(db.Integer, default=0)
    
    STATUS_IN_USE = 'in_use'
    STATUS_COMPLETED = 'completed'
    
    status = db.Column(db.String(32), default=STATUS_IN_USE)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def get_status_display(self):
        status_names = {
            self.STATUS_IN_USE: '使用中',
            self.STATUS_COMPLETED: '已完成'
        }
        return status_names.get(self.status, self.status)

    def end_usage(self):
        if self.status == self.STATUS_IN_USE:
            self.status = self.STATUS_COMPLETED
            self.end_time = datetime.utcnow()
            if self.start_time and self.end_time:
                delta = self.end_time - self.start_time
                self.duration_minutes = int(delta.total_seconds() / 60)
            return True
        return False

    def __repr__(self):
        return f'<EquipmentUsage Equipment:{self.equipment_id}, Status:{self.status}>'


class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'))
    
    title = db.Column(db.String(256), nullable=False)
    content = db.Column(db.Text)
    
    TYPE_MEETING_REMINDER = 'meeting_reminder'
    TYPE_TOPIC_APPROVAL = 'topic_approval'
    TYPE_MINUTES_REVIEW = 'minutes_review'
    TYPE_TASK_ASSIGNED = 'task_assigned'
    TYPE_TASK_REMINDER = 'task_reminder'
    TYPE_BUDGET_APPROVAL = 'budget_approval'
    TYPE_OUTCOME_REVIEW = 'outcome_review'
    TYPE_RESERVATION = 'reservation'
    TYPE_SYSTEM = 'system'
    
    notification_type = db.Column(db.String(32), default=TYPE_SYSTEM)
    
    PRIORITY_URGENT = 'urgent'
    PRIORITY_HIGH = 'high'
    PRIORITY_MEDIUM = 'medium'
    PRIORITY_LOW = 'low'
    
    priority = db.Column(db.String(16), default=PRIORITY_MEDIUM)
    
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    
    is_email_sent = db.Column(db.Boolean, default=False)
    email_sent_at = db.Column(db.DateTime)
    
    related_type = db.Column(db.String(64))
    related_id = db.Column(db.Integer)
    
    link_url = db.Column(db.String(512))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def get_type_display(self):
        type_names = {
            self.TYPE_MEETING_REMINDER: '会议提醒',
            self.TYPE_TOPIC_APPROVAL: '议题审批',
            self.TYPE_MINUTES_REVIEW: '纪要确认',
            self.TYPE_TASK_ASSIGNED: '任务分配',
            self.TYPE_TASK_REMINDER: '任务提醒',
            self.TYPE_BUDGET_APPROVAL: '预算审批',
            self.TYPE_OUTCOME_REVIEW: '成果审核',
            self.TYPE_RESERVATION: '预约通知',
            self.TYPE_SYSTEM: '系统通知'
        }
        return type_names.get(self.notification_type, self.notification_type)

    def get_priority_display(self):
        priority_names = {
            self.PRIORITY_URGENT: '紧急',
            self.PRIORITY_HIGH: '高',
            self.PRIORITY_MEDIUM: '中',
            self.PRIORITY_LOW: '低'
        }
        return priority_names.get(self.priority, self.priority)

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = datetime.utcnow()
            return True
        return False

    def __repr__(self):
        return f'<Notification {self.title}>'
