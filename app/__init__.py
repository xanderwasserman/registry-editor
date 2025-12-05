"""Flask application factory for Docker Registry Editor."""

from flask import Flask
from flask_httpauth import HTTPBasicAuth
from werkzeug.security import check_password_hash, generate_password_hash
import os

auth = HTTPBasicAuth()


def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)
    
    # Load configuration
    app.config.from_object('app.config.Config')
    
    # Register blueprints
    from app.routes import main_bp
    app.register_blueprint(main_bp)
    
    return app


@auth.verify_password
def verify_password(username, password):
    """Verify username and password against environment variables."""
    app_username = os.environ.get('APP_USERNAME', 'admin')
    app_password_hash = os.environ.get('APP_PASSWORD_HASH')
    
    # If no hash is set, use plain password comparison (for development)
    if app_password_hash:
        if username == app_username and check_password_hash(app_password_hash, password):
            return username
    else:
        app_password = os.environ.get('APP_PASSWORD', 'admin')
        if username == app_username and password == app_password:
            return username
    
    return None
