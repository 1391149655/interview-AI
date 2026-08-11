from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .base import Base


def create_sqlite_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()
