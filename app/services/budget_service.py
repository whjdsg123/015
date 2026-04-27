from datetime import datetime
from app import db
from app.models import Budget, Expense, Meeting


class BudgetService:
    @staticmethod
    def create_budget(meeting, data):
        if meeting.budget:
            return meeting.budget, '该会议已有预算'
        
        budget = Budget(
            meeting_id=meeting.id,
            venue_budget=data.get('venue_budget', 0),
            reception_budget=data.get('reception_budget', 0),
            equipment_budget=data.get('equipment_budget', 0),
            other_budget=data.get('other_budget', 0)
        )
        
        budget.total_budget = (
            budget.venue_budget + budget.reception_budget +
            budget.equipment_budget + budget.other_budget
        )
        budget.remaining_budget = budget.total_budget
        
        db.session.add(budget)
        db.session.commit()
        
        return budget, '预算创建成功'

    @staticmethod
    def update_budget(budget, data):
        if budget.status != Budget.STATUS_DRAFT:
            return None, '预算已审批，无法修改'
        
        budget.venue_budget = data.get('venue_budget', budget.venue_budget)
        budget.reception_budget = data.get('reception_budget', budget.reception_budget)
        budget.equipment_budget = data.get('equipment_budget', budget.equipment_budget)
        budget.other_budget = data.get('other_budget', budget.other_budget)
        
        budget._update_total()
        db.session.commit()
        
        return budget, '预算更新成功'

    @staticmethod
    def approve_budget(budget):
        if budget.status == Budget.STATUS_DRAFT:
            budget.status = Budget.STATUS_APPROVED
            db.session.commit()
            return True, '预算已审批'
        return False, f'当前状态不允许审批: {budget.get_status_display()}'

    @staticmethod
    def freeze_meeting_budget(meeting):
        budget = meeting.budget
        if not budget:
            return False, '该会议没有预算'
        
        if budget.status != Budget.STATUS_APPROVED:
            return False, '预算未审批，无法冻结'
        
        budget.status = Budget.STATUS_FROZEN
        db.session.commit()
        
        return True, '预算已冻结'

    @staticmethod
    def freeze_category_budget(budget, category, amount):
        if budget.status not in [Budget.STATUS_APPROVED, Budget.STATUS_FROZEN]:
            return False, '预算状态不允许冻结'
        
        return budget.freeze_budget(category, amount)

    @staticmethod
    def create_expense(budget, data, applicant):
        category = data.get('category')
        amount = data.get('amount', 0)
        
        available = budget.get_available_by_category(category)
        if amount > available:
            return None, f'预算不足，{BudgetService._get_category_name(category)}可用金额: {available}'
        
        expense = Expense(
            budget_id=budget.id,
            title=data.get('title'),
            description=data.get('description'),
            amount=amount,
            category=category,
            invoice_number=data.get('invoice_number'),
            applicant_id=applicant.id,
            status=Expense.STATUS_PENDING
        )
        
        db.session.add(expense)
        db.session.commit()
        
        return expense, '报销申请已提交'

    @staticmethod
    def review_expense(expense, action, comments, reviewer):
        if expense.status != Expense.STATUS_PENDING:
            return False, '当前状态不允许审批'
        
        if action == 'approve':
            expense.status = Expense.STATUS_APPROVED
            
            success, message = expense.budget.use_budget(expense.category, expense.amount)
            if not success:
                expense.status = Expense.STATUS_PENDING
                return False, message
        elif action == 'reject':
            expense.status = Expense.STATUS_REJECTED
        else:
            return False, '无效的操作'
        
        expense.reviewer_id = reviewer.id
        expense.reviewed_at = datetime.utcnow()
        expense.review_comments = comments
        
        db.session.commit()
        return True, f'报销已{expense.get_status_display()}'

    @staticmethod
    def pay_expense(expense):
        if expense.status != Expense.STATUS_APPROVED:
            return False, '只有已审批的报销可以支付'
        
        expense.status = Expense.STATUS_PAID
        db.session.commit()
        
        return True, '报销已支付'

    @staticmethod
    def get_budget_summary(budget):
        return {
            'total': budget.total_budget,
            'used': budget.used_budget,
            'remaining': budget.remaining_budget,
            'frozen': {
                'venue': budget.venue_frozen,
                'reception': budget.reception_frozen,
                'equipment': budget.equipment_frozen,
                'other': budget.other_frozen
            },
            'by_category': {
                'venue': {
                    'budget': budget.venue_budget,
                    'used': budget.venue_used,
                    'frozen': budget.venue_frozen,
                    'available': budget.venue_budget - budget.venue_used - budget.venue_frozen
                },
                'reception': {
                    'budget': budget.reception_budget,
                    'used': budget.reception_used,
                    'frozen': budget.reception_frozen,
                    'available': budget.reception_budget - budget.reception_used - budget.reception_frozen
                },
                'equipment': {
                    'budget': budget.equipment_budget,
                    'used': budget.equipment_used,
                    'frozen': budget.equipment_frozen,
                    'available': budget.equipment_budget - budget.equipment_used - budget.equipment_frozen
                },
                'other': {
                    'budget': budget.other_budget,
                    'used': budget.other_used,
                    'frozen': budget.other_frozen,
                    'available': budget.other_budget - budget.other_used - budget.other_frozen
                }
            }
        }

    @staticmethod
    def check_budget_available(budget, category, amount):
        available = budget.get_available_by_category(category)
        return amount <= available, available

    @staticmethod
    def _get_category_name(category):
        names = {
            'venue': '场地',
            'reception': '接待',
            'equipment': '设备',
            'other': '其他'
        }
        return names.get(category, '未知')

    @staticmethod
    def get_meeting_expenses(meeting, status=None):
        budget = meeting.budget
        if not budget:
            return []
        
        query = Expense.query.filter_by(budget_id=budget.id)
        if status:
            query = query.filter_by(status=status)
        
        return query.order_by(Expense.created_at.desc()).all()
