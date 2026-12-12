import os
from collections.abc import Generator

from dotenv import load_dotenv
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

load_dotenv()


class Base(DeclarativeBase):
    pass


_engine = None
_session_factory = None


def get_engine():
    global _engine
    if _engine is None:
        database_url = os.getenv("DATABASE_URL")
        if not database_url:
            raise HTTPException(
                status_code=503,
                detail="Database is not configured. Set DATABASE_URL in backend/.env.",
            )
        _engine = create_engine(database_url, pool_pre_ping=True)
    return _engine


def initialize_database() -> None:
    if os.getenv("DATABASE_URL"):
        from models import Driver

        Base.metadata.create_all(bind=get_engine())


def get_db() -> Generator[Session, None, None]:
    global _session_factory
    engine = get_engine()
    if _session_factory is None:
        _session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with _session_factory() as session:
        yield session
