import jwt
from datetime import datetime, timedelta
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app.models import db, User, Notification

auth_bp = Blueprint('auth', __name__)

def generate_jwt_token(user_id):
    """Generates a secure JWT token for stateless API authorization"""
    payload = {
        'exp': datetime.utcnow() + current_app.config['JWT_ACCESS_TOKEN_EXPIRES'],
        'iat': datetime.utcnow(),
        'sub': user_id
    }
    return jwt.encode(payload, current_app.config['JWT_SECRET_KEY'], algorithm='HS256')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Handles new user accounts registration"""
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))

    if request.method == 'POST':
        # Accept both JSON (API client) and URL Form Data
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form

        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        starting_balance = data.get('balance', 1000.0)

        # Secure parameters validation
        if not username or not email or not password:
            flash("All registration form fields are strictly required.", "danger")
            if request.is_json:
                return jsonify({"error": "Missing credentials fields."}), 400
            return render_template('auth/register.html')

        # Check existing username or email
        if User.query.filter_by(username=username).first():
            flash("That username is already taken. Please try another.", "danger")
            if request.is_json:
                return jsonify({"error": "Username already exists."}), 400
            return render_template('auth/register.html')

        if User.query.filter_by(email=email).first():
            flash("That email is already registered. Try logging in.", "danger")
            if request.is_json:
                return jsonify({"error": "Email already exists."}), 400
            return render_template('auth/register.html')

        try:
            val_balance = float(starting_balance)
        except ValueError:
            val_balance = 1000.0

        # Create new user instance
        new_user = User(username=username, email=email, balance=val_balance)
        new_user.set_password(password)

        # Set first registered user to admin role automatically for demonstration
        if User.query.count() == 0:
            new_user.role = 'admin'

        db.session.add(new_user)
        db.session.commit()

        # Seed welcome notification
        welcome_note = Notification(
            user_id=new_user.id,
            message="Welcome to your Smart Expense Tracker! Track budgets, upload invoices, and read AI insights here.",
            type="system",
            is_read=False
        )
        db.session.add(welcome_note)
        db.session.commit()

        flash("Registration successful! You may now log in.", "success")
        if request.is_json:
            return jsonify({"message": "User registered successfully.", "user_id": new_user.id}), 201
            
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Handles existing user logins"""
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))

    if request.method == 'POST':
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form

        login_credential = data.get('credential', '').strip() # Can be username or email
        password = data.get('password', '')
        remember = True if data.get('remember') in ['on', 'True', True] else False

        if not login_credential or not password:
            flash("Please enter both your credentials and password.", "danger")
            if request.is_json:
                return jsonify({"error": "Missing login credentials."}), 400
            return render_template('auth/login.html')

        # Query user database
        user = User.query.filter(
            (User.username == login_credential) | (User.email == login_credential)
        ).first()

        if not user or not user.check_password(password):
            flash("Invalid credentials login details. Please try again.", "danger")
            if request.is_json:
                return jsonify({"error": "Invalid username/email or password."}), 401
            return render_template('auth/login.html')

        # Log in the user via Flask-Login session
        login_user(user, remember=remember)

        # If API client request, respond with JWT Token instead of sessioncookie
        if request.is_json:
            token = generate_jwt_token(user.id)
            return jsonify({
                "message": "Auth validated successfully.",
                "token": token,
                "user": user.to_json()
            }), 200

        flash(f"Welcome back, {user.username}!", "success")
        
        # Admin routing fallback
        if user.role == 'admin':
            return redirect(url_for('main.admin_dashboard'))
            
        return redirect(url_for('main.dashboard'))

    return render_template('auth/login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    """Destroys active user sessions"""
    logout_user()
    flash("You have successfully logged out.", "info")
    return redirect(url_for('auth.login'))


@auth_bp.route('/api/jwt-auth', methods=['POST'])
def api_jwt_auth():
    """Stateless REST API authorization endpoint returning JWT token"""
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({"error": "Both email and password are required parameters."}), 400
        
    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Unauthorized. Invalid credentials."}), 401
        
    token = generate_jwt_token(user.id)
    return jsonify({
        "token": token,
        "expires_in_seconds": current_app.config['JWT_ACCESS_TOKEN_EXPIRES'].total_seconds(),
        "user_id": user.id
    }), 200
