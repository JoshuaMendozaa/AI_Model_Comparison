from sqlalchemy import Column, Integer, String, Text, DateTime, func
from app.database import Base

class AIModel(Base):
    __tablename__ = "ai_models"  

    id = Column(Integer, primary_key=True, index=True) 
    name = Column(String(255), nullable=False)  
    version = Column(String(50), nullable=False)  
    creator = Column(String(255), nullable=False)  
    description = Column(Text, nullable=True)  
    registered_at = Column(DateTime(timezone=True), server_default=func.now())  