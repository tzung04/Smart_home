from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class BoardPairingRequest(BaseModel):
    mac: str
    board_type: str
    firmware_version: str
    ip: str

class BoardPairConfirm(BaseModel):
    home_id: int

class BoardUpdate(BaseModel):
    name: Optional[str] = None

class BoardResponse(BaseModel):
    id: int
    home_id: Optional[int]
    name: str
    mac_address: str
    board_type: str
    ip_address: Optional[str]
    firmware_version: Optional[str]
    is_paired: bool
    is_online: bool
    last_seen: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True

class BoardLogResponse(BaseModel):
    id: int
    board_id: int
    event: str
    details: Optional[str]
    timestamp: datetime
    
    class Config:
        from_attributes = True
