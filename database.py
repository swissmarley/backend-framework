# database.py
# Shared database setup used by BOTH Flask and FastAPI.
# Supports SQLite, PostgreSQL, MySQL, and Microsoft SQL Server (MSSQL).

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase


# =========================
# 1. Connection builder functions
# =========================

def sqlite_engine(db_path: str = "./app.db"):
    """
    SQLite connector (file-based).
    """
    db_url = f"sqlite:///{db_path}"
    return create_engine(db_url, connect_args={"check_same_thread": False})


def postgres_engine(user: str, password: str, host: str, port: int, db_name: str):
    """
    PostgreSQL connector.

    Driver: psycopg (recommended) or psycopg2
    Install:
      pip install "psycopg[binary]"
      # OR
      pip install psycopg2-binary

    URL formats:
      postgresql+psycopg://user:pass@host:port/db
      postgresql+psycopg2://user:pass@host:port/db
    """
    db_url = f"postgresql+psycopg://{user}:{password}@{host}:{port}/{db_name}"
    return create_engine(db_url, pool_pre_ping=True)


def mysql_engine(user: str, password: str, host: str, port: int, db_name: str):
    """
    MySQL connector.

    Driver options: PyMySQL or mysqlclient
    Install:
      pip install pymysql
      # OR (needs build tools)
      pip install mysqlclient

    URL formats:
      mysql+pymysql://user:pass@host:port/db
      mysql+mysqldb://user:pass@host:port/db
    """
    db_url = f"mysql+pymysql://{user}:{password}@{host}:{port}/{db_name}"
    return create_engine(db_url, pool_pre_ping=True)


def mssql_engine(user: str, password: str, host: str, port: int, db_name: str):
    """
    Microsoft SQL Server connector.

    Common driver: pyodbc
    Install:
      pip install pyodbc

    You also need an ODBC driver installed on the machine, e.g.:
      - ODBC Driver 18 for SQL Server (Microsoft)

    URL format (pyodbc):
      mssql+pyodbc://user:pass@host:port/db?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes
    """
    driver = "ODBC Driver 18 for SQL Server"
    # Encode spaces as + in the query string.
    driver_qs = driver.replace(" ", "+")
    db_url = (
        f"mssql+pyodbc://{user}:{password}@{host}:{port}/{db_name}"
        f"?driver={driver_qs}&TrustServerCertificate=yes"
    )
    return create_engine(db_url, pool_pre_ping=True)


# =========================
# 2. Choose ONE engine
#    (Uncomment the one you want)
# =========================

# --- Default: SQLite ---
engine = sqlite_engine("./app.db")

# --- PostgreSQL ---
# engine = postgres_engine(
#     user="postgres",
#     password="your_password",
#     host="localhost",
#     port=5432,
#     db_name="your_db"
# )

# --- MySQL ---
# engine = mysql_engine(
#     user="root",
#     password="your_password",
#     host="localhost",
#     port=3306,
#     db_name="your_db"
# )

# --- Microsoft SQL Server ---
# engine = mssql_engine(
#     user="sa",
#     password="your_password",
#     host="localhost",
#     port=1433,
#     db_name="your_db"
# )


# =========================
# 3. Shared Session + Base
# =========================

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass
