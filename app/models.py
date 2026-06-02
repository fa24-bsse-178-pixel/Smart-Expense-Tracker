from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy

# Initialize db instance here to avoid circular imports.
# It will be bound to the Flask application in app/__init__.py.
db = SQLAlchemy()

class User(db.Model, UserMixin):
    """User Model representing application clients & admins"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='user') # 'user' or 'admin'
    balance = db.Column(db.Float, nullable=False, default=1000.0) # Running account balance
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    notifications_enabled = db.Column(db.Boolean, default=True)

    # Relationships
    expenses = db.relationship('Expense', backref='user', lazy='dynamic', cascade="all, delete-orphan")
    budgets = db.relationship('Budget', backref='user', lazy='dynamic', cascade="all, delete-orphan")
    notifications = db.relationship('Notification', backref='user', lazy='dynamic', cascade="all, delete-orphan")
    reports = db.relationship('Report', backref='user', lazy='dynamic', cascade="all, delete-orphan")
    ai_insights = db.relationship('AIInsight', backref='user', lazy='dynamic', cascade="all, delete-orphan")

    def set_password(self, password):
        """Hashes password securely"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verifies hashed password"""
        return check_password_hash(self.password_hash, password)

    def get_financial_health_score(self):
        """Calculates and returns a fresh score from AI services or default fallback"""
        # Calculate dynamic health score based on metrics
        # Default starting point: 75/100
        score = 75
        now = datetime.utcnow()
        
        # 1. Budget Adherence Check
        active_budgets = self.budgets.filter_by(month=now.month, year=now.year).all()
        if active_budgets:
            overspent_count = sum(1 for b in active_budgets if b.current_spent > b.limit_amount)
            score -= overspent_count * 10 # Deduct 10 points for each overspent budget
            
        # 2. Saving Ratio Check
        monthly_expense = sum(e.amount for e in self.expenses.filter(
            db.extract('month', Expense.date) == now.month,
            db.extract('year', Expense.date) == now.year
        ).all())
        
        income_estimate = max(self.balance + monthly_expense, 1000.0) # Simple estimate of base income
        savings_ratio = (income_estimate - monthly_expense) / income_estimate if income_estimate > 0 else 0
        
        if savings_ratio >= 0.3:
            score += 15 # Positive boost for saving more than 30%
        elif savings_ratio < 0.1:
            score -= 10 # Negative deduction for saving less than 10%
            
        # Bound score between 0 and 100
        return max(min(score, 100), 10)

    def to_json(self):
        """Serialize user data for API"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'balance': self.balance,
            'created_at': self.created_at.isoformat(),
            'notifications_enabled': self.notifications_enabled,
            'financial_score': self.get_financial_health_score()
        }


class Expense(db.Model):
    """Expense Model for individual money expenditures"""
    __tablename__ = 'expenses'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    title = db.Column(db.String(128), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(64), nullable=False, index=True) # e.g. Food, Bills, etc.
    date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    notes = db.Column(db.Text, nullable=True)
    receipt_path = db.Column(db.String(256), nullable=True)
    is_recurring = db.Column(db.Boolean, default=False)
    recurring_period = db.Column(db.String(30), nullable=True) # e.g. 'weekly', 'monthly', 'yearly'

    def to_json(self):
        """Serialize expense object for REST API"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'amount': self.amount,
            'category': self.category,
            'date': self.date.strftime('%Y-%m-%d'),
            'notes': self.notes,
            'receipt_path': self.receipt_path,
            'is_recurring': self.is_recurring,
            'recurring_period': self.recurring_period
        }


class Budget(db.Model):
    """Budget Model for capping category or global spending per month"""
    __tablename__ = 'budgets'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    category = db.Column(db.String(64), nullable=False) # e.g. Food, Bills, or 'Total'
    limit_amount = db.Column(db.Float, nullable=False)
    current_spent = db.Column(db.Float, nullable=False, default=0.0)
    month = db.Column(db.Integer, nullable=False, default=lambda: datetime.utcnow().month)
    year = db.Column(db.Integer, nullable=False, default=lambda: datetime.utcnow().year)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'category', 'month', 'year', name='_user_category_month_year_budget_uc'),
    )

    def to_json(self):
        """Serialize budget object for REST API"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'category': self.category,
            'limit_amount': self.limit_amount,
            'current_spent': self.current_spent,
            'month': self.month,
            'year': self.year,
            'percent_used': round((self.current_spent / self.limit_amount) * 100, 2) if self.limit_amount > 0 else 0
        }


class Notification(db.Model):
    """Notification Model for real-time alerts or budget warnings"""
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    message = db.Column(db.String(256), nullable=False)
    type = db.Column(db.String(32), nullable=False, default='alert') # 'alert', 'reminder', 'system'
    is_read = db.Column(db.Boolean, default=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_json(self):
        """Serialize notification object for REST API"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'message': self.message,
            'type': self.type,
            'is_read': self.is_read,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }


class AIInsight(db.Model):
    """AIInsight Model storing rule-based financial advice, overspending alerts, anomalies"""
    __tablename__ = 'ai_insights'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    insight_text = db.Column(db.String(512), nullable=False)
    score_effect = db.Column(db.Integer, nullable=False, default=0) # positive or negative score delta
    category = db.Column(db.String(64), nullable=True) # Category related to insight, if any
    score_type = db.Column(db.String(64), nullable=False, default='general') # 'savings', 'overspending', 'anomaly'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_json(self):
        """Serialize insight object for REST API"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'insight_text': self.insight_text,
            'score_effect': self.score_effect,
            'category': self.category,
            'score_type': self.score_type,
            'created_at': self.created_at.strftime('%Y-%m-%d')
        }


class Report(db.Model):
    """Report Model storing generated PDF metadata & monthly highlights summary"""
    __tablename__ = 'reports'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    month = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    summary_json = db.Column(db.Text, nullable=False) # Serialized analytical parameters
    file_path = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_json(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'month': self.month,
            'year': self.year,
            'file_path': self.file_path,
            'created_at': self.created_at.strftime('%Y-%m-%d')
        }
