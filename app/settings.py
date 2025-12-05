"""Settings management for the Docker Registry Editor using SQLite."""

import os
import sqlite3
from typing import Dict, Any
from pathlib import Path
from contextlib import contextmanager


def get_db_path() -> str:
    """Get the database file path, with fallback for local development."""
    env_path = os.environ.get('SETTINGS_DB', '')
    if env_path:
        return env_path
    
    # Check if /data exists (Docker container)
    if os.path.isdir('/data'):
        return '/data/settings.db'
    
    # Fallback to current directory for local development
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), 'settings.db')


# Database file location
DB_PATH = get_db_path()

# Default settings keys and their environment variable fallbacks
DEFAULT_SETTINGS = {
    'registry_url': ('REGISTRY_URL', ''),
    'registry_username': ('REGISTRY_USERNAME', ''),
    'registry_password': ('REGISTRY_PASSWORD', ''),
    'registry_timeout': ('REGISTRY_TIMEOUT', '30'),
    'registry_storage_path': ('REGISTRY_STORAGE_PATH', '/var/lib/registry'),
}


def _init_db():
    """Initialize the database and create tables if needed."""
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        ''')
        conn.commit()
    finally:
        conn.close()


# Initialize database on module load
_init_db()


@contextmanager
def _get_db():
    """Context manager for database connections."""
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def _get_default_value(key: str) -> str:
    """Get default value for a setting key."""
    if key in DEFAULT_SETTINGS:
        env_var, default = DEFAULT_SETTINGS[key]
        return os.environ.get(env_var, default)
    return ''


class Settings:
    """
    Settings manager using SQLite for persistence.
    
    SQLite handles concurrent access properly, making this safe
    for use with multiple Gunicorn workers.
    """
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get a setting value."""
        with _get_db() as conn:
            cursor = conn.execute(
                'SELECT value FROM settings WHERE key = ?', 
                (key,)
            )
            row = cursor.fetchone()
            
            if row:
                value = row['value']
                # Convert to int for timeout
                if key == 'registry_timeout':
                    try:
                        return int(value)
                    except (ValueError, TypeError):
                        return 30
                return value
            
            # Return default from env var or provided default
            env_default = _get_default_value(key)
            if env_default:
                if key == 'registry_timeout':
                    try:
                        return int(env_default)
                    except (ValueError, TypeError):
                        return 30
                return env_default
            
            return default
    
    def get_all(self) -> Dict[str, Any]:
        """Get all settings."""
        # Start with defaults from environment
        settings = {}
        for key in DEFAULT_SETTINGS:
            settings[key] = _get_default_value(key)
        
        # Override with database values
        with _get_db() as conn:
            cursor = conn.execute('SELECT key, value FROM settings')
            for row in cursor:
                value = row['value']
                if row['key'] == 'registry_timeout':
                    try:
                        value = int(value)
                    except (ValueError, TypeError):
                        value = 30
                settings[row['key']] = value
        
        # Ensure timeout is int
        if 'registry_timeout' in settings:
            try:
                settings['registry_timeout'] = int(settings['registry_timeout'])
            except (ValueError, TypeError):
                settings['registry_timeout'] = 30
        
        return settings
    
    def set(self, key: str, value: Any) -> bool:
        """Set a single setting value."""
        with _get_db() as conn:
            conn.execute(
                'INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)',
                (key, str(value))
            )
            conn.commit()
        return True
    
    def update(self, new_settings: Dict[str, Any], save: bool = True) -> bool:
        """Update multiple settings at once."""
        if not save:
            return True
            
        with _get_db() as conn:
            for key, value in new_settings.items():
                conn.execute(
                    'INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)',
                    (key, str(value))
                )
            conn.commit()
        return True
    
    def get_registry_config(self) -> Dict[str, Any]:
        """Get registry-specific configuration."""
        return {
            'url': self.get('registry_url', ''),
            'username': self.get('registry_username', ''),
            'password': self.get('registry_password', ''),
            'timeout': self.get('registry_timeout', 30),
        }
    
    def is_configured(self) -> bool:
        """Check if registry URL is configured."""
        url = self.get('registry_url', '')
        return bool(url and url.strip())


# Single instance
_settings_instance = Settings()


def get_settings() -> Settings:
    """Get the settings instance."""
    return _settings_instance
