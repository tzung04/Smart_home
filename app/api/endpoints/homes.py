from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from app.database import get_db
from app.api.deps import get_current_user, check_home_access
from app.models.user import User
from app.models.home import Home, HomeMembership, RoleEnum
from app.models.board import Board
from app.models.home import Room
from app.models.device import Device
from app.schemas.home import (
    HomeCreate, HomeUpdate, HomeResponse, HomeSummaryResponse,
    HomeMembershipCreate, HomeMembershipUpdate, HomeMembershipResponse
)

router = APIRouter()

@router.post("", response_model=HomeResponse, status_code=status.HTTP_201_CREATED)
def create_home(
    home_in: HomeCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Tạo home mới"""
    home = Home(
        owner_id=current_user.id,
        name=home_in.name,
        address=home_in.address
    )
    db.add(home)
    db.commit()
    db.refresh(home)
    return home

@router.get("", response_model=List[HomeResponse])
def get_homes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lấy danh sách homes của user"""
    # Get owned homes
    owned_homes = db.query(Home).filter(Home.owner_id == current_user.id).all()
    
    # Get homes where user is member
    memberships = db.query(HomeMembership).filter(
        HomeMembership.user_id == current_user.id
    ).all()
    
    member_home_ids = [m.home_id for m in memberships]
    member_homes = db.query(Home).filter(Home.id.in_(member_home_ids)).all() if member_home_ids else []
    
    # Combine and deduplicate
    all_homes = {home.id: home for home in owned_homes + member_homes}

    results = []
    for home in all_homes.values():
        room_cnt = db.query(func.count(Room.id)).filter(Room.home_id == home.id).scalar() or 0
        board_cnt = db.query(func.count(Board.id)).filter(Board.home_id == home.id).scalar() or 0
        device_cnt = db.query(func.count(Device.id)).join(Board).filter(Board.home_id == home.id).scalar() or 0
            
        home_data = HomeResponse.model_validate(home)
        home_data.room_count = room_cnt
        home_data.device_count = device_cnt
        home_data.board_count = board_cnt
        results.append(home_data)
        
    return results

@router.get("/summary", response_model=HomeSummaryResponse)
def get_homes_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # 1. Lấy danh sách ID các nhà (giống như cũ)
    owned_home_ids = db.query(Home.id).filter(Home.owner_id == current_user.id).all()
    member_home_ids = db.query(HomeMembership.home_id).filter(HomeMembership.user_id == current_user.id).all()
    all_home_ids = list(set([h[0] for h in owned_home_ids] + [m[0] for m in member_home_ids]))
    
    if not all_home_ids:
        return {"total_homes": 0, "total_rooms": 0, "total_devices": 0, "total_boards": 0}

    # 2. Thực hiện đếm các thông số
    total_rooms = db.query(func.count(Room.id)).filter(Room.home_id.in_(all_home_ids)).scalar() or 0
    
    total_devices = db.query(func.count(Device.id))\
        .join(Board, Device.board_id == Board.id)\
        .filter(Board.home_id.in_(all_home_ids))\
        .scalar() or 0
        
    # 3. Đếm số lượng Board thuộc các nhà này
    total_boards = db.query(func.count(Board.id)).filter(Board.home_id.in_(all_home_ids)).scalar() or 0

    return {
        "total_homes": len(all_home_ids),
        "total_rooms": total_rooms,
        "total_devices": total_devices,
        "total_boards": total_boards
    }


@router.get("/{home_id}", response_model=HomeResponse)
def get_home(
    home_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Chi tiết home"""
    home = check_home_access(home_id, current_user, db)
    return home

@router.put("/{home_id}", response_model=HomeResponse)
def update_home(
    home_id: int,
    home_update: HomeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cập nhật home"""
    home = check_home_access(home_id, current_user, db, required_role=RoleEnum.admin)
    
    if home_update.name is not None:
        home.name = home_update.name
    if home_update.address is not None:
        home.address = home_update.address
    
    db.commit()
    db.refresh(home)
    return home

@router.delete("/{home_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_home(
    home_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Xóa home"""
    home = db.query(Home).filter(Home.id == home_id).first()
    if not home:
        raise HTTPException(status_code=404, detail="Home not found")
    
    if home.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only owner can delete home")
    
    db.delete(home)
    db.commit()
    message = {
        "success": "true",
        "deletedHome": home
    }
    return message

@router.post("/{home_id}/members", response_model=HomeMembershipResponse, status_code=status.HTTP_201_CREATED)
def add_member(
    home_id: int,
    member_in: HomeMembershipCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Thêm thành viên vào home"""
    check_home_access(home_id, current_user, db, required_role=RoleEnum.admin)
    
    # Check if user exists
    user = db.query(User).filter(User.id == member_in.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check if already member
    existing = db.query(HomeMembership).filter(
        HomeMembership.home_id == home_id,
        HomeMembership.user_id == member_in.user_id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="User already member")
    
    membership = HomeMembership(
        home_id=home_id,
        user_id=member_in.user_id,
        role=member_in.role
    )
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return membership

@router.get("/{home_id}/members", response_model=List[HomeMembershipResponse])
def get_members(
    home_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Danh sách thành viên"""
    check_home_access(home_id, current_user, db)
    
    memberships = db.query(HomeMembership).filter(
        HomeMembership.home_id == home_id
    ).all()
    
    return memberships

@router.put("/{home_id}/members/{user_id}", response_model=HomeMembershipResponse)
def update_member_role(
    home_id: int,
    user_id: int,
    member_update: HomeMembershipUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cập nhật role thành viên"""
    check_home_access(home_id, current_user, db, required_role=RoleEnum.admin)
    
    membership = db.query(HomeMembership).filter(
        HomeMembership.home_id == home_id,
        HomeMembership.user_id == user_id
    ).first()
    
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    
    membership.role = member_update.role
    db.commit()
    db.refresh(membership)
    return membership

@router.delete("/{home_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    home_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Xóa thành viên"""
    check_home_access(home_id, current_user, db, required_role=RoleEnum.admin)
    
    membership = db.query(HomeMembership).filter(
        HomeMembership.home_id == home_id,
        HomeMembership.user_id == user_id
    ).first()
    
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    
    db.delete(membership)
    db.commit()
    message = {
        "success": "true",
        "deletedMembership": membership
    }
    return message
