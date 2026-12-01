from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
import os 


DATABASE_URL = (  
    f"postgresql+asyncpg://"    
    f"{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}"
    f"@postgres:5432/{os.getenv('POSTGRES_DB')}"
)


engine = create_async_engine(DATABASE_URL, echo=True)   

SessionLocal = async_sessionmaker(engine, expire_on_commit=False) 

class Base(DeclarativeBase):
    pass

async def get_db():
    async with SessionLocal() as session:
        yield session