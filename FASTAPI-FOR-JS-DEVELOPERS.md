# FastAPI for JavaScript Developers

Complete guide for Express.js/Hono.js developers working with FastAPI Python projects.

## 🔄 Workflow Comparison

### **1. Setup & Installation**

**Express.js/Hono.js:**
```bash
npm install
npm run dev
```

**FastAPI:**
```bash
uv sync              # Like npm install (but 10-100x faster!)
uv run uvicorn src.main:app --reload  # Like npm run dev
```

---

### **2. Project Structure**

**Express.js (typical):**
```
src/
├── routes/          # All routes together
│   ├── users.js
│   └── posts.js
├── controllers/
├── middleware/
└── app.js
```

**FastAPI (domain-based - Netflix pattern):**
```
src/
├── users/           # User domain (everything together)
│   ├── router.py    # = routes/users.js
│   ├── schemas.py   # = Zod schemas
│   └── service.py   # = controllers/users.js
├── posts/           # Posts domain
└── main.py          # = app.js
```

---

### **3. Creating Routes**

**Express.js:**
```javascript
// routes/users.js
const express = require('express');
const router = express.Router();

router.get('/users/:id', async (req, res) => {
  const { id } = req.params;
  const user = await getUser(id);
  res.json(user);
});

module.exports = router;
```

**Hono.js:**
```javascript
// routes/users.ts
import { Hono } from 'hono';

const app = new Hono();

app.get('/users/:id', async (c) => {
  const id = c.req.param('id');
  const user = await getUser(id);
  return c.json(user);
});

export default app;
```

**FastAPI:**
```python
# src/users/router.py
from fastapi import APIRouter
from src.users.schemas import UserResponse

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: int):
    user = await get_user(user_id)
    return user  # Auto-validates with Pydantic!
```

**Key difference:** FastAPI auto-validates types (`user_id: int`) - no manual parsing needed!

---

### **4. Request Validation (Zod vs Pydantic)**

**Express.js + Zod:**
```javascript
const { z } = require('zod');

const UserSchema = z.object({
  email: z.string().email(),
  name: z.string().min(1),
  age: z.number().min(18)
});

router.post('/users', async (req, res) => {
  const data = UserSchema.parse(req.body);  // Manual validation
  const user = await createUser(data);
  res.json(user);
});
```

**FastAPI:**
```python
# src/users/schemas.py (like your Zod file)
from pydantic import BaseModel, EmailStr, Field

class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=1)
    age: int = Field(..., ge=18)

# src/users/router.py
@router.post("", response_model=UserResponse)
async def create_user(user: UserCreate):  # ✨ Auto-validates!
    new_user = await create_user_in_db(user)
    return new_user
```

**Pydantic = Python's Zod** (built into FastAPI)

---

### **5. Middleware**

**Express.js:**
```javascript
// middleware/auth.js
const authMiddleware = (req, res, next) => {
  const apiKey = req.headers['x-api-key'];
  if (!apiKey || apiKey !== process.env.API_KEY) {
    return res.status(401).json({ error: 'Unauthorized' });
  }
  next();
};

app.use(authMiddleware);
```

**FastAPI:**
```python
# src/middleware/auth.py
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        api_key = request.headers.get("X-API-Key")
        if not api_key or api_key != settings.API_KEY:
            return JSONResponse(
                status_code=401,
                content={"detail": "Unauthorized"}
            )
        return await call_next(request)

# src/main.py
app.add_middleware(APIKeyMiddleware)  # Like app.use()
```

---

### **6. Environment Variables**

**Express.js:**
```javascript
// .env
API_KEY=secret

// app.js
require('dotenv').config();
const apiKey = process.env.API_KEY;
```

**FastAPI:**
```python
# .env
API_KEY=secret

# src/config.py
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv(override=True)

class Settings(BaseSettings):
    API_KEY: str
    CORS_ORIGINS: str
    LOG_LEVEL: str = "INFO"

settings = Settings()  # Auto-loads from .env!
```

