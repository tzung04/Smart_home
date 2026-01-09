from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from app.models.home import RoleEnum

class HomeBase(BaseModel):
    name: str
    address: Optional[str] = None

class HomeCreate(HomeBase):
    pass

class HomeUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None

class HomeResponse(HomeBase):
    id: int
    owner_id: int
    room_count: int = 0
    device_count: int = 0
    board_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True

class HomeMembershipCreate(BaseModel):
    user_id: int
    role: RoleEnum = RoleEnum.member

class HomeMembershipUpdate(BaseModel):
    role: RoleEnum

class HomeMembershipResponse(BaseModel):
    id: int
    home_id: int
    user_id: int
    role: RoleEnum
    created_at: datetime
    
    class Config:
        from_attributes = True

    
    class Config:
        from_attributes = True

class HomeSummaryResponse(BaseModel):
    total_homes: int
    total_rooms: int
    total_devices: int
    total_boards: int  

    class Config:
        from_attributes = True

class RoomBase(BaseModel):
    name: str
    room_type: Optional[str] = None

class RoomCreate(RoomBase):
    pass

class RoomUpdate(BaseModel):
    name: Optional[str] = None
    room_type: Optional[str] = None

class RoomResponse(RoomBase):
    id: int
    home_id: int
    created_at: datetime
    updated_at: Optional[datetime]