import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
from app.routers import battle, benchmarks, models, ws

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once at startup. Databases on a fresh deploy can take a few seconds to accept connections.
    for attempt in range(1, 6):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            print("Database connected and tables created.")
            break
        except Exception as e:
            if attempt == 5:
                raise RuntimeError("Could not connect to the database after 5 attempts") from e
            print(f"Database not ready ({e}); retrying in 2 seconds ({attempt}/5)")
            await asyncio.sleep(2)
    yield


app = FastAPI(
    title="AI Model Battle",
    description="Real-time AI benchmark battle system",
    version="1.3.0",
    lifespan=lifespan,
)

app.include_router(models.router)
app.include_router(benchmarks.router)
app.include_router(ws.router)
app.include_router(battle.router)


@app.get("/health")
async def health_check():
    return {"status": "online", "message": "AI Battle API is running"}


# Last, so every API route above is matched first. Serves frontend/index.html at "/".
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")