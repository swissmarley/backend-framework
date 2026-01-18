# Backend Server

Mini backend framework with a **shared SQLAlchemy DB layer** and the **same CRUD API** exposed via **FastAPI** and **Flask**.

- DB: **SQLite by default** (optional connectors for PostgreSQL / MySQL / MS SQL Server)
- Tables (8): `roles, users, categories, products, orders, order_items, posts, comments`
- Includes **seed script** + **3 auth modes** per endpoint:
  - Public (no auth)
  - **Bearer token**
  - **Bearer token + PFX certificate + password** (strong auth)

## Project structure

```text
backend-server/
├─ requirements.txt
├─ .env
├─ database.py
├─ models.py
├─ schemas.py
├─ seed_db.py
├─ generate_pfx_certs.py
├─ auth.py
├─ middleware.py
├─ flask_middleware.py
├─ fastapi_app.py
└─ flask_app.py
```

## Run it

### A) Setup + seed database

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Create DB + seed demo data
python3 seed_db.py
```

### B) (Optional) Generate PFX certificates for strong auth

```bash
python3 generate_pfx_certs.py
```

### C) Run FastAPI

```bash
uvicorn fastapi_app:app --reload --port 8000
```

Swagger UI:
- http://127.0.0.1:8000/docs

### D) Run Flask

```bash
python3 flask_app.py
```

Flask base URL:
- http://127.0.0.1:5000

## Quick test examples (FastAPI or Flask)

Set `BASE`:
- FastAPI: `http://127.0.0.1:8000`
- Flask: `http://127.0.0.1:5000`

### GET (public or bearer depending on your route settings)
```bash
curl $BASE/users
```

### POST with Bearer token
```bash
curl -X POST $BASE/users   -H "Authorization: Bearer super-secret-change-me"   -H "Content-Type: application/json"   -d '{"email":"new@example.com","full_name":"New User","role_id":2}'
```

### POST with Bearer token + PFX (multipart)
```bash
curl -X POST "$BASE/users"   -H "Authorization: Bearer super-secret-change-me"   -F "pfx_password=PASTE_PASSWORD_HERE"   -F "pfx_file=@cert_store/clients/client1.pfx"   -F 'email=new@example.com'   -F 'full_name=New User'   -F 'role_id=2'
```

### DELETE with Bearer token + PFX (recommended: headers/base64 for DELETE)
```bash
PFX_B64=$(python3 -c "import base64;print(base64.b64encode(open('cert_store/clients/client1.pfx','rb').read()).decode())")

curl -X DELETE "$BASE/users/3"   -H "Authorization: Bearer super-secret-change-me"   -H "X-Client-Pfx: $PFX_B64"   -H "X-Client-Pfx-Password: PASTE_PASSWORD_HERE"
```
