from fastapi import FastAPI, HTTPException, Query
from sqlalchemy.exc import IntegrityError
import math
import uvicorn
from database import DbConnection
from model import User, Expenses
from schema import UserCreate, UserOut, ExpensesCreate, ExpensesOut, ExpensesUpdate, ExpensesBulkUpdate, ExpensesPage, PageMeta
from sqlalchemy import select, update, func

db_connection = DbConnection()
app = FastAPI()


@app.get("/db-check")
async def db_check():
    try:
        conn = await db_connection.engine.connect()
        await conn.close()
        return {"message": "Database connection is working!"}
    except Exception as e:
        return {"message": "Failed to connect to the database!"}

@app.get("/users", response_model=list[UserOut])
async def get_users():
    async with db_connection.db_session() as session:
        result = await session.execute(select(User))
        return result.scalars().all()
    
@app.get("/users/{userId}",response_model=UserOut)
async def get_user(userId: str):
    async with db_connection.db_session() as session:
        stmt = select(User).where(User.id == userId)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=404,
               detail="User not found!")
        return user
        
@app.post("/users", response_model=UserOut)
async def create_user(user: UserCreate):
    async with db_connection.db_session() as session:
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
    async with db_connection.db_session() as session:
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
    async with db_connection.db_session() as session:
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
    async with db_connection.db_session() as session:
        stmt = select(Expenses).where(Expenses.id == expense_id)
        result = await session.execute(stmt)
        expense = result.scalar_one_or_none()
        if expense is None:
            raise HTTPException(status_code=404,
               detail="Expense not found!")
        return expense
    
@app.post("/expenses", response_model=ExpensesOut)
async def create_expense(expense: ExpensesCreate):
    async with db_connection.db_session() as session:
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
    async with db_connection.db_session() as session:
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
    
    async with db_connection.db_session() as session:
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
    async with db_connection.db_session() as session:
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
    async with db_connection.db_session() as session:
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
        
        
    

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
        
