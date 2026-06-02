import math
from datetime import datetime, timedelta
from sqlalchemy import func
from app.models import db, Expense, Budget, AIInsight, Notification, User

class AIService:
    """
    AI Spending Analysis & Intelligence Service.
    Implements rule-based behavioral insights, predictive budget forecasts,
    unusual transaction anomaly detection, and savings recommendation logic.
    Equipped with standard methods that can easily plug into OpenAI or Gemini.
    """

    @staticmethod
    def calculate_health_score(user_id):
        """
        Dynamically computes the overall Financial Health Score (10-100) based on
        saving ratio, budget adherence, and spending anomalies.
        """
        user = User.query.get(user_id)
        if not user:
            return 50
            
        score = 80 # Baseline score
        now = datetime.utcnow()
        
        # 1. Budget Violations (Max deduction -30)
        budgets = Budget.query.filter_by(user_id=user_id, month=now.month, year=now.year).all()
        if budgets:
            violations = sum(1 for b in budgets if b.current_spent > b.limit_amount)
            nearing = sum(1 for b in budgets if b.limit_amount * 0.8 <= b.current_spent <= b.limit_amount)
            score -= (violations * 10)
            score -= (nearing * 3)
            
        # 2. Saving Ratio Assessment (Max boost +20, deduction -10)
        # Calculate recent monthly spending
        monthly_expense_total = db.session.query(func.sum(Expense.amount)).filter(
            Expense.user_id == user_id,
            db.extract('month', Expense.date) == now.month,
            db.extract('year', Expense.date) == now.year
        ).scalar() or 0.0

        income_estimate = max(user.balance + monthly_expense_total, 1000.0)
        saving_ratio = (income_estimate - monthly_expense_total) / income_estimate if income_estimate > 0 else 0
        
        if saving_ratio >= 0.35:
            score += 20
        elif saving_ratio >= 0.20:
            score += 10
        elif saving_ratio < 0.05:
            score -= 15

        # 3. Anomaly deductions (Max deduction -10)
        recent_anomalies_count = AIInsight.query.filter(
            AIInsight.user_id == user_id,
            AIInsight.score_type == 'anomaly',
            AIInsight.created_at >= (now - timedelta(days=30))
        ).count()
        score -= min(recent_anomalies_count * 5, 15)

        # Enforce bounds
        return max(min(score, 100), 10)

    @classmethod
    def generate_monthly_insights(cls, user_id):
        """
        Main runner function that executes the analytics pipeline, generates
        actionable rule-based insights, and saves them to the AIInsight table.
        It also creates real-time dashboard notifications for major financial shifts.
        """
        user = User.query.get(user_id)
        if not user:
            return []

        now = datetime.utcnow()
        current_month = now.month
        current_year = now.year
        
        # Pull current month expenses
        current_expenses = Expense.query.filter(
            Expense.user_id == user_id,
            db.extract('month', Expense.date) == current_month,
            db.extract('year', Expense.date) == current_year
        ).all()
        
        if not current_expenses:
            # Seed basic insight if no data is present yet
            cls._create_insight(
                user_id,
                "Welcome to Smart Tracker! Add your first expenses to begin receiving personalized AI insights and savings advice.",
                0, "None", "general"
            )
            return AIInsight.query.filter_by(user_id=user_id).order_by(AIInsight.created_at.desc()).limit(5).all()

        total_spent = sum(e.amount for e in current_expenses)
        
        # Clean obsolete insights to refresh
        AIInsight.query.filter_by(user_id=user_id).delete()
        
        # 1. CATEGORY SPENDING DYNAMICS (Month-over-Month Spike Detection)
        prev_month = current_month - 1 if current_month > 1 else 12
        prev_year = current_year if current_month > 1 else current_year - 1
        
        categories = db.session.query(Expense.category).filter_by(user_id=user_id).distinct().all()
        categories = [c[0] for c in categories]
        
        for cat in categories:
            curr_cat_sum = db.session.query(func.sum(Expense.amount)).filter(
                Expense.user_id == user_id,
                Expense.category == cat,
                db.extract('month', Expense.date) == current_month,
                db.extract('year', Expense.date) == current_year
            ).scalar() or 0.0
            
            prev_cat_sum = db.session.query(func.sum(Expense.amount)).filter(
                Expense.user_id == user_id,
                Expense.category == cat,
                db.extract('month', Expense.date) == prev_month,
                db.extract('year', Expense.date) == prev_year
            ).scalar() or 0.0
            
            if prev_cat_sum > 50.0:  # Only measure relative spikes if previous spending was meaningful
                increase_ratio = (curr_cat_sum - prev_cat_sum) / prev_cat_sum
                if increase_ratio >= 0.25:
                    cls._create_insight(
                        user_id,
                        f"Your spending on '{cat}' increased by {round(increase_ratio * 100)}% MoM (spending ${curr_cat_sum:.2f} vs ${prev_cat_sum:.2f} last month). Consider setting a dedicated category budget.",
                        -8, cat, "overspending"
                    )
                    cls._create_notification(user_id, f"AI detected a {round(increase_ratio * 100)}% spending spike in category: {cat}.", "alert")

        # 2. TRANSACTION ANOMALY DETECTION (3 Standard Deviations Anomaly Rule)
        for cat in categories:
            # Get mean and stddev for this user in this category historically
            stats = db.session.query(
                func.avg(Expense.amount),
                func.sum(Expense.amount)
            ).filter(
                Expense.user_id == user_id,
                Expense.category == cat
            ).first()
            
            if stats and stats[0]:
                avg = stats[0]
                # Calculate standard deviation manually since standard stddev is not universally standard in SQLite
                expenses_all = Expense.query.filter_by(user_id=user_id, category=cat).all()
                if len(expenses_all) > 3:
                    variance = sum((e.amount - avg) ** 2 for e in expenses_all) / len(expenses_all)
                    std_dev = math.sqrt(variance)
                    
                    threshold = avg + (2.5 * std_dev)
                    
                    # Search for current month anomalies
                    for e in current_expenses:
                        if e.category == cat and e.amount > threshold and e.amount > 100.0:
                            cls._create_insight(
                                user_id,
                                f"Unusual spend detected: The transaction '{e.title}' for ${e.amount:.2f} in '{cat}' is significantly higher than your typical average of ${avg:.2f}.",
                                -5, cat, "anomaly"
                            )
                            cls._create_notification(user_id, f"Unusual expenditure of ${e.amount:.2f} found in '{cat}' under transaction: '{e.title}'.", "alert")

        # 3. SAVINGS RECOMMENDATIONS & TIPS
        # Check overall budget constraints
        active_budgets = Budget.query.filter_by(user_id=user_id, month=current_month, year=current_year).all()
        for b in active_budgets:
            if b.current_spent > b.limit_amount:
                cls._create_insight(
                    user_id,
                    f"You have exceeded your '{b.category}' budget limit of ${b.limit_amount:.2f} (Current: ${b.current_spent:.2f}). Reducing shopping or dining expenses by 15% next month can save you ${b.limit_amount * 0.15:.2f}.",
                    -10, b.category, "overspending"
                )
            elif b.current_spent >= (b.limit_amount * 0.8):
                cls._create_insight(
                    user_id,
                    f"Warning: You have used {round((b.current_spent/b.limit_amount)*100)}% of your '{b.category}' budget limit of ${b.limit_amount:.2f}.",
                    -3, b.category, "savings"
                )

        # Basic generalized savings advice if database has entries
        if total_spent > 0:
            food_sum = sum(e.amount for e in current_expenses if e.category.lower() == 'food')
            entertainment_sum = sum(e.amount for e in current_expenses if e.category.lower() == 'entertainment')
            shopping_sum = sum(e.amount for e in current_expenses if e.category.lower() == 'shopping')
            
            if food_sum > (total_spent * 0.35):
                cls._create_insight(
                    user_id,
                    f"Food consumes {round((food_sum/total_spent)*100)}% of this month's budget. Cooking meals at home could help save around ${food_sum * 0.2:.2f} monthly.",
                    3, "Food", "savings"
                )
            if entertainment_sum > 150:
                cls._create_insight(
                    user_id,
                    f"Your entertainment expenses are currently at ${entertainment_sum:.2f}. Capping subscription costs could save you up to ${entertainment_sum * 0.15:.2f} each month.",
                    5, "Entertainment", "savings"
                )
            if shopping_sum > (total_spent * 0.25):
                cls._create_insight(
                    user_id,
                    f"Shopping represents {round((shopping_sum/total_spent)*100)}% of your outgoings. A 10% reduction could easily yield ${shopping_sum * 0.1:.2f} in immediate savings.",
                    4, "Shopping", "savings"
                )

        # 4. BUDGET PREDICTION ENGINE (Forecasting next month's spending)
        cls.generate_budget_predictions(user_id)

        # Save score effect changes
        db.session.commit()
        
        # Return generated insights
        return AIInsight.query.filter_by(user_id=user_id).order_by(AIInsight.created_at.desc()).all()

    @classmethod
    def generate_budget_predictions(cls, user_id):
        """
        Forecasting Engine: predicts next month's budget needs based on a moving average
        of the last 3 months of historical data with a minor trend factor.
        """
        now = datetime.utcnow()
        current_month = now.month
        current_year = now.year

        # Get historical monthly totals for the past 3 months
        monthly_history = []
        for i in range(1, 4):
            hist_month = current_month - i
            hist_year = current_year
            if hist_month <= 0:
                hist_month += 12
                hist_year -= 1

            total = db.session.query(func.sum(Expense.amount)).filter(
                Expense.user_id == user_id,
                db.extract('month', Expense.date) == hist_month,
                db.extract('year', Expense.date) == hist_year
            ).scalar() or 0.0
            if total > 0:
                monthly_history.append(total)

        if len(monthly_history) > 0:
            avg_historical = sum(monthly_history) / len(monthly_history)
            
            # Simple trend analysis: if the last month was larger than average, positive trend (+3%), else negative (-2%)
            trend_factor = 1.03 if monthly_history[0] > avg_historical else 0.98
            predicted_spend = avg_historical * trend_factor
            
            cls._create_insight(
                user_id,
                f"Next Month Forecast: Based on your last {len(monthly_history)} months of spending, we predict next month's expenditure will be around ${predicted_spend:.2f}. We suggest planning a budget of ${predicted_spend * 1.05:.2f}.",
                0, "Total", "general"
            )

    @staticmethod
    def _create_insight(user_id, text, score_effect, category, score_type):
        """Helper to create and write an AIInsight record"""
        insight = AIInsight(
            user_id=user_id,
            insight_text=text,
            score_effect=score_effect,
            category=category,
            score_type=score_type
        )
        db.session.add(insight)

    @staticmethod
    def _create_notification(user_id, message, notification_type):
        """Helper to create a Notification record"""
        notification = Notification(
            user_id=user_id,
            message=message,
            type=notification_type,
            is_read=False
        )
        db.session.add(notification)

    @staticmethod
    def integrate_with_llm(user_data):
        """
        Modular extension ready for external AI APIs (Gemini 1.5, OpenAI GPT-4).
        To upgrade to external LLM:
        1. Install `google-generativeai` or `openai`
        2. Set up API Keys
        3. Make call, format prompts using `user_data` and parse JSON.
        """
        # Ex:
        # import google.generativeai as genai
        # genai.configure(api_key=os.environ["GEMINI_API_KEY"])
        # model = genai.GenerativeModel('gemini-1.5-flash')
        # response = model.generate_content(f"Analyze this financial data: {user_data}")
        # return response.text
        pass
