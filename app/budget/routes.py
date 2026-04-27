from flask import jsonify, request
from flask_login import login_required, current_user
from app.budget import budget
from app import db
from app.models import Meeting, Budget, Expense
from app.services.budget_service import BudgetService
from datetime import datetime


@budget.route('/meeting/<int:meeting_id>', methods=['GET'])
@login_required
def get_meeting_budget(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not meeting.budget:
        return jsonify({'budget': None, 'message': 'No budget found for this meeting'})
    
    summary = BudgetService.get_budget_summary(meeting.budget)
    
    return jsonify({
        'budget': {
            'id': meeting.budget.id,
            'meeting_id': meeting.id,
            'status': meeting.budget.get_status_display(),
            'status_code': meeting.budget.status,
            'created_at': str(meeting.budget.created_at),
            'updated_at': str(meeting.budget.updated_at)
        },
        'summary': summary
    })


@budget.route('/meeting/<int:meeting_id>', methods=['POST'])
@login_required
def create_meeting_budget(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not current_user.can('manage_budget'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    budget, message = BudgetService.create_budget(meeting, data)
    
    if not budget:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'budget': {
            'id': budget.id,
            'total_budget': budget.total_budget
        }
    }), 201


@budget.route('/meeting/<int:meeting_id>', methods=['PUT'])
@login_required
def update_meeting_budget(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not meeting.budget:
        return jsonify({'error': 'No budget found'}), 404
    
    if not current_user.can('manage_budget'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    
    budget, message = BudgetService.update_budget(meeting.budget, data)
    
    if not budget:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'budget': {
            'id': budget.id,
            'total_budget': budget.total_budget
        }
    })


@budget.route('/meeting/<int:meeting_id>/approve', methods=['POST'])
@login_required
def approve_budget(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not meeting.budget:
        return jsonify({'error': 'No budget found'}), 404
    
    if not current_user.can('manage_budget'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = BudgetService.approve_budget(meeting.budget)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@budget.route('/meeting/<int:meeting_id>/freeze', methods=['POST'])
@login_required
def freeze_budget(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not current_user.can('manage_budget'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = BudgetService.freeze_meeting_budget(meeting)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@budget.route('/meeting/<int:meeting_id>/freeze-category', methods=['POST'])
@login_required
def freeze_category_budget(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not meeting.budget:
        return jsonify({'error': 'No budget found'}), 404
    
    if not current_user.can('manage_budget'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    category = data.get('category')
    amount = data.get('amount', 0)
    
    if category not in ['venue', 'reception', 'equipment', 'other']:
        return jsonify({'error': 'Invalid category'}), 400
    
    success, message = BudgetService.freeze_category_budget(meeting.budget, category, amount)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@budget.route('/meeting/<int:meeting_id>/expenses', methods=['GET'])
@login_required
def list_expenses(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    status = request.args.get('status')
    expenses = BudgetService.get_meeting_expenses(meeting, status)
    
    return jsonify({
        'expenses': [
            {
                'id': e.id,
                'title': e.title,
                'description': e.description,
                'amount': e.amount,
                'category': e.get_category_display(),
                'category_code': e.category,
                'status': e.get_status_display(),
                'status_code': e.status,
                'invoice_number': e.invoice_number,
                'applicant': e.applicant.name if e.applicant else None,
                'reviewer': e.reviewer.name if e.reviewer else None,
                'review_comments': e.review_comments,
                'created_at': str(e.created_at)
            } for e in expenses
        ]
    })


@budget.route('/meeting/<int:meeting_id>/expenses', methods=['POST'])
@login_required
def create_expense(meeting_id):
    meeting = Meeting.query.get_or_404(meeting_id)
    
    if not meeting.budget:
        return jsonify({'error': 'No budget found for this meeting'}), 400
    
    data = request.get_json()
    
    category = data.get('category')
    amount = data.get('amount', 0)
    
    if category not in ['venue', 'reception', 'equipment', 'other']:
        return jsonify({'error': 'Invalid category'}), 400
    
    available = meeting.budget.get_available_by_category(category)
    if amount > available:
        return jsonify({
            'error': f'预算超支，{BudgetService._get_category_name(category)}可用金额: {available}'
        }), 400
    
    expense, message = BudgetService.create_expense(meeting.budget, data, current_user)
    
    if not expense:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'expense': {
            'id': expense.id,
            'title': expense.title,
            'amount': expense.amount,
            'status': expense.get_status_display()
        }
    }), 201


@budget.route('/expenses/<int:expense_id>', methods=['GET'])
@login_required
def get_expense(expense_id):
    expense = Expense.query.get_or_404(expense_id)
    
    return jsonify({
        'expense': {
            'id': expense.id,
            'budget_id': expense.budget_id,
            'title': expense.title,
            'description': expense.description,
            'amount': expense.amount,
            'category': expense.get_category_display(),
            'category_code': expense.category,
            'status': expense.get_status_display(),
            'status_code': expense.status,
            'invoice_number': expense.invoice_number,
            'receipt_path': expense.receipt_path,
            'applicant': expense.applicant.name if expense.applicant else None,
            'reviewer': expense.reviewer.name if expense.reviewer else None,
            'review_comments': expense.review_comments,
            'created_at': str(expense.created_at),
            'updated_at': str(expense.updated_at)
        }
    })


@budget.route('/expenses/<int:expense_id>/review', methods=['POST'])
@login_required
def review_expense(expense_id):
    expense = Expense.query.get_or_404(expense_id)
    
    if not current_user.can('manage_budget'):
        return jsonify({'error': 'Permission denied'}), 403
    
    data = request.get_json()
    action = data.get('action')
    comments = data.get('comments', '')
    
    if action not in ['approve', 'reject']:
        return jsonify({'error': 'Invalid action'}), 400
    
    success, message = BudgetService.review_expense(expense, action, comments, current_user)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@budget.route('/expenses/<int:expense_id>/pay', methods=['POST'])
@login_required
def pay_expense(expense_id):
    expense = Expense.query.get_or_404(expense_id)
    
    if not current_user.can('manage_budget'):
        return jsonify({'error': 'Permission denied'}), 403
    
    success, message = BudgetService.pay_expense(expense)
    
    return jsonify({'message': message}) if success else jsonify({'error': message}), 400


@budget.route('/check-available', methods=['POST'])
@login_required
def check_available():
    data = request.get_json()
    meeting_id = data.get('meeting_id')
    category = data.get('category')
    amount = data.get('amount', 0)
    
    meeting = Meeting.query.get(meeting_id)
    if not meeting or not meeting.budget:
        return jsonify({'error': 'Meeting or budget not found'}), 404
    
    available = meeting.budget.get_available_by_category(category)
    is_available = amount <= available
    
    return jsonify({
        'available': is_available,
        'available_amount': available,
        'requested_amount': amount
    })
