# Best Practices & Standards

Comprehensive guide for building production-ready FastAPI applications.

## Table of Contents

1. [Project Structure](#project-structure)
2. [FastAPI Patterns](#fastapi-patterns)
3. [Pydantic Patterns](#pydantic-patterns)
4. [Code Quality](#code-quality)
5. [Testing](#testing)
6. [Security](#security)
7. [Logging](#logging)
8. [Database Integration](#database-integration)
9. [Docker Deployment](#docker-deployment)
10. [Performance](#performance)

---

## Project Structure

### Netflix Dispatch Pattern (Domain-Based)

✅ **DO**: Organize by domain/feature
```
src/
├── users/          # User domain
│   ├── router.py
│   ├── schemas.py
│   ├── models.py   (if using DB)
│   ├── service.py  (business logic)
│   └── dependencies.py
├── posts/          # Posts domain
└── auth/           # Auth domain
```

❌ **DON'T**: Organize by file type
```
src/
├── routers/        # All routers together
├── schemas/        # All schemas together
└── models/         # All models together
```

**Why?** Domain-based structure scales better and keeps related code together.

### Domain File Responsibilities

- **router.py**: HTTP endpoints (thin layer, delegate to service)
- **schemas.py**: Pydantic models for request/response validation
- **models.py**: Database models (SQLAlchemy)
- **service.py**: Business logic (keep routers clean)
- **dependencies.py**: Dependency injection functions
- **exceptions.py**: Domain-specific exceptions

---

## FastAPI Patterns

### 1. Async/Await

✅ **DO**: Use async for I/O operations
```python
@router.get("/users/{user_id}")
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()
```

❌ **DON'T**: Use sync when you have async operations
```python
def get_user(user_id: int):  # Blocks event loop
    return requests.get(f"api/users/{user_id}")
```

### 2. Dependency Injection

✅ **DO**: Use FastAPI dependencies
```python
async def get_current_user(token: str = Depends(oauth2_scheme)):
    return decode_token(token)

@router.get("/me")
async def me(user: User = Depends(get_current_user)):
    return user
```

### 3. Router Organization

✅ **DO**: Use router prefixes and tags
```python
router = APIRouter(prefix="/users", tags=["users"])

@router.get("")  # Results in /users
async def list_users():
    pass

@router.get("/{user_id}")  # Results in /users/{user_id}
async def get_user(user_id: int):
    pass
```

### 4. Response Models

✅ **DO**: Always specify response models
```python
@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: int):
    return user  # Automatically validated & serialized
```

---

## Pydantic Patterns

### 1. Model Configuration

✅ **DO**: Use ConfigDict for model settings
```python
from pydantic import BaseModel, ConfigDict

class User(BaseModel):
    id: int
    email: str

    model_config = ConfigDict(
        populate_by_name=True,  # Allow alias usage
        from_attributes=True,    # For ORM models
        json_schema_extra={      # OpenAPI examples
            "example": {
                "id": 1,
                "email": "user@example.com"
            }
        }
    )
```

### 2. Field Validation & Aliases

✅ **DO**: Use Field for validation and aliases
```python
from pydantic import BaseModel, Field

class UserCreate(BaseModel):
    email: str = Field(..., description="User email address")
    full_name: str = Field(..., alias="fullName", min_length=1)
    age: int = Field(..., ge=0, le=150)
```

### 3. Request/Response Separation

✅ **DO**: Separate request and response models
```python
class UserCreate(BaseModel):  # Request (no id)
    email: str
    name: str

class UserResponse(BaseModel):  # Response (with id)
    id: int
    email: str
    name: str
```

---

## Code Quality

### Ruff (Linting + Formatting)

```bash
# Format code
ruff format

# Check for issues
ruff check

# Auto-fix issues
ruff check --fix
```

**Configuration** (ruff.toml):
- Line length: 100 (modern standard)
- Target: Python 3.12+
- Rules: E (errors), F (pyflakes), I (import sorting)

### Mypy (Type Checking)

```bash
mypy src/
```

✅ **DO**: Use type hints
```python
from typing import Optional

async def get_user(user_id: int) -> Optional[User]:
    return await db.get(User, user_id)
```

### Pre-commit Hooks

Optional but recommended for teams:
```bash
pip install pre-commit
pre-commit install
```

---

## Testing

### Async Testing with pytest

```python
import pytest
from httpx import AsyncClient, ASGITransport

@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac

@pytest.mark.asyncio
async def test_create_user(client):
    response = await client.post("/users", json={...})
    assert response.status_code == 201
```

### Test Organization

- Mirror src/ structure in tests/
- One test file per router file
- Use fixtures for common setup
- Test happy path + error cases

### Coverage

```bash
pytest --cov=src --cov-report=html
```

Aim for 80%+ coverage on critical business logic.

---

## Security

### 1. API Key Authentication

Current implementation (X-API-Key header):
```python
# middleware/auth.py
class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        api_key = request.headers.get("X-API-Key")
        if not api_key or api_key != settings.API_KEY:
            raise HTTPException(status_code=401)
        return await call_next(request)
```

### 2. CORS Configuration

✅ **DO**: Be specific with CORS origins
```python
# Production
CORS_ORIGINS=https://app.example.com,https://api.example.com

# Development
CORS_ORIGINS=http://localhost:3000,http://localhost:8000
```

❌ **DON'T**: Use wildcard in production
```python
allow_origins=["*"]  # Dangerous!
```

### 3. Input Validation

Pydantic handles most validation automatically:
```python
class UserCreate(BaseModel):
    email: EmailStr  # Validates email format
    password: str = Field(..., min_length=8)
    age: int = Field(..., ge=18, le=150)
```

### 4. Environment Variables

- ✅ Never commit `.env` files
- ✅ Use `.env.example` as template
- ✅ Validate required variables at startup
- ❌ Never hardcode secrets

---

## Logging

### Structured JSON Logging (Current Implementation)

Production-ready logging with request tracking:

```python
# Output
{"timestamp": 1234567890, "request_id": "uuid", "method": "GET", "path": "/users", "status_code": 200, "duration_ms": 45.2}
```

**Benefits**:
- ✅ Machine-readable (CloudWatch, DataDog, ELK)
- ✅ Queryable fields
- ✅ Request tracking with UUID
- ✅ Performance monitoring

**Levels**: DEBUG, INFO, WARNING, ERROR, CRITICAL

### Alternative: Loguru (Development-Friendly)

For local development or POCs, consider [loguru](https://github.com/Delgan/loguru):

```python
# Install
uv add loguru

# Usage
from loguru import logger

logger.info("User created: {user_id}", user_id=123)
logger.warning("High latency detected")
logger.error("Database connection failed")
```

**Benefits**:
- ✅ Beautiful colored console output
- ✅ Zero configuration
- ✅ Automatic formatting
- ✅ Great developer experience

**Trade-off**: Less suitable for production monitoring (not structured JSON).

**When to use**:
- Structured JSON → Production (CloudWatch/monitoring tools)
- Loguru → Local development/debugging/POCs

---

## Database Integration

### SQLAlchemy Async Pattern

See `examples/database.py.example` for complete setup.

**Key Patterns**:

1. **Async Engine & Sessions**
```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

engine = create_async_engine(
    "postgresql+asyncpg://user:pass@localhost/db",
    pool_pre_ping=True,
    pool_size=10,
)
```

2. **Dependency Injection**
```python
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

3. **Repository Pattern**
```python
class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: int) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()
```

4. **Migrations with Alembic**
```bash
uv add alembic
alembic init alembic
alembic revision --autogenerate -m "Create users table"
alembic upgrade head
```

---

## Docker Deployment

### Multi-Stage Build

See `examples/Dockerfile.example` for complete Dockerfile.

**Benefits**:
- ✅ Smaller image size (only runtime dependencies)
- ✅ Faster builds (layer caching)
- ✅ UV-based installation (fast!)

```dockerfile
# Builder stage
FROM python:3.12-slim as builder
RUN pip install uv
COPY pyproject.toml ./
RUN uv sync --frozen

# Runtime stage
FROM python:3.12-slim
COPY --from=builder /app/.venv /app/.venv
COPY src/ ./src/
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0"]
```

### Docker Compose (Local Development)

See `examples/docker-compose.example.yml` for setup with PostgreSQL.

```bash
docker-compose up -d
docker-compose logs -f api
docker-compose down
```

---

## Performance

### 1. Connection Pooling

For database connections:
```python
create_async_engine(
    DATABASE_URL,
    pool_size=10,      # Connections in pool
    max_overflow=20,   # Additional connections when pool full
    pool_pre_ping=True # Check connection health
)
```

### 2. Response Caching

For expensive operations:
```python
from functools import lru_cache

@lru_cache(maxsize=100)
def get_expensive_data(key: str):
    # Cached result
    return expensive_operation(key)
```

### 3. Background Tasks

For non-blocking operations:
```python
from fastapi import BackgroundTasks

async def send_email(email: str):
    # Send email logic
    pass

@router.post("/users")
async def create_user(
    user: UserCreate,
    background_tasks: BackgroundTasks
):
    # Create user immediately
    new_user = await create_user_in_db(user)

    # Send welcome email in background
    background_tasks.add_task(send_email, user.email)

    return new_user
```

### 4. Gzip Compression

```python
from fastapi.middleware.gzip import GZipMiddleware

app.add_middleware(GZipMiddleware, minimum_size=1000)
```

### 5. Pagination

Always paginate large result sets:
```python
class PaginatedResponse(BaseModel):
    items: list[User]
    total: int
    page: int
    page_size: int

@router.get("/users", response_model=PaginatedResponse)
async def list_users(page: int = 1, page_size: int = 20):
    offset = (page - 1) * page_size
    # Query with offset and limit
    return paginated_data
```

---

## Additional Resources

- [FastAPI Best Practices](https://fastapi.tiangolo.com/tutorial/)
- [Pydantic Documentation](https://docs.pydantic.dev/)
- [SQLAlchemy Async](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [Python Type Hints](https://docs.python.org/3/library/typing.html)
- [12-Factor App](https://12factor.net/)
