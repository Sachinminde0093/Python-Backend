
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Store the database inside the backend folder.
BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_URL = f"sqlite:///{BASE_DIR / 'energyshare.db'}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_existing_database():
    """Apply small additive SQLite migrations for existing installations."""
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    if "queue_entries" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("queue_entries")}
    with engine.begin() as connection:
        if "assigned_port_id" not in columns:
            connection.execute(text("ALTER TABLE queue_entries ADD COLUMN assigned_port_id INTEGER REFERENCES charging_ports(id)"))
        if "reserved_at" not in columns:
            connection.execute(text("ALTER TABLE queue_entries ADD COLUMN reserved_at FLOAT"))
