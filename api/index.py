"""Vercel entry point: serves the backend (routes already start with /api)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from main import app  # noqa: E402,F401

# Vercel may not run the ASGI lifespan, so create tables and demo data here (both are idempotent).
from db import Base, engine  # noqa: E402
import seed  # noqa: E402

Base.metadata.create_all(engine)
seed.seed_demo()
