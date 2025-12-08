from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.api.deps import get_current_user, check_home_access
from app.models.user import User
from app.models.home import Room, RoleEnum
from app.schemas.home import RoomCreate, RoomUpdate, RoomResponse

router = APIRouter()

@router.post("/homes/{home_id}/rooms", response_model=RoomResponse, status_code=status.HTTP_201_CREATED, tags=["Homes"])
def create_room(
    home_id: int,
    room_in: RoomCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Tạo room mới"""
    check_home_access(home_id, current_user, db, required_role=RoleEnum.admin)
    
    room = Room(
        home_id=home_id,
        name=room_in.name,
        room_type=room_in.room_type
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    return room

@router.get("/homes/{home_id}/rooms", response_model=List[RoomResponse], tags=["Homes"])
def get_rooms(
    home_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lấy danh sách rooms trong home"""
    check_home_access(home_id, current_user, db)
    
    rooms = db.query(Room).filter(Room.home_id == home_id).all()
    return rooms

@router.get("/{room_id}", response_model=RoomResponse)
def get_room(
    room_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Chi tiết room"""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    check_home_access(room.home_id, current_user, db)
    return room

@router.put("/{room_id}", response_model=RoomResponse)
def update_room(
    room_id: int,
    room_update: RoomUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cập nhật room"""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    check_home_access(room.home_id, current_user, db, required_role=RoleEnum.admin)
    
    if room_update.name is not None:
        room.name = room_update.name
    if room_update.room_type is not None:
        room.room_type = room_update.room_type
    
    db.commit()
    db.refresh(room)
    return room

@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(
    room_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Xóa room"""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    check_home_access(room.home_id, current_user, db, required_role=RoleEnum.admin)
    
    db.delete(room)
    db.commit()
    return None