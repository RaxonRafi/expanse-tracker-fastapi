"""Create the tables and fill them with fake data. Run: python seed.py"""
import asyncio
import random
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select

from main import Base, Expenses, ExpenseType, User, db_session, engine

USER_COUNT = 100
EXPENSE_COUNT = 200

FIRST_NAMES = ["Ayesha", "Omar", "Sara", "Bilal", "Emma", "Liam", "Noah", "Zara", "Hassan", "Mia"]
LAST_NAMES = ["Khan", "Ahmed", "Smith", "Malik", "Brown", "Garcia", "Patel", "Lee", "Wilson", "Raza"]

# (type, category, titles, min amount, max amount)
TEMPLATES = [
    (ExpenseType.EXPENSE, "Food", ["Groceries", "Lunch", "Dinner out", "Coffee"], 3, 150),
    (ExpenseType.EXPENSE, "Transport", ["Fuel", "Bus ticket", "Taxi ride"], 2, 90),
    (ExpenseType.EXPENSE, "Bills", ["Electricity bill", "Internet bill", "Water bill"], 20, 250),
    (ExpenseType.EXPENSE, "Shopping", ["New shoes", "Headphones", "Clothes"], 15, 400),
    (ExpenseType.EXPENSE, "Health", ["Pharmacy", "Doctor visit", "Gym membership"], 10, 300),
    (ExpenseType.INCOME, "Salary", ["Monthly salary"], 1500, 6000),
    (ExpenseType.INCOME, "Freelance", ["Website project", "Logo design"], 100, 2000),
]


def random_date() -> datetime:
    return datetime.now() - timedelta(seconds=random.randint(0, 180 * 24 * 3600))


def make_users() -> list[User]:
    users = []
    for i in range(USER_COUNT):
        first = FIRST_NAMES[i % len(FIRST_NAMES)]
        last = LAST_NAMES[i // len(FIRST_NAMES) % len(LAST_NAMES)]
        created = random_date()
        users.append(User(
            id=uuid4().hex,
            name=f"{first} {last}",
            email=f"{first}.{last}{i + 1}@example.com".lower(),
            password=f"fake-password-{i + 1}",
            created_at=created,
            updated_at=created,
        ))
    return users


def make_expenses(users: list[User]) -> list[Expenses]:
    expenses = []
    for _ in range(EXPENSE_COUNT):
        kind, category, titles, low, high = random.choice(TEMPLATES)
        user = random.choice(users)
        # An expense can't be older than the user it belongs to
        created = max(random_date(), user.created_at)
        expenses.append(Expenses(
            title=random.choice(titles),
            amount=round(random.uniform(low, high), 2),
            category=category,
            type=kind,
            note=random.choice([None, "Paid by card", "Paid in cash", "Recurring"]),
            userId=user.id,
            created_at=created,
            updated_at=created,
        ))
    return expenses


async def main():
    engine.echo = False
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with db_session() as session:
        if await session.scalar(select(func.count()).select_from(User)):
            print("The users table already has data, so nothing was inserted.")
        else:
            users = make_users()
            session.add_all(users)
            await session.flush()  # users must exist before expenses reference them
            session.add_all(make_expenses(users))
            await session.commit()
            print(f"Inserted {USER_COUNT} users and {EXPENSE_COUNT} expenses.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
