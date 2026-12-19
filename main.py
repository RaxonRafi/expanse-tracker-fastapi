from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Column, DateTime, String, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from sqlalchemy.orm import sessionmaker, declarative_base
from typing import List

app = FastAPI()

# database connection

engine = create_async_engine("postgresql+asyncpg://postgres:123456789@localhost:5432/expense_tracker_db", echo=True)
db_session = async_sessionmaker(engine, expire_on_commit=False)


@app.get("/db-check")
async def db_check():

    try:
        conn = await engine.connect()
        await conn.close()
        return {"message": "Database connection is working!"}
    except Exception as e:
        return {"message": "Failed to connect to the database!"}

# SQLAlchemy base class (for database tables)
Base = declarative_base()

class User(Base):                  # SQLAlchemy table (matches the existing "users" table)
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=lambda: uuid4().hex)   # DB column is text, no default
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)
    created_at = Column("createdAt", DateTime, nullable=False, default=func.now())
    updated_at = Column("updatedAt", DateTime, nullable=False, default=func.now(), onupdate=func.now())


# Pydantic schemas (for API request/response data)
class UserCreate(BaseModel):       # what the client sends
    name: str
    email: str
    password: str

class UserOut(BaseModel):          # what you send back (no password)
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    email: str




@app.get("/users", response_model=list[UserOut])
async def get_users():
    async with db_session() as session:
        result = await session.execute(select(User))
        return result.scalars().all()


@app.post("/users", response_model=UserOut)
async def create_user(user: UserCreate):
    async with db_session() as session:
        # 1. Friendly check: is this email already taken?
        existing = await session.scalar(select(User).where(User.email == user.email))
        if existing:
            raise HTTPException(status_code=409, detail="Email already registered")

        db_user = User(**user.model_dump())   # Pydantic -> SQLAlchemy
        session.add(db_user)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(status_code=409, detail="Email already registered")
        await session.refresh(db_user)        # load the generated user
        return {"user created with id": db_user.id}
    
    
@app.post("/users/bulk", response_model=list[UserOut], status_code=201)
async def create_bulk_users(data: list[UserCreate]):
    async with db_session() as session:
        users = [User(**eachUser.model_dump())
                 for eachUser in data]
        session.add_all(users)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(status_code=409, detail="One or more emails are already registered")
        return users
        
    
