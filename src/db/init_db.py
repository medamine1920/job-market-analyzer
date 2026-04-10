"""
src/db/init_db.py
──────────────────
Run this once to create all tables.
Safe to re-run — uses CREATE TABLE IF NOT EXISTS.
"""
from src.db.session import engine
from src.db.models import Base

def init_db():
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("✓ Tables created:")
    for table in Base.metadata.sorted_tables:
        print(f"  - {table.name}")

if __name__ == "__main__":
    init_db()
