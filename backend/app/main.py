from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.database.base import Base
import app.models
from app.database.connection import engine, SessionLocal
from app.api.router import api_router
from app.models.transformer import Transformer
from app.services.network_service import NetworkService
from app.schemas.network import NetworkGenerationRequest

# Tables are created in startup event to avoid module-level DB connections

app = FastAPI(
    title="Propel Grid Fault Localization API",
    version="1.0.0"
)

# ----------------------------------------------------------
# CORS — allow frontend (dev + Docker) to reach the backend
# ----------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


# ----------------------------------------------------------
# Auto-seed: generate synthetic network on first startup
# if the database is empty.  Idempotent — skips if data
# already exists.
# ----------------------------------------------------------
@app.on_event("startup")
def seed_if_empty():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        count = db.query(Transformer).count()
        if count == 0:
            print("Database is empty — generating synthetic network...")
            service = NetworkService()
            service.generate_network(
                db=db,
                config=NetworkGenerationRequest()
            )
            print("Synthetic network generated successfully.")
        else:
            print(f"Database already contains {count} transformers — skipping seed.")

        # ----------------------------------------------------------
        # Seed sample scheduled outage windows (once)
        # ----------------------------------------------------------
        from app.repository.outage_repository import OutageRepository
        from app.models.scheduled_outage import ScheduledOutage
        from datetime import datetime, timezone, timedelta

        outage_repo = OutageRepository()
        if outage_repo.count(db) == 0:
            now = datetime.now(timezone.utc)
            samples = [
                ScheduledOutage(
                    scope="dt",
                    target_id="D-0001",
                    start=now + timedelta(hours=2),
                    end=now + timedelta(hours=4),
                    reason="Transformer oil change — planned maintenance",
                ),
                ScheduledOutage(
                    scope="feeder",
                    target_id="F-01",
                    start=now + timedelta(days=1),
                    end=now + timedelta(days=1, hours=3),
                    reason="Feeder cable upgrade — Section F-01",
                ),
                ScheduledOutage(
                    scope="dt",
                    target_id="D-0003",
                    start=now - timedelta(hours=1),
                    end=now + timedelta(minutes=45),
                    reason="Capacitor bank replacement (ongoing)",
                ),
            ]
            for s in samples:
                outage_repo.create_outage(db, s)
            print(f"Seeded {len(samples)} sample scheduled outages.")

    except Exception as e:
        print(f"Auto-seed error: {e}")
    finally:
        db.close()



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

@app.post("/network/seed")
def seed_network():
    db = SessionLocal()
    try:
        count = db.query(Transformer).count()
        if count == 0:
            seed_if_empty()
            return {"message": "Synthetic network generated successfully."}
        else:
            return {"message": f"Database already contains {count} transformers — skipping seed."}
    finally:
        db.close()

@app.post("/network/reset")
def reset_network():
    try:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        seed_if_empty()
        return {"message": "Database wiped and re-seeded successfully."}
    except Exception as e:
        return {"message": "Failed to reset database", "error": str(e)}