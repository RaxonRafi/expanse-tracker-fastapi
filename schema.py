from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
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
    
    @field_validator("type", mode="before")
    def validate_type(cls, value):
        if isinstance(value, str):
            value = value.upper()
            if value not in ExpenseType.__members__:
                raise ValueError(f"Invalid expense type: {value}")
            return ExpenseType[value]
        elif isinstance(value, ExpenseType):
            return value
        else:
            raise ValueError(f"Invalid expense type: {value}")

class ExpensesUpdate(BaseModel):
    title: str | None = Field(default=None,min_length=1, max_length=100)
    amount: float | None = Field(default=None,gt=0)
    category: str | None = Field( default=None,min_length=1, max_length=50)
    type: ExpenseType | None = Field(default=None)
    note: str | None = Field(default=None)
    
    @field_validator("type", mode="before")
    def validate_type(cls, value):
        if isinstance(value, str):
            value = value.upper()
            if value not in ExpenseType.__members__:
                raise ValueError(f"Invalid expense type: {value}")
            return ExpenseType[value]
        elif isinstance(value, ExpenseType):
            return value
        else:
            raise ValueError(f"Invalid expense type: {value}")
    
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