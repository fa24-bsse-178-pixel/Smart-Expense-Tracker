import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Base Configuration class"""
    # General Flask configurations
    SECRET_KEY = os.getenv('SECRET_KEY', 'default-development-secret-key-112233')
    FLASK_APP = os.getenv('FLASK_APP', 'run.py')
    
    # SQLAlchemy Configuration
    database_url = os.getenv('DATABASE_URL', 'sqlite:///expense_tracker.db')
    # Convert postgres:// to postgresql:// as newer SQLAlchemy versions require the explicit protocol name
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    
    SQLALCHEMY_DATABASE_URI = database_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # JWT Configuration
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'default-jwt-secret-key-445566')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)
    
    # Upload Configurations
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5MB Max upload limit
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}
    
    # Mail Configurations (Placeholders for real SMTP)
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 587))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'True') == 'True'
    MAIL_USERNAME = os.getenv('MAIL_USERNAME', None)
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD', None)
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER', 'noreply.smarttracker@gmail.com')
    
    # Remember Me cookie expiration
    REMEMBER_COOKIE_DURATION = timedelta(days=30)
