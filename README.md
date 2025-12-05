# Docker Registry Editor

A web-based GUI for managing a private Docker Registry (registry:2). Browse repositories, list image tags, view digests, and delete tags through a clean Bootstrap 5 interface.

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-3.0-green.svg)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-purple.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## Features

- 📦 **Browse Repositories** - View all repositories in your registry
- 🏷️ **List Tags** - See all tags for each repository with digest and size info
- 🗑️ **Delete Tags** - Remove unwanted tags with confirmation dialog
- ⚙️ **Web-based Configuration** - Configure registry connection through the UI (no environment variables required)
- 💾 **Storage Usage** - Monitor registry disk usage (requires volume mount)
- 🧹 **Garbage Collection** - Clean up unreferenced blobs
- 🔒 **Secure** - HTTP Basic Auth protection for the web UI
- 🐳 **Containerized** - Ready-to-use Docker image

## Screenshots

The application features a dark theme with a clean, modern interface:

- **Settings Page**: Configure registry URL and authentication
- **Repositories Page**: List all repositories with search/filter capability
- **Tags Page**: View tags with digest, size, and delete options
- **Storage Page**: Monitor disk usage and run garbage collection

## Quick Start

### Using Docker (Recommended)

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/registry-editor.git
   cd registry-editor
   ```

2. **Create environment file:**
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

3. **Build and run with Docker Compose:**
   ```bash
   docker compose up -d --build
   ```

4. **Access the application:**
   Open http://localhost:8080 in your browser.
   
   Default credentials: `admin` / `admin`

### Using Docker Run

```bash
docker build -t registry-editor .

docker run -d \
  --name registry-editor \
  -p 8080:8080 \
  -v registry-editor-data:/data \
  -e APP_USERNAME=admin \
  -e APP_PASSWORD=changeme \
  registry-editor
```

The registry URL and credentials can be configured through the web UI after starting the container.

### Local Development

1. **Create a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set environment variables (optional):**
   ```bash
   export APP_USERNAME=admin
   export APP_PASSWORD=admin
   export SETTINGS_FILE=./settings.json  # Local settings file
   ```

4. **Run the development server:**
   ```bash
   python wsgi.py
   ```

5. **Access at** http://localhost:8080

6. **Configure registry** through the Settings page in the web UI

## Configuration

### Web UI Configuration (Recommended)

The easiest way to configure the registry connection is through the web UI:

1. Access the application at http://localhost:8080
2. Log in with your credentials (default: `admin` / `admin`)
3. Go to **Settings** in the navigation bar
4. Enter your registry URL and authentication details
5. Click **Test Connection** to verify
6. Click **Save Settings**

Settings are persisted to `/data/settings.json` inside the container.

### Environment Variables

The following environment variables can be used:

| Variable | Description | Default |
|----------|-------------|---------|
| `APP_USERNAME` | Username for web UI login | `admin` |
| `APP_PASSWORD` | Password for web UI login | `admin` |
| `APP_PASSWORD_HASH` | Werkzeug password hash (optional, more secure) | *(empty)* |
| `SECRET_KEY` | Flask secret key for sessions | `dev-secret-key...` |
| `SETTINGS_FILE` | Path to settings JSON file | `/data/settings.json` |

**Optional** (can also be configured via web UI):

| Variable | Description | Default |
|----------|-------------|---------|
| `REGISTRY_URL` | URL of your Docker Registry | *(configured in UI)* |
| `REGISTRY_USERNAME` | Username for registry authentication | *(configured in UI)* |
| `REGISTRY_PASSWORD` | Password for registry authentication | *(configured in UI)* |
| `REGISTRY_STORAGE_PATH` | Path to registry storage (for usage stats) | `/var/lib/registry` |
| `REGISTRY_TIMEOUT` | API request timeout in seconds | `30` |

### Generating a Password Hash

For production, use a password hash instead of plain password:

```python
from werkzeug.security import generate_password_hash
print(generate_password_hash('your-secure-password'))
```

Then set `APP_PASSWORD_HASH` environment variable with the output.

## Registry Configuration

### Enable Tag Deletion

Your Docker Registry must have deletion enabled. Add to your registry's `config.yml`:

```yaml
storage:
  delete:
    enabled: true
```

Or set the environment variable when running the registry:

```bash
docker run -d \
  -e REGISTRY_STORAGE_DELETE_ENABLED=true \
  -p 5000:5000 \
  registry:2
```

### Storage Usage Feature

To use the storage usage feature, mount your registry's data directory:

```yaml
# docker-compose.yml
volumes:
  - /path/to/registry/data:/var/lib/registry:ro
```

## API Endpoints

The application exposes these endpoints:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | List all repositories |
| `/repository/<name>` | GET | List tags for a repository |
| `/repository/<name>/tag/<tag>/delete` | POST | Delete a tag |
| `/settings` | GET/POST | Configure registry connection |
| `/settings/test` | POST | Test registry connection |
| `/storage` | GET | View storage usage |
| `/storage/garbage-collect` | POST | Run garbage collection |
| `/api/health` | GET | Health check (no auth) |
| `/api/repository/<name>/tag/<tag>/digest` | GET | Get tag digest |

## Project Structure

```
registry-editor/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── config.py            # Configuration settings
│   ├── routes.py            # Web routes/endpoints
│   ├── services.py          # Registry API service
│   ├── settings.py          # Settings management
│   ├── templates/           # Jinja2 templates
│   │   ├── base.html
│   │   ├── repositories.html
│   │   ├── tags.html
│   │   ├── settings.html
│   │   ├── storage.html
│   │   └── error.html
│   └── static/
│       ├── css/
│       │   └── style.css
│       └── js/
│           └── main.js
├── wsgi.py                  # WSGI entry point
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

## Security Considerations

1. **Always use HTTPS** in production for both the registry and this application
2. **Change default credentials** before deploying
3. **Use password hashes** instead of plain passwords
4. **Mount registry storage as read-only** when possible
5. **Run as non-root user** (handled by Dockerfile)
6. **Keep dependencies updated** regularly

## Troubleshooting

### "Cannot connect to registry"
- Verify `REGISTRY_URL` is correct and accessible
- Check if the registry requires authentication
- Ensure network connectivity between this app and the registry

### "Authentication failed"
- Verify `REGISTRY_USERNAME` and `REGISTRY_PASSWORD` are correct
- Check if the registry uses a different auth mechanism (token-based)

### "Delete operation not allowed"
- Enable deletion in your registry configuration
- Set `REGISTRY_STORAGE_DELETE_ENABLED=true`

### "Storage information unavailable"
- Mount the registry's data directory to `/var/lib/registry`
- Ensure the path is readable by the application

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- [Docker Registry HTTP API V2](https://docs.docker.com/registry/spec/api/)
- [Flask](https://flask.palletsprojects.com/)
- [Bootstrap 5](https://getbootstrap.com/)
- [Bootstrap Icons](https://icons.getbootstrap.com/)
