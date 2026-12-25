from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

# database connection
class DbConnection:
    Base = declarative_base()
    engine = create_async_engine("postgresql+asyncpg://postgres:123456789@localhost:5432/expense_tracker_db", echo=True)
    db_session = async_sessionmaker(engine, expire_on_commit=False)