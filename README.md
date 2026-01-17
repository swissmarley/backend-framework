# Backend Server

This is a complete, working mini-project that uses SQLite + SQLAlchemy as the shared database layer, and exposes the same CRUD API with FastAPI and Flask.

- 8 tables: roles, users, categories, products, orders, order_items, posts, comments

- Seed script creates tables + inserts example data

- Endpoints demonstrate GET, POST, PUT, PATCH, DELETE

## Project structure

```pgsql
backend-framework/
├─ cert_store/
  ├─ clients/
  ├─ issued/
  ├─ allowed_certs.json
├─ frontend-sdk/
  ├─ apiClient.js
  ├─ certUtils.js
├─ .env
├─ requirements.txt
├─ database.py
├─ models.py
├─ schemas.py
├─ seed_db.py
├─ generate_pfx_certs.py
├─ errors_fastapi.py
├─ errors_flask.py
├─ auth.py
├─ fastapi_middleware.py
├─ fastapi_app.py
├─ flask_middleware.py
└─ flask_app.py
```

## Run it

### A) Setup + seed database

```bash
python3 -m venv .venv

# Windows:
.venv\Scripts\activate

# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python3 seed_db.py
```

### B) Run FastAPI


```bash
uvicorn fastapi_app:app --reload
```

### C) Run Flask

```bash
python3 flask_app.py
```


## Quick test examples (works for both FastAPI and Flask)

Replace BASE with http://127.0.0.1:8000 (FastAPI) or http://127.0.0.1:5000 (Flask).

```bash
# GET
curl %BASE%/users

# POST

# With Bearer Token
curl -X POST %BASE%/users \ 
  -H "Authorization: Bearer super-secret-change-me" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"new@example.com\",\"full_name\":\"New User\",\"role_id\":2}"

# With Bearer Token + PFX Certficate with Password
curl -X POST "http://127.0.0.1:8000/users" \
  -H "Authorization: Bearer YOUR_API_TOKEN" \
  -F "pfx_password=PASTE_PASSWORD_HERE" \
  -F "pfx_file=@cert_store/clients/client1.pfx" \
  -F 'email=new@example.com' \
  -F 'full_name=New User' \
  -F 'role_id=2'


# PUT
curl -X PUT %BASE%/users/1 \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"alice+updated@example.com\",\"full_name\":\"Alice Updated\",\"role_id\":1}"

# PATCH
curl -X PATCH %BASE%/users/2 \ 
  -H "Content-Type: application/json" ^
  -d "{\"full_name\":\"Bob Patched\"}"

# DELETE
curl -X DELETE %BASE%/users/3

# With Bearer Token + PFX Certficate with Password
curl -X POST %BASE%/users/{user_id} \
  -H "Authorization: Bearer YOUR_API_TOKEN" \
  -F "pfx_password=PASTE_PASSWORD_HERE" \
  -F "pfx_file=@cert_store/clients/client1.pfx" \
```


## Authenication Methods

### FastAPI

**Bearer Token** => `Depends(require_bearer_fastapi())`

**Bearer Token & Certifcate** => `Depends(require_strong_auth_fastapi())`


### Flask

**Bearer Token** => `Depends(require_bearer_flask())`

**Bearer Token & Certifcate** => `Depends(require_strong_auth_flask())`


# Frontend SDK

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

