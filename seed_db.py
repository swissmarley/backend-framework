# seed_db.py
# Run this once to create the database and seed it with example data.

from database import engine, SessionLocal, Base
from models import Role, User, Category, Product, Order, OrderItem, Post, Comment


def reset_database():
    # Drop & recreate tables (simple for demos; not recommended for production).
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def seed():
    db = SessionLocal()
    try:
        # --- Roles ---
        admin = Role(name="admin")
        customer = Role(name="customer")
        db.add_all([admin, customer])
        db.flush()  # flush -> get IDs without committing yet

        # --- Users ---
        u1 = User(email="alice@example.com", full_name="Alice Admin", role_id=admin.id)
        u2 = User(email="bob@example.com", full_name="Bob Buyer", role_id=customer.id)
        u3 = User(email="carla@example.com", full_name="Carla Customer", role_id=customer.id)
        db.add_all([u1, u2, u3])
        db.flush()

        # --- Categories ---
        c1 = Category(name="Storage")
        c2 = Category(name="Compute")
        db.add_all([c1, c2])
        db.flush()

        # --- Products ---
        p1 = Product(name="Cloud Drive 200GB", price=5.99, category_id=c1.id)
        p2 = Product(name="Cloud Drive 2TB", price=12.99, category_id=c1.id)
        p3 = Product(name="VPS Small", price=9.99, category_id=c2.id)
        p4 = Product(name="VPS Medium", price=19.99, category_id=c2.id)
        db.add_all([p1, p2, p3, p4])
        db.flush()

        # --- Orders + Items ---
        o1 = Order(user_id=u2.id, status="paid")
        o2 = Order(user_id=u3.id, status="new")
        db.add_all([o1, o2])
        db.flush()

        db.add_all([
            OrderItem(order_id=o1.id, product_id=p2.id, quantity=1),
            OrderItem(order_id=o1.id, product_id=p3.id, quantity=2),
            OrderItem(order_id=o2.id, product_id=p1.id, quantity=1),
        ])

        # --- Posts + Comments ---
        post1 = Post(author_id=u1.id, title="Welcome", body="Welcome to our API demo!")
        post2 = Post(author_id=u2.id, title="My first order", body="I just bought some products.")
        db.add_all([post1, post2])
        db.flush()

        db.add_all([
            Comment(post_id=post1.id, author_id=u2.id, body="Nice!"),
            Comment(post_id=post1.id, author_id=u3.id, body="Thanks for the info."),
            Comment(post_id=post2.id, author_id=u1.id, body="Great to hear!"),
        ])

        db.commit()
        print("✅ Database seeded successfully (app.db created).")
    finally:
        db.close()


if __name__ == "__main__":
    reset_database()
    seed()
