import enum
from datetime import datetime
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (Column, DateTime, Enum, Float, ForeignKey, String,
                        func, select, update)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base, sessionmaker
import math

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


# Expenses

class ExpenseType(str, enum.Enum):
    INCOME = "INCOME"
    EXPENSE = "EXPENSE"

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
    
class ExpensesCreate(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0)
    category: str = Field(min_length=1, max_length=50)
    type: ExpenseType
    note: str | None = None
    userId: str
class ExpensesUpdate(BaseModel):
    title: str | None = Field(default=None,min_length=1, max_length=100)
    amount: float | None = Field(default=None,gt=0)
    category: str | None = Field( default=None,min_length=1, max_length=50)
    type: ExpenseType | None = Field(default=None)
    note: str | None = Field(default=None)
class ExpensesBulkUpdate(ExpensesUpdate):
    id: str

class ExpensesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str | None
    amount: float 
    category: str 
    type: ExpenseType
    note: str | None 
    userId: str
    created_at: datetime
class PageMeta(BaseModel):
    page: int
    size: int
    total: int
    total_pages: int
    next_page: int | None
    prev_page: int | None

class ExpensesPage(BaseModel):
    data: list[ExpensesOut]
    metadata: PageMeta
    
@app.get("/users", response_model=list[UserOut])
async def get_users():
    async with db_session() as session:
        result = await session.execute(select(User))
        return result.scalars().all()
    
@app.get("/users/{userId}",response_model=UserOut)
async def get_user(userId: str):
    async with db_session() as session:
        stmt = select(User).where(User.id == userId)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=404,
               detail="User not found!")
        return user
        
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
        return db_user  
    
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
        
@app.get("/expenses", response_model=ExpensesPage)
async def get_expenses(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100)
 
):
    async with db_session() as session:
        offset = (page - 1) * size
        total = await session.scalar(select(func.count()).select_from(Expenses))
        result = await session.execute(select(Expenses)
                    .order_by(Expenses.created_at.desc())
                    .offset(offset)
                    .limit(size))
        total_pages = math.ceil(total / size)  # Placeholder for total pages calculation
        return ExpensesPage(
            data=result.scalars().all(),
            metadata=PageMeta(
                page=page,
                size=size,
                total=total,
                total_pages=total_pages,
                next_page=page + 1 if page < total_pages else None,
                prev_page=page - 1 if page > 1 else None
            )
        )

@app.get("/expenses/{expense_id}",response_model=ExpensesOut)
async def get_expense(expense_id: str):
    async with db_session() as session:
        stmt = select(Expenses).where(Expenses.id == expense_id)
        result = await session.execute(stmt)
        expense = result.scalar_one_or_none()
        if expense is None:
            raise HTTPException(status_code=404,
               detail="Expense not found!")
        return expense
    
@app.post("/expenses", response_model=ExpensesOut)
async def create_expense(expense: ExpensesCreate):
    async with db_session() as session:
        db_expense = Expenses(**expense.model_dump())
        session.add(db_expense)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(status_code=409, detail="Failed to create expense")
        await session.refresh(db_expense)
        return db_expense
    
@app.post("/expenses/bulk", response_model=list[ExpensesOut], status_code=201)
async def create_bulk_expenses(data: list[ExpensesCreate]):
    async with db_session() as session:
        expenses = [Expenses(**eachExpense.model_dump())
                 for eachExpense in data]
        session.add_all(expenses)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(status_code=409, detail="Failed to create one or more expenses")
        return expenses
    
@app.patch("/expenses/bulk", response_model=list[ExpensesOut])
async def update_bulk_expenses(expense_updates: list[ExpensesBulkUpdate]):
    if not expense_updates:
        raise HTTPException(status_code=400, detail="No expenses provided")
    
    async with db_session() as session:
        ids = [item.id for item in expense_updates]
        result = await session.execute(select(Expenses).where(Expenses.id.in_(ids)))
        found = {e.id: e for e in result.scalars()}
        missing = set(ids) - found.keys()
        
        if missing:
            raise HTTPException(status_code=404, detail=f"Expenses not found: {sorted(missing)}")
        updated_expenses = []
        for item in expense_updates:
            expense = found[item.id]
            data = item.model_dump(exclude_unset=True, exclude={"id"})
            
            for field, value in data.items():
                setattr(expense, field, value)
            updated_expenses.append(expense)
                
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(status_code=409, detail="Failed to update one or more expenses")
        
        for expense in updated_expenses:
            await session.refresh(expense)
        
        return updated_expenses
    
@app.patch("/expenses/{expense_id}", response_model=ExpensesOut)
async def update_expense(expense_id: str, expense_update: ExpensesUpdate):
    async with db_session() as session:
        stmt = select(Expenses).where(Expenses.id == expense_id)
        result = await session.execute(stmt)
        expense = result.scalar_one_or_none()
        if expense is None:
            raise HTTPException(status_code=404, detail="Expense not found")
        
        await session.execute(
            update(Expenses)
            .where(Expenses.id == expense_id)
            .values(**expense_update.model_dump(exclude_unset=True))
        )
        
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(status_code=409, detail="Failed to update expense")
        
        await session.refresh(expense)
        return expense
    
@app.delete("/expenses/{expense_id}", status_code=204)
async def delete_expense(expense_id: str):
    async with db_session() as session:
        stmt = select(Expenses).where(Expenses.id == expense_id)
        result = await session.execute(stmt)
        expense = result.scalar_one_or_none()
        if expense is None:
            raise HTTPException(status_code=404, detail="Expense not found")
        
        await session.delete(expense)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(status_code=409, detail="Failed to delete expense")
        
        
