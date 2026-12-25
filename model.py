from sqlalchemy import (Column, DateTime, Enum, Float, ForeignKey, String,
                    func)
from uuid import uuid4
from schema import ExpenseType
from database import DbConnection

db_connection = DbConnection()
Base = db_connection.Base

class User(Base):                  # SQLAlchemy table (matches the existing "users" table)
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=lambda: uuid4().hex)   # DB column is text, no default
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)
    created_at = Column("createdAt", DateTime, nullable=False, default=func.now())
    updated_at = Column("updatedAt", DateTime, nullable=False, default=func.now(), onupdate=func.now())
    
    
class Expenses(Base):
    __tablename__ = "expenses"
    
    id = Column(String, primary_key=True, default=lambda: uuid4().hex)
    title = Column(String(100), nullable=True)
    amount = Column(Float, nullable=False)
    category = Column(String(50), nullable=False)
    type = Column(Enum(ExpenseType, name="ExpenseType"), nullable=False)
    note= Column(String, nullable=True)
    userId = Column("userId",String, ForeignKey("users.id", ondelete="CASCADE"))
    created_at = Column("createdAt", DateTime, nullable=False, default=func.now())
    updated_at = Column("updatedAt", DateTime, nullable=False, default=func.now(), onupdate=func.now())