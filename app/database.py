from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
import os 


def _database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        # Platforms hand out "postgresql://..."; SQLAlchemy's async driver needs "postgresql+asyncpg://..."
        return url.replace("postgres://", "postgresql://", 1).replace("postgresql://", "postgresql+asyncpg://", 1)
    # Local Docker Compose: build it from the separate settings
    return (
        f"postgresql+asyncpg://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}"
        f"@{os.getenv('POSTGRES_HOST', 'postgres')}:5432/{os.getenv('POSTGRES_DB')}"
    )


DATABASE_URL = _database_url()

engine = create_async_engine(DATABASE_URL, echo=os.getenv("SQL_ECHO") == "1")

SessionLocal = async_sessionmaker(engine, expire_on_commit=False) 

class Base(DeclarativeBase):
    pass

async def get_db():
    async with SessionLocal() as session:
        yield session