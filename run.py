import os
from datetime import datetime, timedelta
from app import create_app, db
from app.models import User, Expense, Budget, Notification
from app.services.ai_service import AIService

# Create Flask Application
app = create_app()

# Setup standard Flask-WTF CSRF protection globally on request submissions
from flask_wtf.csrf import CSRFProtect
csrf = CSRFProtect(app)

@app.shell_context_processor
def make_shell_context():
    """Shell context processor for developers CLI debugging"""
    return {'db': db, 'User': User, 'Expense': Expense, 'Budget': Budget}


def seed_database():
    """
    Seeds database with professional test user, multi-month transaction histories,
    budget constraints, dynamic notifications log, and AI behavior insights.
    Runs automatically on first boot!
    """
    with app.app_context():
        # Ensure database tables exist
        db.create_all()

        # Check if database is already seeded
        if User.query.count() > 0:
            print("Database has active entries. Skipping seed process.")
            return

        print("No active registries found in database. Initializing automated seeding...")

        # 1. CREATE SEED WORKSPACE USERS
        # Admin User
        admin = User(username="admin_workspace", email="admin@tracker.com", role="admin", balance=15000.0)
        admin.set_password("admin123")
        db.session.add(admin)

        # Standard User
        user = User(username="alex_stone", email="user@tracker.com", role="user", balance=3500.0)
        user.set_password("user123")
        db.session.add(user)
        db.session.commit() # Save users to generate IDs

        print(f"Users generated successfully: '{admin.username}' and '{user.username}'.")

        # 2. CONFIG CATEGORIES BUDGET RULES
        now = datetime.utcnow()
        current_month = now.month
        current_year = now.year

        # Setup standard budgets limits for alex_stone
        budgets = [
            Budget(user_id=user.id, category="Food", limit_amount=400.0, current_spent=0.0, month=current_month, year=current_year),
            Budget(user_id=user.id, category="Transport", limit_amount=200.0, current_spent=0.0, month=current_month, year=current_year),
            Budget(user_id=user.id, category="Bills", limit_amount=650.0, current_spent=0.0, month=current_month, year=current_year),
            Budget(user_id=user.id, category="Entertainment", limit_amount=150.0, current_spent=0.0, month=current_month, year=current_year),
            Budget(user_id=user.id, category="Shopping", limit_amount=300.0, current_spent=0.0, month=current_month, year=current_year)
        ]
        
        for b in budgets:
            db.session.add(b)
        db.session.commit()

        # Helper calculations for multi-month timestamps
        prev_month = current_month - 1 if current_month > 1 else 12
        prev_year = current_year if current_month > 1 else current_year - 1

        two_months_ago = current_month - 2
        two_months_year = current_year
        if two_months_ago <= 0:
            two_months_ago += 12
            two_months_year -= 1

        # 3. SEED TRANSACTION LEDGERS (Current and historical)
        expenses_data = [
            # --- TWO MONTHS AGO HISTORY ---
            ("Monthly rent", 500.00, "Bills", datetime(two_months_year, two_months_ago, 1, 10, 0)),
            ("Weekly Groceries", 95.00, "Food", datetime(two_months_year, two_months_ago, 5, 12, 0)),
            ("Gas station", 45.00, "Transport", datetime(two_months_year, two_months_ago, 12, 14, 0)),
            ("Movie night Out", 35.00, "Entertainment", datetime(two_months_year, two_months_ago, 18, 20, 0)),
            ("Winter boots", 120.00, "Shopping", datetime(two_months_year, two_months_ago, 22, 15, 0)),

            # --- PREVIOUS MONTH HISTORY ---
            ("Monthly rent", 500.00, "Bills", datetime(prev_year, prev_month, 1, 10, 0)),
            ("Weekly Groceries", 110.00, "Food", datetime(prev_year, prev_month, 3, 11, 0)),
            ("Organic Market visit", 75.00, "Food", datetime(prev_year, prev_month, 10, 16, 0)),
            ("Gas station", 48.00, "Transport", datetime(prev_year, prev_month, 12, 14, 0)),
            ("SaaS Cloud Sub", 15.00, "Bills", datetime(prev_year, prev_month, 15, 9, 0)),
            ("Cinema ticket & popcorn", 28.00, "Entertainment", datetime(prev_year, prev_month, 20, 18, 0)),
            ("Clothing Store haul", 180.00, "Shopping", datetime(prev_year, prev_month, 24, 15, 0)),

            # --- CURRENT MONTH LEDGER ---
            ("Rent Apartment payment", 500.00, "Bills", datetime(current_year, current_month, 1, 10, 0)),
            ("SaaS Cloud Sub", 15.00, "Bills", datetime(current_year, current_month, 5, 9, 0)),
            ("Organic Whole Foods haul", 185.00, "Food", datetime(current_year, current_month, 2, 12, 0)),
            ("Restaurant dinner date", 125.00, "Food", datetime(current_year, current_month, 8, 20, 30)),
            ("Corner Bakery pastries", 35.00, "Food", datetime(current_year, current_month, 12, 8, 15)),
            ("Gas station fillup", 55.00, "Transport", datetime(current_year, current_month, 4, 14, 0)),
            ("Train transit pass", 42.00, "Transport", datetime(current_year, current_month, 10, 17, 30)),
            ("Concert tickets booking", 145.00, "Entertainment", datetime(current_year, current_month, 7, 19, 0)),
            ("Online electronics sale", 295.00, "Shopping", datetime(current_year, current_month, 9, 14, 20)),
            
            # ANOMALY TRANSACTION (Significantly higher than category average historical outgoings)
            ("Emergency Auto Mechanic Repair", 750.00, "Others", datetime(current_year, current_month, 14, 16, 0))
        ]

        for title, amt, cat, date_obj in expenses_data:
            expense = Expense(
                user_id=user.id,
                title=title,
                amount=amt,
                category=cat,
                date=date_obj
            )
            db.session.add(expense)

            # Update corresponding budget spent sum if date falls inside current month
            if date_obj.month == current_month and date_obj.year == current_year:
                for b in budgets:
                    if b.category == cat:
                        b.current_spent += amt

        db.session.commit()
        print("Expense history and budget spent totals populated successfully.")

        # 4. TRIGGER AI INTELLIGENCE ENGINE & SEED NOTIFICATIONS
        # Compute baseline financial health and generate MoM spikes and anomaly observations
        AIService.generate_monthly_insights(user.id)
        
        # Add a couple of initial seed notifications logs
        notes = [
            Notification(user_id=user.id, message="Budget alert: Shopping has consumed 98.3% of monthly limit caps.", type="alert", is_read=False),
            Notification(user_id=user.id, message="AI Tip: Reducing food spending by 10% next month can save you $34.50.", type="reminder", is_read=False),
            Notification(user_id=user.id, message="Your custom PDF report is ready for download in Reports tab.", type="system", is_read=False)
        ]
        
        for n in notes:
            db.session.add(n)
        db.session.commit()

        print("Dynamic AI Spending Insights generated and Notifications dispatched.")
        print("Database seeding completed without error.")


if __name__ == '__main__':
    # Initialize & seed database tables
    seed_database()

    # Launch Flask WSGI Development Server
    app.run(host='0.0.0.0', port=5000, debug=True)
