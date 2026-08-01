from fastapi import FastAPI
from sqlalchemy import text

from app.database.base import Base
from app.database.connection import engine

# Create all database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Propel Grid Fault Localization API",
    version="1.0.0"
)


@app.get("/")
def root():
    return {
        "message": "Backend Running 🚀"
    }


@app.get("/health")
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "database": "Connected ✅"
        }

    except Exception as e:
        return {
            "database": "Failed ❌",
            "error": str(e)
        }