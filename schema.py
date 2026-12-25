from pydantic import BaseModel, ConfigDict, EmailStr, Field
import enum
from datetime import datetime

# Pydantic schemas (for API request/response data)
class UserCreate(BaseModel):       # what the client sends
    name: str
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class UserOut(BaseModel):          # what you send back (no password)
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    email: EmailStr


# Expenses
class ExpenseType(str, enum.Enum):
    INCOME = "INCOME"
    EXPENSE = "EXPENSE"
    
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