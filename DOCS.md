# Backend Framework Documentation 

This repository is a simple backend “framework” that lets backend developers:
- Use **one shared database layer** (SQLAlchemy) with **SQLite / PostgreSQL / MySQL / MS SQL Server**
- Expose APIs using **FastAPI** and/or **Flask**
- Build CRUD endpoints quickly with a consistent pattern
- Apply **3 authentication levels** per endpoint:
  1) **none**
  2) **bearer token**
  3) **bearer token + PFX certificate + password** (strong auth)

---

## 1) Project structure

```pgsql
webserver_sql_demo/
├─ requirements.txt
├─ .env
├─ database.py
├─ models.py
├─ schemas.py
├─ seed_db.py
├─ generate_pfx_certs.py
├─ auth.py
├─ errors_fastapi.py
├─ errors_flask.py
├─ middleware.py
├─ flask_middleware.py
├─ fastapi_app.py
└─ flask_app.py
```


---

## 2) Installation and setup

### 2.1 Create and activate a virtual environment

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2.2 Install dependencies

```bash
pip install -r requirements.txt
```

## 3) Environment variables (.env)

Create a .env file in the project root:

```env
# One or multiple API keys for Bearer auth
API_TOKENS=tokenA-123,tokenB-456
# Optional single token also accepted
API_TOKEN=singleToken-000

# Certificate store for strong auth (PFX allowlist)
CERT_STORE_DIR=./cert_store
```


## 4) Database setup and switching connectors

### 4.1 Database configuration (database.py)

All database engines are defined as connector functions:

- `sqlite_engine(db_path)`

- `postgres_engine(user, password, host, port, db_name)`

- `mysql_engine(user, password, host, port, db_name)`

- `mssql_engine(user, password, host, port, db_name)`

To switch databases:

1. Open `database.py`

2. Comment/uncomment the `engine = ...` block you want

3. Keep the rest unchanged (SessionLocal/Base stays the same)

Example (SQLite default):
```python
engine = sqlite_engine("./app.db")
```

Example (PostgreSQL):
```python
engine = postgres_engine(
    user="postgres",
    password="your_password",
    host="localhost",
    port=5432,
    db_name="your_db"
)
```

**Drivers**: PostgreSQL uses `psycopg`, MySQL uses `PyMySQL`, MSSQL uses `pyodbc` (plus an OS ODBC driver).


## 5) Define your database tables (models.py)

`models.py` is where you define your SQLAlchemy ORM models (tables).

### 5.1 Rules / conventions

- Each table is a Python class inheriting from `Base`

- Each column uses `mapped_column(...)`

- Use relationships for foreign keys when needed

- Keep naming consistent and simple `(__tablename__ in snake_case)`

### 5.2 Example: create a new table

Add a new model:
```python
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from database import Base

class ApiClient(Base):
    __tablename__ = "api_clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
```

### 5.3 Create tables in DB

Tables are created by running the seed script (or manually calling `Base.metadata.create_all`):

```bash
python seed_db.py
```

In this framework, `seed_db.py` drops and recreates tables for demo environments. For production, remove `drop_all()`.


## 6) Define request schemas for CRUD (schemas.py)

schemas.py defines Pydantic models for validating request bodies in FastAPI.

### 6.1 Rules / conventions

- For each entity:

    - `EntityCreate` for POST body

    - `EntityPut` for full replacement (PUT)

    - `EntityPatch` for partial update (PATCH)

- Use optional fields only in PATCH schemas


### 6.2 Example: schemas for `ApiClient`

```python
from pydantic import BaseModel, Field
from typing import Optional

class ApiClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)

class ApiClientPut(BaseModel):
    name: str = Field(min_length=1, max_length=120)

class ApiClientPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
```

## 7) Seed data (`seed_db.py`)

`seed_db.py` creates tables and inserts demo data.

### 7.1 Run seed

```bash
python seed_db.py
```

This will:

- drop all tables

- recreate them

- insert demo rows


## 8) Authentication levels (3 types)

This backend supports 3 levels of authentication per endpoint:

### 8.1 No authentication

No extra dependencies or decorators.

### 8.2 Bearer token only

Integration on Endpoint:

- **FastAPI** => `Depends(require_bearer_fastapi())`

- **Flask** => `Depends(require_bearer_flask())`


Client sends:
```makefile
Authorization: Bearer <token>
```


### 8.3 Strong auth: Bearer + PFX certificate + password

Integration on endpoint:

- **FastAPI** => `Depends(require_strong_auth_fastapi())`

- **Flask** => `Depends(require_strong_auth_flask())`

Client sends:

- Bearer token header

