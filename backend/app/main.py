from fastapi import FastAPI
from sqlalchemy import text
from app.database.base import Base
import app.models
from app.database.connection import engine
from app.api.router import api_router

# Create all database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Propel Grid Fault Localization API",
    version="1.0.0"
)
app.include_router(api_router)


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