---

### **7. Error Handling**

**Express.js:**
```javascript
app.use((err, req, res, next) => {
  res.status(500).json({ error: err.message });
});

// Custom errors
class NotFoundError extends Error {
  constructor(message) {
    super(message);
    this.statusCode = 404;
  }
}
```

**FastAPI:**
```python
# src/exceptions.py
from fastapi import Request
from fastapi.responses import JSONResponse

class AppException(Exception):
    def __init__(self, message: str, code: str = "APP_ERROR"):
        self.message = message
        self.code = code

# Exception handler
async def app_exception_handler(request: Request, exc: AppException):
    return JSONResponse(
        status_code=400,
        content={"error": {"message": exc.message, "code": exc.code}}
    )

# src/main.py
app.add_exception_handler(AppException, app_exception_handler)
```

---

### **8. Dependency Injection**

**Express.js:**
```javascript
// Manual dependency passing
const getUser = (req, res) => {
  const db = req.app.get('db');  // Or global import
  const user = await db.users.findOne(req.params.id);
  res.json(user);
};
```

**FastAPI:**
```python
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@router.get("/{user_id}")
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db)  # ✨ Auto-injected!
):
    user = await db.get(User, user_id)
    return user
```

---

## 🎯 **Command Comparison**

| Task | Express.js/Hono.js | FastAPI |
|------|-------------------|---------|
| Install deps | `npm install` | `uv sync` |
| Add dependency | `npm install fastify` | `uv add fastapi` |
| Dev server | `npm run dev` | `uv run uvicorn src.main:app --reload` |
| Run tests | `npm test` | `uv run pytest` |
| Lint/Format | `npm run lint` | `uv run ruff check --fix` |
| Format code | `npm run format` | `uv run ruff format` |
| Type check | `npm run typecheck` | `uv run mypy src/` |
| Build | `npm run build` | N/A (Python is interpreted) |

---

## 📦 **Package Management**

**npm/yarn:**
```bash
npm install express cors dotenv
npm install -D jest @types/node

# package.json
{
  "dependencies": {
    "express": "^4.18.0"
  },
  "devDependencies": {
    "jest": "^29.0.0"
  }
}
```

**UV (Python):**
```bash
uv add fastapi uvicorn pydantic
uv add --dev pytest mypy ruff

# pyproject.toml
[project]
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.32.0"
]

[dependency-groups]
dev = [
    "pytest>=8.3.0",
    "mypy>=1.13.0"
]
```

---

## 🧪 **Testing**

**Jest/Vitest:**
```javascript
const request = require('supertest');

describe('GET /users', () => {
  it('should return 200', async () => {
    const res = await request(app).get('/users');
    expect(res.status).toBe(200);
    expect(res.body).toHaveLength(0);
  });
});
```

**pytest (Python):**
```python
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_get_users(client):
    response = await client.get("/users")
    assert response.status_code == 200
    assert len(response.json()) == 0
```

---

## 🚀 **Adding a New Feature (Step-by-Step)**

### **Example: Creating a Users Domain**

**1. Create folder structure:**
```bash
mkdir -p src/users tests/users
touch src/users/__init__.py tests/users/__init__.py
```

**2. Create schemas (like Zod):**
```python
# src/users/schemas.py
from pydantic import BaseModel, EmailStr

class UserBase(BaseModel):
    email: EmailStr
    name: str

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: int

    class Config:
        from_attributes = True  # For ORM models
```

**3. Create router (like Express routes):**
```python
# src/users/router.py
from fastapi import APIRouter
from src.users.schemas import UserCreate, UserResponse

router = APIRouter(prefix="/users", tags=["users"])

@router.get("", response_model=list[UserResponse])
async def get_users():
    """Get all users."""
    return []

@router.post("", response_model=UserResponse, status_code=201)
async def create_user(user: UserCreate):
    """Create a new user."""
    # Business logic here
    return UserResponse(id=1, email=user.email, name=user.name)

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: int):
    """Get user by ID."""
    # Business logic here
    return UserResponse(id=user_id, email="user@example.com", name="John Doe")
```

