from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from datetime import datetime
from app.database import get_db
from app.models.ai_model import AIModel

router = APIRouter(prefix="/models", tags=["models"])

class ModelCreate(BaseModel):   
    name: str
    version: str
    creator: str
    description: Optional[str] = None

class ModelResponse(BaseModel): 
    id: int
    name: str
    version: str
    creator: str
    description: Optional[str] = None
    registered_at: datetime

    class Config:
        from_attributes = True  


@router.post("/", response_model=ModelResponse) 
async def register_model(model: ModelCreate, db: AsyncSession = Depends(get_db)): 
    new_model = AIModel(**model.model_dump())   
    await db.commit()   
    await db.refresh(new_model) 
    return new_model    
@router.get("/", response_model=list[ModelResponse])   
async def list_models(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AIModel))
    return result.scalars().all()

@router.get("/{model_id}", response_model=ModelResponse)    
async def get_model(model_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AIModel).where(AIModel.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model

