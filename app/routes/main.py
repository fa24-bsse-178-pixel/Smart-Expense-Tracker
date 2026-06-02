import os
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, send_file, Response
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.models import db, User, Expense, Budget, Notification, AIInsight, Report
from app.services.ai_service import AIService
from app.services.report_service import ReportService

main_bp = Blueprint('main', __name__)

def allowed_file(filename):
    """Verifies image file uploads extensions"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']


@main_bp.route('/')
def index():
    """Application root portal"""
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('auth.login'))


@main_bp.route('/dashboard')
@login_required
def dashboard():
    """Main responsive visual data dashboard"""
    now = datetime.utcnow()
    
    # 1. Trigger fresh AI calculations
    AIService.generate_monthly_insights(current_user.id)
    
    # 2. Get financial aggregates for the current month
    expenses = Expense.query.filter(
        Expense.user_id == current_user.id,
        db.extract('month', Expense.date) == now.month,
        db.extract('year', Expense.date) == now.year
    ).all()
    
    total_spent = sum(e.amount for e in expenses)
    
    # 3. Fetch budgets list
    active_budgets = Budget.query.filter_by(
        user_id=current_user.id, month=now.month, year=now.year
    ).all()
    
    total_budget_limit = sum(b.limit_amount for b in active_budgets)
    budget_remaining = max(total_budget_limit - total_spent, 0)
    
    # 4. Fetch recent transactions
    recent_expenses = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.date.desc()).limit(5).all()
    
    # 5. Fetch recent AI Insights
    top_insights = AIInsight.query.filter_by(user_id=current_user.id).order_by(AIInsight.created_at.desc()).limit(4).all()
    
    # 6. Calculate Financial Health Score
    health_score = current_user.get_financial_health_score()

    return render_template(
        'dashboard.html',
        total_spent=total_spent,
        budget_remaining=budget_remaining,
        total_budget_limit=total_budget_limit,
        recent_expenses=recent_expenses,
        top_insights=top_insights,
        health_score=health_score,
        active_budgets=active_budgets
    )


@main_bp.route('/expenses', methods=['GET', 'POST'])
@login_required
def expenses():
    """Expense manager with CRUD capabilities, sorting, paging, & filters"""
    now = datetime.utcnow()

    # Form Submission - Add new expense
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        amount_str = request.form.get('amount', '0.0')
        category = request.form.get('category', 'Others')
        date_str = request.form.get('date', '')
        notes = request.form.get('notes', '').strip()
        is_recurring = True if request.form.get('is_recurring') == 'on' else False
        recurring_period = request.form.get('recurring_period', '')

        if not title or not amount_str:
            flash("Expense description and cost amount are required.", "danger")
            return redirect(url_for('main.expenses'))

        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError
        except ValueError:
            flash("Please enter a valid positive decimal cost value.", "danger")
            return redirect(url_for('main.expenses'))

        # Date parsing
        try:
            expense_date = datetime.strptime(date_str, '%Y-%m-%d') if date_str else datetime.utcnow()
        except ValueError:
            expense_date = datetime.utcnow()

        # Handle Receipt Upload
        receipt_path = None
        if 'receipt' in request.files:
            file = request.files['receipt']
            if file and file.filename != '':
                if allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    # Unique filename prefixing to prevent conflicts
                    unique_name = f"receipt_{current_user.id}_{int(datetime.utcnow().timestamp())}_{filename}"
                    save_path = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_name)
                    file.save(save_path)
                    receipt_path = f"/static/uploads/{unique_name}"
                else:
                    flash("File upload extension not allowed. Please use standard images or PDF.", "warning")

        # Create expense
        new_expense = Expense(
            user_id=current_user.id,
            title=title,
            amount=amount,
            category=category,
            date=expense_date,
            notes=notes,
            receipt_path=receipt_path,
            is_recurring=is_recurring,
            recurring_period=recurring_period if is_recurring else None
        )
        
        # Deduct or adjust running balance
        current_user.balance = max(current_user.balance - amount, 0.0)

        # Update budget spent counter automatically
        budget = Budget.query.filter_by(
            user_id=current_user.id, category=category, month=expense_date.month, year=expense_date.year
        ).first()
        if budget:
            budget.current_spent += amount
            # Budget trigger alerts (Real-Time notification generation)
            pct = (budget.current_spent / budget.limit_amount) * 100
            if pct >= 100:
                note_msg = f"Alert: You have fully exceeded your budget limit of ${budget.limit_amount:.2f} for '{category}'!"
                if not Notification.query.filter_by(user_id=current_user.id, message=note_msg).first():
                    db.session.add(Notification(user_id=current_user.id, message=note_msg, type="alert"))
            elif pct >= 80:
                note_msg = f"Warning: You have reached {round(pct)}% of your monthly budget limit of ${budget.limit_amount:.2f} for '{category}'."
                if not Notification.query.filter_by(user_id=current_user.id, message=note_msg).first():
                    db.session.add(Notification(user_id=current_user.id, message=note_msg, type="alert"))

        db.session.add(new_expense)
        db.session.commit()
        
        # Trigger fresh AI logic on add
        AIService.generate_monthly_insights(current_user.id)
        
        flash("Transaction successfully added to ledger!", "success")
        return redirect(url_for('main.expenses'))

    # Advanced Filters parsing
    category_filter = request.args.get('category', '')
    month_filter = request.args.get('month', '')
    search_query = request.args.get('search', '')
    
    query = Expense.query.filter_by(user_id=current_user.id)
    
    if category_filter:
        query = query.filter_by(category=category_filter)
    if month_filter:
        try:
            # Expect YYYY-MM
            y, m = map(int, month_filter.split('-'))
            query = query.filter(db.extract('month', Expense.date) == m, db.extract('year', Expense.date) == y)
        except ValueError:
            pass
    if search_query:
        query = query.filter(Expense.title.ilike(f"%{search_query}%") | Expense.notes.ilike(f"%{search_query}%"))

    # Pagination setup
    page = request.args.get('page', 1, type=int)
    paginated_expenses = query.order_by(Expense.date.desc()).paginate(page=page, per_page=10, error_out=False)

    return render_template(
        'expenses.html',
        expenses=paginated_expenses.items,
        pagination=paginated_expenses,
        current_category=category_filter,
        current_month=month_filter,
        current_search=search_query
    )


@main_bp.route('/expenses/delete/<int:expense_id>', methods=['POST'])
@login_required
def delete_expense(expense_id):
    """Deletes an individual expense item"""
    expense = Expense.query.filter_by(id=expense_id, user_id=current_user.id).first_or_404()
    
    # Restore user balance
    current_user.balance += expense.amount
    
    # Decrement active budget spent counter
    budget = Budget.query.filter_by(
        user_id=current_user.id, category=expense.category, month=expense.date.month, year=expense.date.year
    ).first()
    if budget:
        budget.current_spent = max(budget.current_spent - expense.amount, 0.0)

    db.session.delete(expense)
    db.session.commit()
    
    # Recalculate AI insights
    AIService.generate_monthly_insights(current_user.id)
    
    flash("Transaction deleted successfully.", "info")
    return redirect(url_for('main.expenses'))


@main_bp.route('/budgets', methods=['GET', 'POST'])
@login_required
def budgets():
    """Sets budgets categories limit rules"""
    now = datetime.utcnow()
    
    if request.method == 'POST':
        category = request.form.get('category', '').strip()
        limit_str = request.form.get('limit_amount', '0.0')
        
        if not category or not limit_str:
            flash("Both category and budget limit are required properties.", "danger")
            return redirect(url_for('main.budgets'))
            
        try:
            limit_amount = float(limit_str)
            if limit_amount <= 0:
                raise ValueError
        except ValueError:
            flash("Budget cap limit must be a positive number.", "danger")
            return redirect(url_for('main.budgets'))

        # Upsert budget rule
        budget = Budget.query.filter_by(
            user_id=current_user.id, category=category, month=now.month, year=now.year
        ).first()
        
        if budget:
            budget.limit_amount = limit_amount
        else:
            # Calculate how much spent already this month
            spent = db.session.query(db.func.sum(Expense.amount)).filter(
                Expense.user_id == current_user.id,
                Expense.category == category,
                db.extract('month', Expense.date) == now.month,
                db.extract('year', Expense.date) == now.year
            ).scalar() or 0.0
            budget = Budget(
                user_id=current_user.id,
                category=category,
                limit_amount=limit_amount,
                current_spent=spent,
                month=now.month,
                year=now.year
            )
            db.session.add(budget)

        db.session.commit()
        flash(f"Successfully configured budget cap for category: {category}!", "success")
        return redirect(url_for('main.budgets'))

    # Load categories limits
    active_budgets = Budget.query.filter_by(
        user_id=current_user.id, month=now.month, year=now.year
    ).all()

    return render_template('budgets.html', budgets=active_budgets)


@main_bp.route('/reports', methods=['GET', 'POST'])
@login_required
def reports():
    """Analytical downloads and reports dashboard"""
    now = datetime.utcnow()
    
    selected_month = request.args.get('month', f"{now.year}-{now.month:02d}")
    try:
        y, m = map(int, selected_month.split('-'))
    except ValueError:
        y, m = now.year, now.month

    expenses = Expense.query.filter(
        Expense.user_id == current_user.id,
        db.extract('month', Expense.date) == m,
        db.extract('year', Expense.date) == y
    ).all()

    total_spent = sum(e.amount for e in expenses)

    return render_template(
        'reports.html',
        expenses=expenses,
        total_spent=total_spent,
        selected_month=selected_month
    )


@main_bp.route('/reports/export/csv')
@login_required
def export_csv():
    """Generates and downloads transaction ledger as CSV format"""
    now = datetime.utcnow()
    selected_month = request.args.get('month', f"{now.year}-{now.month:02d}")
    try:
        y, m = map(int, selected_month.split('-'))
    except ValueError:
        y, m = now.year, now.month

    csv_data = ReportService.generate_csv(current_user.id, m, y)
    
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-disposition": f"attachment; filename=ExpenseReport_{y}_{m}.csv"}
    )


@main_bp.route('/reports/export/pdf')
@login_required
def export_pdf():
    """Generates and downloads premium PDF financial summaries"""
    now = datetime.utcnow()
    selected_month = request.args.get('month', f"{now.year}-{now.month:02d}")
    try:
        y, m = map(int, selected_month.split('-'))
    except ValueError:
        y, m = now.year, now.month

    pdf_data = ReportService.generate_pdf(current_user.id, m, y)
    
    return Response(
        pdf_data,
        mimetype="application/pdf",
        headers={"Content-disposition": f"attachment; filename=AI_FinancialReport_{y}_{m}.pdf"}
    )


@main_bp.route('/ai-insights')
@login_required
def ai_insights():
    """Deep AI visual metrics display"""
    # Trigger generation
    AIService.generate_monthly_insights(current_user.id)
    
    insights = AIInsight.query.filter_by(user_id=current_user.id).order_by(AIInsight.created_at.desc()).all()
    health_score = current_user.get_financial_health_score()

    # Get recent MoM category distribution shifts
    now = datetime.utcnow()
    current_month = now.month
    current_year = now.year
    prev_month = current_month - 1 if current_month > 1 else 12
    prev_year = current_year if current_month > 1 else current_year - 1

    mo_current_total = db.session.query(db.func.sum(Expense.amount)).filter(
        Expense.user_id == current_user.id,
        db.extract('month', Expense.date) == current_month,
        db.extract('year', Expense.date) == current_year
    ).scalar() or 0.0

    mo_prev_total = db.session.query(db.func.sum(Expense.amount)).filter(
        Expense.user_id == current_user.id,
        db.extract('month', Expense.date) == prev_month,
        db.extract('year', Expense.date) == prev_year
    ).scalar() or 0.0

    return render_template(
        'ai_insights.html',
        insights=insights,
        health_score=health_score,
        mo_current_total=mo_current_total,
        mo_prev_total=mo_prev_total
    )


@main_bp.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    """Allows user configurations adjustments"""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        balance_str = request.form.get('balance', '1000.0')
        notifications_enabled = True if request.form.get('notifications_enabled') == 'on' else False

        # Password Reset subforms
        old_password = request.form.get('old_password', '')
        new_password = request.form.get('new_password', '')

        if not username or not email:
            flash("Username and Email are required configuration parameters.", "danger")
            return redirect(url_for('main.settings'))

        # Verify duplicate usernames/emails
        ex_user = User.query.filter(User.username == username, User.id != current_user.id).first()
        if ex_user:
            flash("Username is already taken by another user.", "danger")
            return redirect(url_for('main.settings'))
            
        ex_email = User.query.filter(User.email == email, User.id != current_user.id).first()
        if ex_email:
            flash("Email is already registered under another account.", "danger")
            return redirect(url_for('main.settings'))

        current_user.username = username
        current_user.email = email
        current_user.notifications_enabled = notifications_enabled

        try:
            current_user.balance = float(balance_str)
        except ValueError:
            pass

        # Handle Password Changes
        if old_password and new_password:
            if current_user.check_password(old_password):
                current_user.set_password(new_password)
                flash("Password updated successfully!", "success")
            else:
                flash("Incorrect original password verification details.", "danger")

        db.session.commit()
        flash("System settings saved successfully!", "success")
        return redirect(url_for('main.settings'))

    return render_template('settings.html')


@main_bp.route('/admin')
@login_required
def admin_dashboard():
    """Enterprise administrative portal console view"""
    if current_user.role != 'admin':
        flash("Access Denied: Administrative credentials required.", "danger")
        return redirect(url_for('main.dashboard'))

    # Collect administrative aggregates
    total_users = User.query.count()
    total_expenses = Expense.query.count()
    total_transactions_amt = db.session.query(db.func.sum(Expense.amount)).scalar() or 0.0
    
    users = User.query.order_by(User.created_at.desc()).all()
    
    # Audit log mock
    from datetime import timedelta
    audit_logs = [
        {"timestamp": datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S'), "action": "Admin session validated", "user": current_user.username},
        {"timestamp": (datetime.utcnow() - timedelta(minutes=15)).strftime('%Y-%m-%d %H:%M:%S'), "action": "Automated budget check completed", "user": "System AI"},
    ]

    return render_template(
        'admin.html',
        total_users=total_users,
        total_expenses=total_expenses,
        total_transactions_amt=total_transactions_amt,
        users=users,
        audit_logs=audit_logs
    )


@main_bp.route('/admin/users/role/<int:user_id>', methods=['POST'])
@login_required
def toggle_user_role(user_id):
    """Allows admins to toggle role rights"""
    if current_user.role != 'admin':
        return {"error": "Unauthorized"}, 403
        
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot edit or demote your own user role.", "warning")
        return redirect(url_for('main.admin_dashboard'))

    user.role = 'admin' if user.role == 'user' else 'user'
    db.session.commit()
    flash(f"Updated {user.username}'s access role levels.", "info")
    return redirect(url_for('main.admin_dashboard'))


