from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from app.models.firmware import OTAStatusEnum

class FirmwareCreate(BaseModel):
    board_type: str
    version: str
    release_notes: Optional[str] = None

class FirmwareResponse(BaseModel):
    id: int
    board_type: str
    version: str
    file_path: str
    release_notes: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

class OTATrigger(BaseModel):
    firmware_id: int

class OTALogResponse(BaseModel):
    id: int
    board_id: int
    firmware_id: int
    status: OTAStatusEnum
    details: Optional[str]
    requested_at: datetime
    completed_at: Optional[datetime]
    
    class Config:
        from_attributes = True