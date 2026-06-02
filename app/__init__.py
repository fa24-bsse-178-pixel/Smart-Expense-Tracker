import os
from flask import Flask, redirect
from flask_login import LoginManager
from app.config import Config
from app.models import db, User, Notification

# Initialize Login Manager
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    """Callback function for Flask-Login to load user from session"""
    return User.query.get(int(user_id))

def create_app(config_class=Config):
    """Flask Application Factory Pattern"""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)

    # Ensure Upload Directories exist
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Register Blueprints
    from app.routes.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix='/api')

    # Add dynamic context processor to serve notifications globally in sidebar layout
    @app.context_processor
    def inject_global_sidebar_data():
        from flask_login import current_user
        if current_user.is_authenticated:
            unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
            recent_alerts = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(5).all()
            return dict(unread_notifications_count=unread_count, global_recent_alerts=recent_alerts)
        return dict(unread_notifications_count=0, global_recent_alerts=[])

    # Error Handlers
    @app.errorhandler(404)
    def page_not_found(e):
        return redirect('/')

    @app.errorhandler(413)
    def request_entity_too_large(e):
        return {"error": "Uploaded file exceeds the maximum 5MB restriction limit."}, 413

    return app
