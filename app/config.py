"""Configuration settings for the Flask application."""

import os


class Config:
    """Application configuration loaded from environment variables."""
    
    # Flask settings
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    
    # Docker Registry settings
    REGISTRY_URL = os.environ.get('REGISTRY_URL', 'http://localhost:5000')
    REGISTRY_USERNAME = os.environ.get('REGISTRY_USERNAME', '')
    REGISTRY_PASSWORD = os.environ.get('REGISTRY_PASSWORD', '')
    
    # App authentication
    APP_USERNAME = os.environ.get('APP_USERNAME', 'admin')
    APP_PASSWORD = os.environ.get('APP_PASSWORD', 'admin')
    
    # Registry storage path (for storage usage feature)
    REGISTRY_STORAGE_PATH = os.environ.get('REGISTRY_STORAGE_PATH', '/var/lib/registry')
    
    # Request timeout for registry API calls
    REGISTRY_TIMEOUT = int(os.environ.get('REGISTRY_TIMEOUT', '30'))