- plus PFX via:

    - Headers:

        - `X-Client-Pfx: <base64 of .pfx>`

        - `X-Client-Pfx-Password: <password>`

    - OR multipart (mostly useful for POST, not DELETE):

        - file field `pfx_file`

        - text field `pfx_password`

For DELETE, prefer **headers mode** (DELETE bodies can be unreliable).


## 9) Certificate generation and allowlist (strong auth)

### 9.1 Generate certificates

```bash
python generate_pfx_certs.py
```

This creates:

- `cert_store/clients/*.pfx`

- `cert_store/allowed_certs.json` ✅ server reads this

- `cert_store/issued/*_credentials.txt` (contains client password; store securely)


### 9.2 Server verification

On protected endpoints, the backend:

1. Validates Bearer token

2. Decrypts PFX with given password

3. Computes cert fingerprint

4. Checks fingerprint + password hash in `allowed_certs.json`


## 10) Middleware

### 10.1 FastAPI middleware (middleware.py)

Adds:

- `X-Request-Id`

- security headers

- consistent fallback error response for unhandled exceptions

Register in `fastapi_app.py`:
```python
from middleware import StandardMiddleware
app.add_middleware(StandardMiddleware)
```

### 10.2 Flask middleware (flask_middleware.py)

Flask equivalent using:

- `before_request`

- `after_request`

- `errorhandler`

Register in `flask_app.py`:
```python
from flask_middleware import register_middleware
register_middleware(app)
```


## 11) Consistent error responses (FastAPI + Flask)

### 11.1 FastAPI error helper (errors_fastapi.py)

Usage pattern:

1. Add `request: Request` to your endpoint

2. Call `api_error(request, status, code, message)` when needed

Example:
```python
from fastapi import Request
from errors_fastapi import api_error

@app.get("/users/{user_id}")
def get_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        api_error(request, 404, "USER_NOT_FOUND", "User not found")
    return user_to_dict(u)
```

### 11.2 Flask error helper (errors_flask.py)

Usage pattern:

- return `api_error(status, code, message)`

Example:
```python
from errors_flask import api_error

@app.get("/users/<int:user_id>")
def get_user(user_id: int):
    db = SessionLocal()
    try:
        u = db.get(User, user_id)
        if not u:
            return api_error(404, "USER_NOT_FOUND", "User not found")
        return jsonify(user_to_dict(u))
    finally:
        db.close()
```


## 12) Creating endpoints

You can expose the same entity in FastAPI and Flask.

### 12.1 FastAPI endpoint template (CRUD)

**Example: `ApiClient` CRUD**
```python
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from models import ApiClient
from schemas import ApiClientCreate, ApiClientPut, ApiClientPatch
from database import SessionLocal
from errors_fastapi import api_error
from auth import require_bearer_fastapi, require_strong_auth_fastapi

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def to_dict(x: ApiClient):
    return {"id": x.id, "name": x.name}

@app.get("/api-clients", dependencies=[Depends(require_bearer_fastapi())])
def list_clients(db: Session = Depends(get_db)):
    items = db.query(ApiClient).order_by(ApiClient.id).all()
    return [to_dict(i) for i in items]

@app.post("/api-clients", dependencies=[Depends(require_strong_auth_fastapi({"POST"}))], status_code=201)
def create_client(payload: ApiClientCreate, request: Request, db: Session = Depends(get_db)):
    item = ApiClient(name=payload.name)
    db.add(item)
    db.commit()
    db.refresh(item)
    return to_dict(item)

@app.put("/api-clients/{client_id}", dependencies=[Depends(require_strong_auth_fastapi({"PUT"}))])
def replace_client(client_id: int, payload: ApiClientPut, request: Request, db: Session = Depends(get_db)):
    item = db.get(ApiClient, client_id)
    if not item:
        api_error(request, 404, "CLIENT_NOT_FOUND", "Client not found")
    item.name = payload.name
    db.commit()
    db.refresh(item)
    return to_dict(item)

@app.patch("/api-clients/{client_id}", dependencies=[Depends(require_strong_auth_fastapi({"PATCH"}))])
def patch_client(client_id: int, payload: ApiClientPatch, request: Request, db: Session = Depends(get_db)):
    item = db.get(ApiClient, client_id)
    if not item:
        api_error(request, 404, "CLIENT_NOT_FOUND", "Client not found")
    if payload.name is not None:
        item.name = payload.name
    db.commit()
    db.refresh(item)
    return to_dict(item)

@app.delete("/api-clients/{client_id}", dependencies=[Depends(require_strong_auth_fastapi({"DELETE"}))], status_code=204)
def delete_client(client_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(ApiClient, client_id)
    if not item:
        api_error(request, 404, "CLIENT_NOT_FOUND", "Client not found")
    db.delete(item)
    db.commit()
    return None
```

