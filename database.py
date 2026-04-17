"""
database.py - Konfigurasi koneksi database SQLAlchemy.
Menyediakan engine, SessionLocal, dan dependency get_db untuk FastAPI.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# --- Konfigurasi URL Database ---
# SQLite untuk tahap development. Ganti dengan PostgreSQL di production:
# DATABASE_URL = "postgresql://user:password@localhost/skincare_db"
DATABASE_URL = "sqlite:///./skincare.db"

# --- Engine SQLAlchemy ---
# check_same_thread=False diperlukan khusus untuk SQLite agar kompatibel dengan FastAPI async
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # Hanya untuk SQLite
    echo=False,  # Set True untuk debug query SQL di console
)

# --- Session Factory ---
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


# --- Base Class untuk semua model SQLAlchemy ---
class Base(DeclarativeBase):
    pass


# --- Dependency Injection untuk FastAPI ---
def get_db():
    """
    Generator dependency yang menyediakan sesi database per request.
    Memastikan sesi selalu ditutup setelah request selesai (pattern: try-finally).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
