# fastapi_app.py
# Run: uvicorn fastapi_app:app --reload

from fastapi import FastAPI, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from fastapi_middleware import StandardMiddleware
from errors_fastapi import api_error

from dotenv import load_dotenv
load_dotenv()

from auth import require_bearer_fastapi, require_strong_auth_fastapi
from database import SessionLocal
from models import User, Product
from schemas import UserCreate, UserPut, UserPatch, ProductCreate

app = FastAPI(title="FastAPI + SQLite Demo")
app.add_middleware(StandardMiddleware)


# Dependency: provide a DB session per request and close it after the request finishes.
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def user_to_dict(u: User) -> dict:
    return {
        "id": u.id,
        "email": u.email,
        "full_name": u.full_name,
        "role_id": u.role_id,
    }

def product_to_dict(p: Product) -> dict:
    return {
        "id" : p.id,
        "name": p.name,
        "price": p.price,
        "category_id": p.category_id,
    }


@app.get("/health")
def health():
    return {"status": "ok"}


# -------- GET --------
@app.get("/users")
def list_users(db: Session = Depends(lambda: SessionLocal())):
    users = db.query(User).order_by(User.id).all()
    return [user_to_dict(u) for u in users]


@app.get("/users/{user_id}")
def get_user(user_id: int, request: Request, db: Session = Depends(lambda: SessionLocal())):
    u = db.get(User, user_id)
    if not u:
        api_error(request, 404, "USER_NOT_FOUND", "User not found")
    return user_to_dict(u)



@app.get("/products")
def list_users(db: Session = Depends(lambda: SessionLocal())):
    products = db.query(Product).order_by(Product.id).all() 
    return [product_to_dict(p) for p in products]


@app.get("/products/{product_id}") 
def get_product(product_id: int, request: Request, db: Session = Depends(lambda: SessionLocal())):
    p = db.get(Product, product_id) 
    if not p: 
        api_error(request, 404, "PRODUCT_NOT_FOUND", "Product not found")
    return product_to_dict(p)


# -------- POST --------
@app.post("/users", status_code=201, dependencies=[Depends(require_bearer_fastapi())])
def create_user(payload: UserCreate, request: Request, db: Session = Depends(lambda: SessionLocal())):
    # Basic uniqueness check for email
    exists = db.query(User).filter(User.email == payload.email).first()
    if exists:
        api_error(request, 409, "EMAIL_EXISTS", "Email already exists")
    
    u = User(email=payload.email, full_name=payload.full_name, role_id=payload.role_id)
    db.add(u)
    db.commit()
    db.refresh(u)
    return user_to_dict(u)

@app.post("/products", status_code=201, dependencies=[Depends(require_bearer_fastapi())])
def create_product(payload: ProductCreate, request: Request, db: Session = Depends(lambda: SessionLocal())):
    # Basic uniqueness check for email
    exists = db.query(Product).filter(Product.name == payload.name).first()
    if exists:
        api_error(request, 409, "PRODUCT_EXISTS", "Product already exists")

    p = Product(name=payload.name, price=payload.price, category_id=payload.category_id)
    db.add(p)
    db.commit()
    db.refresh(p)
    return product_to_dict(p)


# -------- PUT (replace) --------
@app.put("/users/{user_id}", dependencies=[Depends(require_bearer_fastapi())])
def replace_user(user_id: int, payload: UserPut,  request: Request, db: Session = Depends(lambda: SessionLocal())):
    u = db.get(User, user_id)
    if not u:
        api_error(request, 404, "USER_NOT_FOUND", "User not found")

    u.email = payload.email
    u.full_name = payload.full_name
    u.role_id = payload.role_id

    db.commit()
    db.refresh(u)
    return user_to_dict(u)


# -------- PATCH (partial update) --------
@app.patch("/users/{user_id}", dependencies=[Depends(require_bearer_fastapi())])
def patch_user(user_id: int, payload: UserPatch, request: Request, db: Session = Depends(lambda: SessionLocal())):
    u = db.get(User, user_id)
    if not u:
        api_error(request, 404, "USER_NOT_FOUND", "User not found")

    if payload.email is not None:
        u.email = payload.email
    if payload.full_name is not None:
        u.full_name = payload.full_name
    if payload.role_id is not None:
        u.role_id = payload.role_id

    db.commit()
    db.refresh(u)
    return user_to_dict(u)


# -------- DELETE --------
@app.delete("/users/{user_id}", dependencies=[Depends(require_strong_auth_fastapi({"DELETE"}))])
def delete_user(user_id: int, request: Request, db: Session = Depends(lambda: SessionLocal())):
    u = db.get(User, user_id)
    if not u:
        api_error(request, 404, "USER_NOT_FOUND", "User not found")

    db.delete(u)
    db.commit()
    return None