**Auth mapping example:**

- `GET` uses bearer

- mutating methods use **strong auth**


### 12.2 Flask endpoint template (CRUD)

```python
from flask import request, jsonify
from sqlalchemy.orm import Session
from database import SessionLocal
from models import ApiClient
from errors_flask import api_error
from auth import require_bearer_flask, require_strong_auth_flask

def to_dict(x: ApiClient):
    return {"id": x.id, "name": x.name}

@app.get("/api-clients")
@require_bearer_flask()
def list_clients():
    db: Session = SessionLocal()
    try:
        items = db.query(ApiClient).order_by(ApiClient.id).all()
        return jsonify([to_dict(i) for i in items])
    finally:
        db.close()

@app.post("/api-clients")
@require_strong_auth_flask({"POST"})
def create_client():
    db: Session = SessionLocal()
    try:
        payload = request.get_json(force=True)
        name = payload.get("name")
        if not name:
            return api_error(400, "VALIDATION_ERROR", "name is required")

        item = ApiClient(name=name)
        db.add(item)
        db.commit()
        db.refresh(item)
        return jsonify(to_dict(item)), 201
    finally:
        db.close()

@app.delete("/api-clients/<int:client_id>")
@require_strong_auth_flask({"DELETE"})
def delete_client(client_id: int):
    db: Session = SessionLocal()
    try:
        item = db.get(ApiClient, client_id)
        if not item:
            return api_error(404, "CLIENT_NOT_FOUND", "Client not found")

        db.delete(item)
        db.commit()
        return ("", 204)
    finally:
        db.close()
```

## 13) Start the servers

### 13.1 Start FastAPI

```bash
source .venv/bin/activate
uvicorn fastapi_app:app --reload --port 8000
```

Open Swagger UI:

- `http://127.0.0.1:8000/docs`


### 13.2 Start Flask

```bash
source .venv/bin/activate
python3 flask_app.py
```

Flask base URL:

- `http://127.0.0.1:5000`


### 13.3 Start both at once

```bash
./start.sh
```

## 14) Testing requests

### 14.1 Bearer-only request

```bash
curl -H "Authorization: Bearer tokenA-123" http://127.0.0.1:8000/users
```


### 14.2 Strong auth request (headers mode)

Convert a PFX to base64:
```bash
PFX_B64=$(python -c "import base64;print(base64.b64encode(open('cert_store/clients/client1.pfx','rb').read()).decode())")
```

Call a secure endpoint:
```bash
curl -X DELETE http://127.0.0.1:8000/users/3 \
  -H "Authorization: Bearer tokenA-123" \
  -H "X-Client-Pfx: $PFX_B64" \
  -H "X-Client-Pfx-Password: <paste_password_here>"
```


## 15) Recommended patterns / best practices

- Use **bearer auth** for all non-public endpoints

- Use **strong auth** only on sensitive endpoints (DELETE, admin actions)

- Prefer **headers mode** for strong auth on DELETE

- Avoid storing plaintext passwords. The allowlist stores **hashed password** + salt.



## 16) Developer checklist for adding a new resource

1. **Add model** in `models.py`

2. **Add schemas** in `schemas.py` (Create/Put/Patch)

3. Run `python seed_db.py` (dev) to rebuild schema + data

4. Create endpoints in:

    - `fastapi_app.py` (use Depends + Pydantic)

    - `flask_app.py` (use decorators + manual JSON parsing)

5. Decide auth per endpoint:

    - none / bearer / strong

6. Use consistent errors:

    - FastAPI: `api_error(request, ...)`

    - Flask: `return api_error(...)`


## 17) Frontend SDK

## Frontend usage examples

**Setup once**

```js
import { createApiClient } from "./frontend-sdk/apiClient.js";
import { fileToBase64 } from "./frontend-sdk/certUtils.js";

const localStorage = {
  getItem: () => "YOUR_API_KEY_HERE", 
  setItem: () => {},
};

let pfxBase64 = null;
let pfxPassword = null;

export const api = createApiClient({
  baseUrl: "http://127.0.0.1:8000",
  getToken: async () => localStorage.getItem("API_TOKEN"),
  strongAuthProvider: async () => ({ pfxBase64, pfxPassword }),
});

export async function setCertificate(file, password) {
  pfxBase64 = await fileToBase64(file);
  pfxPassword = password;
}
```

### Public endpoint (no auth)

```js
const publicData = await api.get("/health", { auth: "none" });
```

### Bearer-only endpoint

```js
const users = await api.get("/users", { auth: "bearer" });
```

### Strong endpoint (Bearer + PFX)

```js
await api.del("/users/11", { auth: "strong" });
```

