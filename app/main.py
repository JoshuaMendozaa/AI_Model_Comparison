import asyncio
from fastapi import FastAPI
from app.database import engine, Base
from app.routers import models
from app.routers import benchmarks
from app.routers import ws
from app.routers import battle
from app.services.influx import client, write_api, query_api
from fastapi.middleware.cors import CORSMiddleware


app = FastAPI(  
    title="AI Model Battle",
    description="Real-time AI benchmark battle system",
    version="1.2.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],    
    allow_credentials=True,
    allow_methods=["*"],    
    allow_headers=["*"]     
)

@app.on_event("startup")    
async def startup():
    retries = 5
    for i in range(retries):
        try:
            async with engine.begin() as conn:  
                await conn.run_sync(Base.metadata.create_all)  
            print("Database connected and tables created successfully.")
            break
        except Exception as e:
            print(f"Database connection failed, retrying in 5 seconds... ({i+1}/{retries})")
            await asyncio.sleep(2)
    

app.include_router(models.router)   
app.include_router(benchmarks.router)   
app.include_router(ws.router)   
app.include_router(battle.router)

@app.get("/health")
async def health_check():
    return {"status": "online", "message": "AI Battle API is running"}