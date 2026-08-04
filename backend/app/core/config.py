from dotenv import load_dotenv
import os

load_dotenv()

class Settings:
    DB_HOST = os.getenv("DB_HOST")
    DB_PORT = os.getenv("DB_PORT")
    DB_NAME = os.getenv("DB_NAME")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    # Optional — AI-powered incident summaries work only when this is set.
    # When absent the system falls back to a deterministic template summary.
    GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY")

settings = Settings()