# FastAPI Boilerplate

Production-ready FastAPI boilerplate for backend services. Built with modern Python tooling and enterprise-grade best practices.

## Features

- ⚡ **FastAPI** - Modern, fast web framework
- 📦 **UV** - Blazingly fast package manager (10-100x faster than pip/poetry)
- 🏗️ **Netflix Dispatch Pattern** - Scalable domain-based structure
- 🔐 **API Key Authentication** - Production-ready auth middleware
- 📝 **Structured JSON Logging** - Request tracking with UUID
- ✅ **Comprehensive Testing** - Async tests with pytest
- 🎨 **Code Quality** - Ruff (linting + formatting), mypy (type checking)
- 📚 **Auto-generated Docs** - OpenAPI/Swagger UI at `/docs`

## Quick Start

### Prerequisites

- Python 3.12+
- [UV](https://github.com/astral-sh/uv) package manager

### Installation

```bash
# Clone repository
git clone git@github.com:harikrishnan-crayond/fastapi-boilerplate.git
cd fastapi-boilerplate

# Install dependencies (fast!)
uv sync

# Copy environment variables
cp .env.example .env

# Edit .env and set your API_KEY
```

### Running the Application

```bash
# Development (with hot reload)
uv run uvicorn src.main:app --reload

# Production
uv run uvicorn src.main:app --host 0.0.0.0 --port 8000
```

Visit:
- Application: http://localhost:8000
- API Documentation: http://localhost:8000/docs
- Alternative Docs: http://localhost:8000/redoc

### Running Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=src

# Run specific test file
uv run pytest tests/health/test_health.py
```

### Code Quality

```bash
# Format code
uv run ruff format

# Lint code
uv run ruff check --fix

# Type check
uv run mypy src/

# All checks
uv run ruff format && uv run ruff check --fix && uv run mypy src/ && uv run pytest
```

## Project Structure

```
.
├── src/                     # Application code
│   ├── main.py             # FastAPI app entry point
│   ├── config.py           # Configuration management
│   ├── exceptions.py       # Custom exceptions
│   ├── health/             # Health domain (example)
│   │   ├── router.py       # Health endpoints
│   │   └── schemas.py      # Pydantic models
│   └── middleware/         # Middleware components
│       ├── auth.py         # API Key authentication
│       ├── cors.py         # CORS configuration
│       └── logging.py      # Structured logging
├── tests/                  # Test suite (mirrors src/)
│   ├── conftest.py         # Pytest fixtures
│   └── health/             # Health domain tests
├── examples/               # Optional patterns
│   ├── database.py.example         # SQLAlchemy async setup
│   ├── Dockerfile.example          # Production Docker image
│   └── docker-compose.example.yml  # Local development
├── pyproject.toml          # Dependencies & tool config
├── ruff.toml               # Ruff configuration
└── .env.example            # Environment variables template
```

## Adding New Domains

Follow the Netflix Dispatch pattern:

```bash
# Create domain directory
mkdir -p src/users tests/users

# Create domain files
touch src/users/__init__.py
touch src/users/router.py
touch src/users/schemas.py
touch tests/users/__init__.py
touch tests/users/test_users.py
```

**Example domain structure:**
```python
# src/users/schemas.py
from pydantic import BaseModel

class User(BaseModel):
    id: int
    email: str
    name: str

# src/users/router.py
from fastapi import APIRouter
from src.users.schemas import User

router = APIRouter(prefix="/users", tags=["users"])

@router.get("", response_model=list[User])
async def get_users():
    return []

# src/main.py (register router)
from src.users.router import router as users_router
app.include_router(users_router)
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `API_KEY` | Secret key for API authentication | `your-secret-api-key-here` |
| `CORS_ORIGINS` | Comma-separated allowed origins | `http://localhost:3000,http://localhost:8000` |
| `LOG_LEVEL` | Logging level (DEBUG, INFO, WARNING, ERROR) | `INFO` |
| `ENVIRONMENT` | Environment name (development, staging, production) | `development` |

## API Authentication

All endpoints (except `/docs`, `/redoc`, `/openapi.json`) require API Key authentication:

```bash
# Request with API key
curl -H "X-API-Key: your-secret-api-key-here" http://localhost:8000/health

# Response
{"status": "healthy", "version": "1.0.0"}
```

## Optional Features

See `examples/` directory for:
- **Database**: SQLAlchemy async setup with PostgreSQL
- **Docker**: Multi-stage production Dockerfile
- **Docker Compose**: Local development environment

## Development Workflow

1. **Create Feature Branch**
   ```bash
   git checkout -b feature/new-domain
   ```

2. **Add Domain** (follow structure above)

3. **Write Tests**
   ```bash
   uv run pytest tests/your_domain/
   ```

4. **Quality Checks**
   ```bash
   uv run ruff format && uv run ruff check --fix && uv run mypy src/
   ```

5. **Commit & Push**
   ```bash
   git add .
   git commit -m "Add new domain"
   git push origin feature/new-domain
   ```

## Pre-commit Hooks (Optional)

```bash
# Install pre-commit hooks
pip install pre-commit
pre-commit install

# Run manually
pre-commit run --all-files
```

## Learn More

- [BEST_PRACTICES.md](BEST_PRACTICES.md) - Comprehensive patterns and standards
- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [UV Docs](https://docs.astral.sh/uv/)
- [Pydantic Docs](https://docs.pydantic.dev/)

