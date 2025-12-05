"""Flask routes for the Docker Registry Editor."""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from app import auth
from app.services import RegistryService, StorageService
from app.settings import get_settings

main_bp = Blueprint('main', __name__)


def get_registry_url():
    """Get the current registry URL from settings."""
    settings = get_settings()
    return settings.get('registry_url', '')


@main_bp.route('/')
@auth.login_required
def index():
    """Home page - list all repositories."""
    settings = get_settings()
    
    # Redirect to settings if not configured
    if not settings.is_configured():
        flash('Please configure your registry connection first.', 'warning')
        return redirect(url_for('main.settings_page'))
    
    registry = RegistryService()
    
    # Check connection first
    connected, conn_message = registry.check_connection()
    if not connected:
        flash(conn_message, 'danger')
        return render_template('repositories.html', repositories=[], registry_url=registry.base_url)
    
    # Get repositories
    repositories, error = registry.get_repositories()
    if error:
        flash(error, 'danger')
        
    return render_template(
        'repositories.html', 
        repositories=repositories, 
        registry_url=registry.base_url,
        repo_count=len(repositories)
    )


@main_bp.route('/repository/<path:repository>')
@auth.login_required
def repository_detail(repository):
    """Repository detail page - list all tags."""
    registry = RegistryService()
    
    # Get tags for the repository
    tags, error = registry.get_tags(repository)
    if error:
        flash(error, 'danger')
        return render_template(
            'tags.html', 
            repository=repository, 
            tags=[], 
            tag_details={},
            registry_url=registry.base_url
        )
    
    # Get details for each tag
    tag_details = {}
    for tag in tags:
        details, detail_error = registry.get_tag_details(repository, tag)
        if details:
            tag_details[tag] = details
        else:
            tag_details[tag] = {
                'digest': 'Error fetching',
                'date': None,
                'size': 'Unknown',
                'error': detail_error
            }
    
    return render_template(
        'tags.html',
        repository=repository,
        tags=tags,
        tag_details=tag_details,
        registry_url=registry.base_url,
        tag_count=len(tags)
    )


@main_bp.route('/repository/<path:repository>/tag/<tag>/delete', methods=['POST'])
@auth.login_required
def delete_tag(repository, tag):
    """Delete a specific tag."""
    registry = RegistryService()
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    
    # First get the digest for the tag
    details, error = registry.get_tag_details(repository, tag)
    if error or not details:
        if is_ajax:
            return jsonify({'success': False, 'error': f'Failed to get tag details: {error}'}), 400
        flash(f'Failed to get tag details: {error}', 'danger')
        return redirect(url_for('main.repository_detail', repository=repository))
    
    digest = details.get('digest')
    if not digest or digest == 'Unknown':
        if is_ajax:
            return jsonify({'success': False, 'error': 'Could not determine tag digest for deletion'}), 400
        flash('Could not determine tag digest for deletion', 'danger')
        return redirect(url_for('main.repository_detail', repository=repository))
    
    # Delete using the digest
    success, message = registry.delete_tag(repository, digest)
    
    if is_ajax:
        if success:
            return jsonify({'success': True, 'message': f'Successfully deleted tag "{tag}"'})
        else:
            return jsonify({'success': False, 'error': message}), 400
    
    if success:
        flash(f'Successfully deleted tag "{tag}"', 'success')
    else:
        flash(f'Failed to delete tag "{tag}": {message}', 'danger')
    
    return redirect(url_for('main.repository_detail', repository=repository))


@main_bp.route('/api/repository/<path:repository>/tag/<tag>/digest')
@auth.login_required
def get_tag_digest(repository, tag):
    """API endpoint to get tag digest."""
    registry = RegistryService()
    
    details, error = registry.get_tag_details(repository, tag)
    if error:
        return jsonify({'error': error}), 400
    
    return jsonify(details)


@main_bp.route('/storage')
@auth.login_required
def storage_usage():
    """Storage usage page."""
    storage = StorageService()
    registry = RegistryService()
    
    usage, error = storage.get_storage_usage()
    if error:
        flash(error, 'warning')
        usage = None
    
    return render_template(
        'storage.html',
        usage=usage,
        registry_url=registry.base_url
    )


@main_bp.route('/storage/garbage-collect', methods=['POST'])
@auth.login_required
def garbage_collect():
    """Run garbage collection."""
    storage = StorageService()
    
    dry_run = request.form.get('dry_run', 'true').lower() == 'true'
    success, message = storage.run_garbage_collection(dry_run=dry_run)
    
    if success:
        if dry_run:
            flash(f'Dry run completed:\n{message}', 'info')
        else:
            flash(f'Garbage collection completed:\n{message}', 'success')
    else:
        flash(f'Garbage collection failed: {message}', 'danger')
    
    return redirect(url_for('main.storage_usage'))


@main_bp.route('/settings', methods=['GET', 'POST'])
@auth.login_required
def settings_page():
    """Settings page for configuring registry connection."""
    settings = get_settings()
    
    if request.method == 'POST':
        # Get form data
        new_settings = {
            'registry_url': request.form.get('registry_url', '').strip(),
            'registry_username': request.form.get('registry_username', '').strip(),
            'registry_password': request.form.get('registry_password', ''),
            'registry_timeout': int(request.form.get('registry_timeout', 30)),
            'registry_storage_path': request.form.get('registry_storage_path', '/var/lib/registry').strip(),
        }
        
        # Don't overwrite password if empty and there's an existing one
        if not new_settings['registry_password'] and settings.get('registry_password'):
            new_settings['registry_password'] = settings.get('registry_password')
        
        # Save settings
        if settings.update(new_settings):
            flash('Settings saved successfully!', 'success')
        else:
            flash('Settings updated but could not be persisted to disk.', 'warning')
        
        # Test connection if URL is provided
        if new_settings['registry_url']:
            registry = RegistryService()
            connected, message = registry.check_connection()
            if connected:
                flash(f'Successfully connected to registry!', 'success')
            else:
                flash(f'Connection test failed: {message}', 'danger')
        
        return redirect(url_for('main.settings_page'))
    
    # GET request - show settings form
    current_settings = settings.get_all()
    
    return render_template(
        'settings.html',
        settings=current_settings,
        registry_url=current_settings.get('registry_url', '')
    )


@main_bp.route('/settings/test', methods=['POST'])
@auth.login_required
def test_connection():
    """Test registry connection with current settings."""
    settings = get_settings()
    
    if not settings.is_configured():
        return jsonify({
            'success': False,
            'message': 'Registry URL not configured'
        }), 400
    
    registry = RegistryService()
    connected, message = registry.check_connection()
    
    return jsonify({
        'success': connected,
        'message': message
    })


@main_bp.route('/api/health')
def health_check():
    """Health check endpoint (no auth required)."""
    settings = get_settings()
    
    if not settings.is_configured():
        return jsonify({
            'status': 'unconfigured',
            'registry_connected': False,
            'message': 'Registry not configured'
        }), 200
    
    registry = RegistryService()
    connected, message = registry.check_connection()
    
    return jsonify({
        'status': 'healthy' if connected else 'unhealthy',
        'registry_connected': connected,
        'message': message
    }), 200 if connected else 503


@main_bp.errorhandler(404)
def not_found(e):
    """Handle 404 errors."""
    return render_template('error.html', error='Page not found', code=404), 404


@main_bp.errorhandler(500)
def server_error(e):
    """Handle 500 errors."""
    return render_template('error.html', error='Internal server error', code=500), 500
