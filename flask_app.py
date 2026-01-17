# flask_app.py
# Run: python flask_app.py
# Flask will start at http://127.0.0.1:5000

from flask import Flask, request, jsonify
from sqlalchemy.orm import Session

from dotenv import load_dotenv
load_dotenv()

from flask_middleware import register_middleware
from errors_flask import api_error
from auth import require_bearer_flask, require_strong_auth_flask
from database import SessionLocal
from models import User, Product

app = Flask(__name__)
register_middleware(app)

def user_to_dict(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role_id": u.role_id}

def product_to_dict(p: Product) -> dict:
    return {"id": p.id, "name": p.name, "price": p.price, "category_id": p.category_id}


def get_db() -> Session:
    # Simple approach: create a new session for each request handler.
    # For larger apps you may want a more advanced per-request session management.
    return SessionLocal()


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


# -------- GET --------
@app.get("/users")
def list_users():
    db: Session = SessionLocal()
    try:
        users = db.query(User).order_by(User.id).all()
        return jsonify([user_to_dict(u) for u in users])
    finally:
        db.close()


@app.get("/users/<int:user_id>")
def get_user(user_id: int):
    db: Session = SessionLocal()
    try:
        u = db.get(User, user_id)
        if not u:
            return api_error(404, "USER_NOT_FOUND", "User not found")
        return jsonify(user_to_dict(u))
    finally:
        db.close()


@app.get("/products")
def list_products():
    db: Session = SessionLocal()
    try:
        products = db.query(Product).order_by(Product.id).all()
        return jsonify([product_to_dict(p) for p in products])
    finally:
        db.close()

@app.get("/products/<int:product_id>")
def get_products(product_id: int):
    db: Session = SessionLocal()
    try:
        p = db.get(Product, product_id)
        if not p:
            return api_error(404, "PRODUCT_NOT_FOUND", "Product not found")
        return jsonify(product_to_dict(p))
    finally:
        db.close()

# -------- POST --------
@app.post("/users")
@require_bearer_flask()
def create_user():
    db: Session = SessionLocal()
    try:
        # Try JSON first
        payload = request.get_json(silent=True)

        # If no JSON body, fall back to query parameters (?email=...&full_name=...&role_id=...)
        if payload is None:
            payload = {
                "email": request.args.get("email"),
                "full_name": request.args.get("full_name"),
                "role_id": request.args.get("role_id"),
            }

        email = payload.get("email")
        full_name = payload.get("full_name")
        role_id = payload.get("role_id")

        if not email or not full_name or role_id is None:
            return api_error(400, "INVALID_REQUEST", "email, full_name and role_id are required"), 400

        exists = db.query(User).filter(User.email == email).first()
        if exists:
            return api_error(409, "USER_EXISTS", "A user with this email already exists"), 409

        u = User(email=email, full_name=full_name, role_id=int(role_id))
        db.add(u)
        db.commit()
        db.refresh(u)
        return jsonify(user_to_dict(u)), 201
    finally:
        db.close()

@app.post("/products")
@require_bearer_flask()
def create_product():
    db: Session = SessionLocal()
    try:
        payload = request.get_json(silent=True)

        if payload is None:
            payload = {
                "name": request.args.get("name"),
                "price": request.args.get("price"),
                "category_id": request.args.get("category_id"),
            }

        name = payload.get("name")
        price = payload.get("price")
        category_id = payload.get("category_id")

        if not name or price is None or category_id is None:
            return api_error(400, "INVALID_REQUEST", "name, price and category_id are required"), 400

        p = Product(name=name, price=float(price), category_id=int(category_id))
        db.add(p)
        db.commit()
        db.refresh(p)
        return jsonify(product_to_dict(p)), 201
    finally:
        db.close()

# -------- PUT --------
@app.put("/users/<int:user_id>")
def replace_user(user_id: int):
    db = get_db()
    try:
        u = db.get(User, user_id)
        if not u:
            return api_error(404, "USER_NOT_FOUND", "User not found"), 404

        payload = request.get_json(force=True)
        email = payload.get("email")
        full_name = payload.get("full_name")
        role_id = payload.get("role_id")

        if not email or not full_name or not role_id:
            return api_error(400, "INVALID_REQUEST", "email, full_name and role_id are required"), 400

        u.email = email
        u.full_name = full_name
        u.role_id = int(role_id)

        db.commit()
        db.refresh(u)
        return jsonify(user_to_dict(u))
    finally:
        db.close()


# -------- PATCH --------
@app.patch("/users/<int:user_id>")
def patch_user(user_id: int):
    db = get_db()
    try:
        u = db.get(User, user_id)
        if not u:
            return api_error(404, "USER_NOT_FOUND", "User not found"), 404

        payload = request.get_json(force=True)

        if "email" in payload:
            u.email = payload["email"]
        if "full_name" in payload:
            u.full_name = payload["full_name"]
        if "role_id" in payload:
            u.role_id = int(payload["role_id"])

        db.commit()
        db.refresh(u)
        return jsonify(user_to_dict(u))
    finally:
        db.close()


# -------- DELETE --------
@app.delete("/users/<int:user_id>")
@require_strong_auth_flask({"DELETE"})
def delete_user(user_id: int):
    db = get_db()
    try:
        u = db.get(User, user_id)
        if not u:
            return api_error(404, "USER_NOT_FOUND", "User not found")

        db.delete(u)
        db.commit()
        return ("", 204)
    finally:
        db.close()


if __name__ == "__main__":
    # debug=True auto-reloads on changes (good for development).
    app.run(debug=True)