**4. Register router (like app.use()):**
```python
# src/main.py
from src.users.router import router as users_router

app.include_router(users_router)
```

**5. Create tests:**
```python
# tests/users/test_users.py
import pytest

@pytest.mark.asyncio
async def test_get_users(client):
    response = await client.get("/users")
    assert response.status_code == 200

@pytest.mark.asyncio
async def test_create_user(client):
    response = await client.post("/users", json={
        "email": "test@example.com",
        "name": "Test User",
        "password": "secret123"
    })
    assert response.status_code == 201
    assert response.json()["email"] == "test@example.com"
```

**6. Check docs:**
Visit http://localhost:8000/docs - your new endpoints are automatically documented!

---

## 💡 **Key Differences**

### **1. Type Safety**

**JavaScript/TypeScript:**
- Runtime: No type checking (JS) or compiled away (TS)
- Need manual validation (Zod, Joi, etc.)

**Python/FastAPI:**
- Runtime: Types validated at runtime by Pydantic
- Auto type conversion (`"123"` → `123` for `int`)
- Auto validation errors with clear messages

### **2. Async/Await**

**JavaScript:**
```javascript
// Always async
async function getUser(id) {
  return await db.query('SELECT * FROM users WHERE id = ?', [id]);
}
```

**Python:**
```python
# Can be sync or async
async def get_user(id: int):
    return await db.execute(select(User).where(User.id == id))

# Sync also works
def get_user_sync(id: int):
    return db.query(User).filter_by(id=id).first()
```

### **3. OpenAPI Documentation**

**Express.js:**
- Need swagger-jsdoc or similar
- Manual annotation

**FastAPI:**
- ✨ **Automatic** from type hints
- Interactive UI at `/docs`
- No extra work needed!

---

## 📚 **Learning Resources**

**For JS developers new to Python:**
1. Python basics: https://docs.python.org/3/tutorial/
2. FastAPI tutorial: https://fastapi.tiangolo.com/tutorial/
3. Pydantic docs: https://docs.pydantic.dev/

**Boilerplate-specific:**
- README.md - Quick start guide
- BEST_PRACTICES.md - Comprehensive patterns
- examples/ - Optional integrations (Docker, Database)

---

## 🎯 **Quick Reference**

```bash
# Setup
cd ~/crayond/python-fastapi-boilerplate
uv sync                              # Install dependencies
cp .env.example .env                 # Setup environment

# Development
uv run uvicorn src.main:app --reload # Start dev server (http://localhost:8000)
uv run pytest                        # Run tests
uv run ruff format                   # Format code
uv run ruff check --fix              # Lint and fix
uv run mypy src/                     # Type check

# Adding features
mkdir -p src/domain_name tests/domain_name
# Create router.py, schemas.py
# Register in main.py

# Check results
# Visit http://localhost:8000/docs for auto-generated API docs!
```

---

## 🔥 **Pro Tips for JS Developers**

1. **Use the docs UI:** http://localhost:8000/docs is your best friend - try endpoints directly!

2. **Type hints are your friend:**
   ```python
   def get_user(id: int) -> User:  # Clear types, auto-validated!
   ```

3. **Pydantic > Manual validation:**
   ```python
   # Instead of manual checks
   if not user.email or '@' not in user.email:
       raise ValueError("Invalid email")

   # Use Pydantic
   class User(BaseModel):
       email: EmailStr  # Auto-validates!
   ```

4. **Async is optional:** Both work fine in FastAPI
   ```python
   @router.get("/users")
   async def get_users():  # Async
       ...

   @router.get("/users")
   def get_users():  # Sync - also OK!
       ...
   ```

5. **Auto-reload is amazing:** Just save files, server restarts automatically

---

**Need help?** Check the BEST_PRACTICES.md in the boilerplate for comprehensive guides!
