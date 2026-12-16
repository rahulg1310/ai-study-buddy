from sqlalchemy import JSON, create_engine, inspect, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(
        DATABASE_URL,
        # Supabase (and most hosted databases) close connections that sit idle.
        # pre_ping checks a connection before using it and reconnects if it was
        # closed, instead of failing the next request with a 500 error.
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=5,
        connect_args={
            "connect_timeout": 10,
            # Needed for Supabase's "transaction pooler" (port 6543), harmless otherwise
            "prepare_threshold": None,
        },
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# JSONB on PostgreSQL, plain JSON everywhere else (e.g. SQLite in tests)
JSONType = JSON().with_variant(JSONB(), "postgresql")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Columns added after the first version of the app.
# create_all() creates NEW tables but never adds columns to tables that
# already exist, so we add them here if they are missing.
# (table, column, postgres type, sqlite type)
NEW_COLUMNS = [
    ("users", "created_at", "TIMESTAMP", "DATETIME"),
    ("users", "auth_provider", "VARCHAR DEFAULT 'email'", "VARCHAR DEFAULT 'email'"),
    ("documents", "summary", "TEXT", "TEXT"),
    ("chat_messages", "sources", "JSONB", "JSON"),
]


def run_light_migrations():
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    is_postgres = engine.dialect.name == "postgresql"
    with engine.begin() as conn:
        for table, column, pg_type, lite_type in NEW_COLUMNS:
            if table not in tables:
                continue
            existing = {col["name"] for col in inspector.get_columns(table)}
            if column not in existing:
                col_type = pg_type if is_postgres else lite_type
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"))
