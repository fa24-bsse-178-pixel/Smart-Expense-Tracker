import jwt
from datetime import datetime
from functools import wraps
from flask import Blueprint, request, jsonify, current_app
from flask_login import current_user
from app.models import db, User, Expense, Budget, Notification, AIInsight
from app.services.ai_service import AIService

api_bp = Blueprint('api', __name__)

def token_required(f):
    """
    Enterprise authentication middleware.
    Supports JWT Bearer token authorization for standard REST APIs
    AND defaults/falls back to active session authorization for local web AJAX.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        # 1. Fallback to active Flask-Login session if available (for AJAX Dashboard)
        if current_user.is_authenticated:
            return f(current_user, *args, **kwargs)

        # 2. Check Authorization Bearer Header (for REST API Clients)
        token = None
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            if auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]

        if not token:
            return jsonify({"error": "Unauthorized: Access token or session is missing."}), 401

        try:
            # Decode JWT
            payload = jwt.decode(token, current_app.config['JWT_SECRET_KEY'], algorithms=['HS256'])
            user = User.query.get(payload['sub'])
            if not user:
                return jsonify({"error": "Unauthorized: Registered user not found."}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Unauthorized: Signature expired. Please re-authenticate."}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Unauthorized: Invalid access token."}), 401

        return f(user, *args, **kwargs)
    return decorated


# ------------------ EXPENSES REST API ------------------
@api_bp.route('/expenses', methods=['GET'])
@token_required
def get_expenses_api(user):
    """Fetch list of user expenses with optional filters"""
    category = request.args.get('category')
    limit = request.args.get('limit', 50, type=int)

    query = Expense.query.filter_by(user_id=user.id)
    if category:
        query = query.filter_by(category=category)

    expenses = query.order_by(Expense.date.desc()).limit(limit).all()
    return jsonify([e.to_json() for e in expenses]), 200


@api_bp.route('/expenses', methods=['POST'])
@token_required
def create_expense_api(user):
    """Adds a new expense item via API JSON payload"""
    data = request.get_json() or {}
    title = data.get('title')
    amount_val = data.get('amount')
    category = data.get('category', 'Others')
    date_str = data.get('date')
    notes = data.get('notes', '')

    if not title or amount_val is None:
        return jsonify({"error": "Missing required properties: 'title' and 'amount'."}), 400

    try:
        amount = float(amount_val)
        if amount <= 0:
            raise ValueError
    except ValueError:
        return jsonify({"error": "Property 'amount' must be a valid positive decimal."}), 400

    try:
        date_obj = datetime.strptime(date_str, '%Y-%m-%d') if date_str else datetime.utcnow()
    except ValueError:
        date_obj = datetime.utcnow()

    # Deduct user balance
    user.balance = max(user.balance - amount, 0.0)

    # Instantiate
    expense = Expense(
        user_id=user.id,
        title=title,
        amount=amount,
        category=category,
        date=date_obj,
        notes=notes
    )
    
    # Increment Budget counters if set
    budget = Budget.query.filter_by(user_id=user.id, category=category, month=date_obj.month, year=date_obj.year).first()
    if budget:
        budget.current_spent += amount

    db.session.add(expense)
    db.session.commit()
    
    # Refresh AI Insights
    AIService.generate_monthly_insights(user.id)

    return jsonify({"message": "Expense created successfully.", "expense": expense.to_json()}), 201


@api_bp.route('/expenses/<int:expense_id>', methods=['DELETE'])
@token_required
def delete_expense_api(user, expense_id):
    """Deletes an individual expense item via API"""
    expense = Expense.query.filter_by(id=expense_id, user_id=user.id).first()
    if not expense:
        return jsonify({"error": "Transaction not found."}), 404

    # Revert user balance
    user.balance += expense.amount

    # Recalculate budgets spent
    budget = Budget.query.filter_by(user_id=user.id, category=expense.category, month=expense.date.month, year=expense.date.year).first()
    if budget:
        budget.current_spent = max(budget.current_spent - expense.amount, 0.0)

    db.session.delete(expense)
    db.session.commit()

    # Refresh AI
    AIService.generate_monthly_insights(user.id)

    return jsonify({"message": "Expense deleted successfully."}), 200


# ------------------ BUDGETS REST API ------------------
@api_bp.route('/budgets', methods=['GET'])
@token_required
def get_budgets_api(user):
    """Fetch active monthly budget limits"""
    now = datetime.utcnow()
    budgets = Budget.query.filter_by(user_id=user.id, month=now.month, year=now.year).all()
    return jsonify([b.to_json() for b in budgets]), 200


@api_bp.route('/budgets', methods=['POST'])
@token_required
def set_budget_api(user):
    """Upsert new budget threshold limits"""
    data = request.get_json() or {}
    category = data.get('category')
    limit_val = data.get('limit_amount')
    now = datetime.utcnow()

    if not category or limit_val is None:
        return jsonify({"error": "Missing required properties: 'category' and 'limit_amount'."}), 400

    try:
        limit_amount = float(limit_val)
        if limit_amount <= 0:
            raise ValueError
    except ValueError:
        return jsonify({"error": "Budget limit must be a positive decimal."}), 400

    budget = Budget.query.filter_by(user_id=user.id, category=category, month=now.month, year=now.year).first()
    if budget:
        budget.limit_amount = limit_amount
    else:
        # Calculate how much spent already this month
        spent = db.session.query(db.func.sum(Expense.amount)).filter(
            Expense.user_id == user.id,
            Expense.category == category,
            db.extract('month', Expense.date) == now.month,
            db.extract('year', Expense.date) == now.year
        ).scalar() or 0.0
        
        budget = Budget(
            user_id=user.id,
            category=category,
            limit_amount=limit_amount,
            current_spent=spent,
            month=now.month,
            year=now.year
        )
        db.session.add(budget)

    db.session.commit()
    return jsonify({"message": "Budget set successfully.", "budget": budget.to_json()}), 200


# ------------------ CHARTS & ANALYTICS APIs ------------------
@api_bp.route('/analytics/category-distribution', methods=['GET'])
@token_required
def get_category_distribution_api(user):
    """Returns total aggregates spent on categories in the current month"""
    now = datetime.utcnow()
    results = db.session.query(
        Expense.category,
        db.func.sum(Expense.amount)
    ).filter(
        Expense.user_id == user.id,
        db.extract('month', Expense.date) == now.month,
        db.extract('year', Expense.date) == now.year
    ).group_by(Expense.category).all()

    labels = [r[0] for r in results]
    values = [float(r[1]) for r in results]

    return jsonify({"labels": labels, "values": values}), 200


@api_bp.route('/analytics/monthly-trend', methods=['GET'])
@token_required
def get_monthly_trend_api(user):
    """Returns dynamic spending trends across the last 6 months"""
    now = datetime.utcnow()
    labels = []
    values = []

    for i in range(5, -1, -1):
        target_month = now.month - i
        target_year = now.year
        if target_month <= 0:
            target_month += 12
            target_year -= 1

        month_label = datetime(target_year, target_month, 1).strftime('%b %Y')
        month_sum = db.session.query(db.func.sum(Expense.amount)).filter(
            Expense.user_id == user.id,
            db.extract('month', Expense.date) == target_month,
            db.extract('year', Expense.date) == target_year
        ).scalar() or 0.0

        labels.append(month_label)
        values.append(float(month_sum))

    return jsonify({"labels": labels, "values": values}), 200


@api_bp.route('/analytics/budget-adherence', methods=['GET'])
@token_required
def get_budget_adherence_api(user):
    """Returns limits vs actual spent per budget category for visual bar comparison charts"""
    now = datetime.utcnow()
    budgets = Budget.query.filter_by(user_id=user.id, month=now.month, year=now.year).all()

    categories = [b.category for b in budgets]
    limits = [b.limit_amount for b in budgets]
    spent = [b.current_spent for b in budgets]

    return jsonify({
        "categories": categories,
        "limits": limits,
        "spent": spent
    }), 200


# ------------------ NOTIFICATIONS API ------------------
@api_bp.route('/notifications', methods=['GET'])
@token_required
def get_notifications_api(user):
    """Returns unread alerts notifications log"""
    unread = Notification.query.filter_by(user_id=user.id, is_read=False).order_by(Notification.created_at.desc()).all()
    return jsonify([n.to_json() for n in unread]), 200


@api_bp.route('/notifications/read-all', methods=['POST'])
@token_required
def read_all_notifications_api(user):
    """Marks all unread user notifications as read"""
    Notification.query.filter_by(user_id=user.id, is_read=False).update({Notification.is_read: True})
    db.session.commit()
    return jsonify({"message": "All notifications marked as read."}), 200


# ------------------ AI INSIGHTS API ------------------
@api_bp.route('/ai-insights', methods=['GET'])
@token_required
def get_ai_insights_api(user):
    """Fetches AI recommendations list"""
    insights = AIInsight.query.filter_by(user_id=user.id).order_by(AIInsight.created_at.desc()).limit(10).all()
    return jsonify([ins.to_json() for ins in insights]), 200


# ------------------ USER SETTINGS API ------------------
@api_bp.route('/user/profile', methods=['GET', 'PUT'])
@token_required
def get_user_profile_api(user):
    """Fetches and updates user configurations details"""
    if request.method == 'GET':
        return jsonify(user.to_json()), 200

    data = request.get_json() or {}
    username = data.get('username')
    email = data.get('email')
    notifications = data.get('notifications_enabled')

    if username:
        user.username = username
    if email:
        user.email = email
    if notifications is not None:
        user.notifications_enabled = bool(notifications)

    db.session.commit()
    return jsonify({"message": "Profile updated successfully.", "user": user.to_json()}), 200
