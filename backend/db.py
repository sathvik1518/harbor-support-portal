"""Database engine and session.

The variable is PORTAL_DATABASE_URL (not the generic DATABASE_URL) so a database URL set for some
other project in the same terminal can never be picked up by accident.
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv(
    "PORTAL_DATABASE_URL", "postgresql+psycopg://portal:portal@localhost:5433/support_portal"
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as session:
        yield session
