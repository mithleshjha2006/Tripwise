from sqlalchemy import text
from backend.database.connection import engine

with engine.connect() as connection:
    result = connection.execute(text("SELECT 1"))
    print(result.scalar())

print("PostgreSQL connected successfully!")