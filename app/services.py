"""Services for interacting with the Docker Registry HTTP API."""

import os
import requests
from requests.auth import HTTPBasicAuth
from typing import Optional, Tuple, List, Dict, Any
from datetime import datetime
import subprocess

from app.settings import get_settings


class RegistryService:
    """Service class for Docker Registry API interactions."""
    
    def __init__(self):
        """Initialize the registry service with configuration from settings."""
        settings = get_settings()
        config = settings.get_registry_config()
        
        self.base_url = config['url'].rstrip('/') if config['url'] else ''
        self.username = config['username']
        self.password = config['password']
        self.timeout = config['timeout']
        self._is_configured = settings.is_configured()
        
    def _get_auth(self) -> Optional[HTTPBasicAuth]:
        """Get HTTP Basic Auth if credentials are configured."""
        if self.username and self.password:
            return HTTPBasicAuth(self.username, self.password)
        return None
    
    def _make_request(
        self, 
        method: str, 
        endpoint: str, 
        headers: Optional[Dict[str, str]] = None,
        **kwargs
    ) -> Tuple[Optional[requests.Response], Optional[str]]:
        """
        Make a request to the registry API.
        
        Returns:
            Tuple of (response, error_message)
        """
        if not self._is_configured:
            return None, "Registry URL not configured. Please configure in Settings."
        
        url = f"{self.base_url}{endpoint}"
        default_headers = {
            'Accept': 'application/vnd.docker.distribution.manifest.v2+json'
        }
        if headers:
            default_headers.update(headers)
            
        try:
            response = requests.request(
                method=method,
                url=url,
                auth=self._get_auth(),
                headers=default_headers,
                timeout=self.timeout,
                **kwargs
            )
            return response, None
        except requests.exceptions.ConnectionError:
            return None, f"Cannot connect to registry at {self.base_url}"
        except requests.exceptions.Timeout:
            return None, f"Request to registry timed out after {self.timeout}s"
        except requests.exceptions.RequestException as e:
            return None, f"Registry request failed: {str(e)}"
    
    def check_connection(self) -> Tuple[bool, str]:
        """
        Check if the registry is reachable and authentication works.
        
        Returns:
            Tuple of (success, message)
        """
        response, error = self._make_request('GET', '/v2/')
        
        if error:
            return False, error
            
        if response.status_code == 200:
            return True, "Connected to registry"
        elif response.status_code == 401:
            return False, "Authentication failed - check registry credentials"
        elif response.status_code == 403:
            return False, "Access forbidden - insufficient permissions"
        else:
            return False, f"Unexpected response from registry: {response.status_code}"
    
    def get_repositories(self) -> Tuple[List[str], Optional[str]]:
        """
        Fetch list of all repositories from the registry.
        
        Returns:
            Tuple of (repositories_list, error_message)
        """
        response, error = self._make_request('GET', '/v2/_catalog')
        
        if error:
            return [], error
            
        if response.status_code == 200:
            data = response.json()
            repositories = data.get('repositories', [])
            return sorted(repositories), None
        elif response.status_code == 401:
            return [], "Authentication failed"
        else:
            return [], f"Failed to fetch repositories: {response.status_code}"
    
    def get_tags(self, repository: str) -> Tuple[List[str], Optional[str]]:
        """
        Fetch list of tags for a repository.
        
        Args:
            repository: Name of the repository
            
        Returns:
            Tuple of (tags_list, error_message)
        """
        response, error = self._make_request('GET', f'/v2/{repository}/tags/list')
        
        if error:
            return [], error
            
        if response.status_code == 200:
            data = response.json()
            tags = data.get('tags', []) or []
            return sorted(tags, reverse=True), None
        elif response.status_code == 401:
            return [], "Authentication failed"
        elif response.status_code == 404:
            return [], f"Repository '{repository}' not found"
        else:
            return [], f"Failed to fetch tags: {response.status_code}"
    
    def get_tag_details(self, repository: str, tag: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """
        Get digest and other details for a specific tag.
        
        Args:
            repository: Name of the repository
            tag: Tag name
            
        Returns:
            Tuple of (details_dict, error_message)
        """
        # Use HEAD request to get digest from headers
        response, error = self._make_request('HEAD', f'/v2/{repository}/manifests/{tag}')
        
        if error:
            return None, error
            
        if response.status_code == 200:
            digest = response.headers.get('Docker-Content-Digest', 'Unknown')
            
            # Try to get date from headers
            date_str = response.headers.get('Date', '')
            last_modified = response.headers.get('Last-Modified', '')
            
            # Parse date if available
            date_display = None
            if last_modified:
                try:
                    date_display = last_modified
                except Exception:
                    pass
            elif date_str:
                date_display = date_str
                
            # Get content length
            content_length = response.headers.get('Content-Length', '0')
            try:
                size_bytes = int(content_length)
                size_display = self._format_size(size_bytes)
            except (ValueError, TypeError):
                size_display = 'Unknown'
            
            return {
                'digest': digest,
                'date': date_display,
                'size': size_display,
                'content_type': response.headers.get('Content-Type', 'Unknown')
            }, None
        elif response.status_code == 401:
            return None, "Authentication failed"
        elif response.status_code == 404:
            return None, f"Tag '{tag}' not found"
        else:
            return None, f"Failed to get tag details: {response.status_code}"
    
    def delete_tag(self, repository: str, digest: str) -> Tuple[bool, str]:
        """
        Delete a tag/manifest by its digest.
        
        Args:
            repository: Name of the repository
            digest: The digest of the manifest to delete
            
        Returns:
            Tuple of (success, message)
        """
        response, error = self._make_request('DELETE', f'/v2/{repository}/manifests/{digest}')
        
        if error:
            return False, error
            
        if response.status_code == 202:
            return True, "Tag deleted successfully"
        elif response.status_code == 401:
            return False, "Authentication failed"
        elif response.status_code == 404:
            return False, "Manifest not found"
        elif response.status_code == 405:
            return False, "Delete operation not allowed. Ensure registry has REGISTRY_STORAGE_DELETE_ENABLED=true"
        else:
            # Try to get error details from response
            try:
                error_data = response.json()
                errors = error_data.get('errors', [])
                if errors:
                    error_msg = errors[0].get('message', 'Unknown error')
                    return False, f"Delete failed: {error_msg}"
            except Exception:
                pass
            return False, f"Delete failed with status code: {response.status_code}"
    
    def get_manifest(self, repository: str, tag: str) -> Tuple[Optional[Dict], Optional[str]]:
        """
        Get the full manifest for a tag.
        
        Args:
            repository: Name of the repository
            tag: Tag name
            
        Returns:
            Tuple of (manifest_dict, error_message)
        """
        response, error = self._make_request('GET', f'/v2/{repository}/manifests/{tag}')
        
        if error:
            return None, error
            
        if response.status_code == 200:
            return response.json(), None
        elif response.status_code == 401:
            return None, "Authentication failed"
        elif response.status_code == 404:
            return None, f"Tag '{tag}' not found"
        else:
            return None, f"Failed to get manifest: {response.status_code}"
    
    @staticmethod
    def _format_size(size_bytes: int) -> str:
        """Format bytes into human readable size."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"


class StorageService:
    """Service for analyzing registry storage usage."""
    
    def __init__(self):
        """Initialize storage service."""
        settings = get_settings()
        self.storage_path = settings.get('registry_storage_path', '/var/lib/registry')
    
    def get_storage_usage(self) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """
        Get storage usage statistics for the registry.
        
        Returns:
            Tuple of (usage_dict, error_message)
        """
        if not os.path.exists(self.storage_path):
            return None, f"Storage path '{self.storage_path}' does not exist or is not mounted"
        
        try:
            total_size = 0
            file_count = 0
            dir_count = 0
            
            for root, dirs, files in os.walk(self.storage_path):
                dir_count += len(dirs)
                for filename in files:
                    filepath = os.path.join(root, filename)
                    try:
                        total_size += os.path.getsize(filepath)
                        file_count += 1
                    except (OSError, IOError):
                        pass
            
            # Get disk usage info
            try:
                statvfs = os.statvfs(self.storage_path)
                disk_total = statvfs.f_frsize * statvfs.f_blocks
                disk_free = statvfs.f_frsize * statvfs.f_available
                disk_used = disk_total - disk_free
            except (OSError, IOError):
                disk_total = disk_free = disk_used = 0
            
            return {
                'registry_size': self._format_size(total_size),
                'registry_size_bytes': total_size,
                'file_count': file_count,
                'dir_count': dir_count,
                'disk_total': self._format_size(disk_total),
                'disk_used': self._format_size(disk_used),
                'disk_free': self._format_size(disk_free),
                'disk_usage_percent': round((disk_used / disk_total * 100) if disk_total > 0 else 0, 1)
            }, None
            
        except Exception as e:
            return None, f"Error calculating storage usage: {str(e)}"
    
    def run_garbage_collection(self, dry_run: bool = True) -> Tuple[bool, str]:
        """
        Run registry garbage collection.
        
        This requires the registry binary to be available and the registry
        to be stopped (or running in read-only mode for dry-run).
        
        Args:
            dry_run: If True, only simulate garbage collection
            
        Returns:
            Tuple of (success, output_message)
        """
        config_path = os.environ.get('REGISTRY_CONFIG_PATH', '/etc/docker/registry/config.yml')
        
        cmd = ['registry', 'garbage-collect']
        if dry_run:
            cmd.append('--dry-run')
        cmd.append(config_path)
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            if result.returncode == 0:
                return True, result.stdout or "Garbage collection completed successfully"
            else:
                return False, result.stderr or f"Garbage collection failed with code {result.returncode}"
                
        except FileNotFoundError:
            return False, "Registry binary not found. Garbage collection requires the registry binary."
        except subprocess.TimeoutExpired:
            return False, "Garbage collection timed out after 5 minutes"
        except Exception as e:
            return False, f"Failed to run garbage collection: {str(e)}"
    
    @staticmethod
    def _format_size(size_bytes: int) -> str:
        """Format bytes into human readable size."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"
