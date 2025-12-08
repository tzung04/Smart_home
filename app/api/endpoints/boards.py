from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timedelta, timezone
from app.database import get_db
from app.api.deps import get_current_user, check_home_access
from app.models.user import User
from app.models.board import Board, BoardLog
from app.models.home import RoleEnum
from app.schemas.board import BoardPairConfirm, BoardUpdate, BoardResponse, BoardLogResponse
from app.services import board_profile_service, mqtt_service

router = APIRouter()

@router.get("/nearby", response_model=List[BoardResponse])
def get_nearby_boards(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    seconds: int = 300
):
    """
    Lấy danh sách boards chưa pair được tạo gần đây (trong 300 giây)
    User nhấn nút trên board → Board vào pairing mode → Tạo record
    App gọi endpoint này để tìm board gần user
    """
    time_threshold = datetime.now(timezone.utc) - timedelta(seconds=seconds)
    
    boards = db.query(Board).filter(
        Board.is_paired == False,
        Board.created_at >= time_threshold
    ).order_by(Board.created_at.desc()).all()
    
    return boards

@router.post("/{board_id}/claim", response_model=BoardResponse)
def claim_board(
    board_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    User xác nhận: "Đây là board của tôi"
    Hiển thị thông tin board (MAC cuối 4 số, board_type) để user confirm
    """
    board = db.query(Board).filter(
        Board.id == board_id,
        Board.is_paired == False
    ).first()
    
    if not board:
        raise HTTPException(
            status_code=404, 
            detail="Board not found or already paired"
        )
    
    # Check if board was created too long ago (expired)
    time_limit = datetime.now(timezone.utc) - timedelta(minutes=5)
    if board.created_at < time_limit:
        raise HTTPException(
            status_code=400,
            detail="Board pairing session expired. Please restart pairing mode on board."
        )
    
    # Log claim event
    log = BoardLog(
        board_id=board.id,
        event="claimed",
        details=f"Board claimed by user {current_user.id} ({current_user.email})"
    )
    db.add(log)
    db.commit()
    db.refresh(board)
    
    # Return board info để user chọn home
    return board

@router.post("/{board_id}/pair", response_model=BoardResponse)
def pair_board(
    board_id: int,
    pair_data: BoardPairConfirm,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Pair board với home sau khi đã claim"""
    check_home_access(pair_data.home_id, current_user, db, required_role=RoleEnum.admin)
    
    board = db.query(Board).filter(Board.id == board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    if board.is_paired:
        raise HTTPException(status_code=400, detail="Board already paired")
    
    # Update board
    board.home_id = pair_data.home_id
    board.is_paired = True
    board.pairing_token = None
    
    log = BoardLog(
        board_id=board.id,
        event="paired",
        details=f"Paired to home {pair_data.home_id} ('{board.home.name}') by user {current_user.id}"
    )
    db.add(log)
    
    db.commit()
    db.refresh(board)
    
    # AUTO-CREATE DEVICES
    devices = board_profile_service.create_devices_from_profile(db, board)
    
    # Prepare device list for MQTT response
    device_list = [
        {
            "capability_index": d.capability_index,
            "type": d.device_type,
            "name": d.name,
            "gpio": d.gpio_pin
        }
        for d in devices
    ]
    
    # Send MQTT confirmation to board (ĐÃ UNCOMMENT)
    mqtt_service.send_pairing_confirmation(
        board.mac_address,
        board.id,
        pair_data.home_id,
        device_list
    )
    
    return board

@router.get("/homes/{home_id}/boards", response_model=List[BoardResponse], tags=["Homes"])
def get_home_boards(
    home_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lấy danh sách boards trong home"""
    check_home_access(home_id, current_user, db)
    
    boards = db.query(Board).filter(
        Board.home_id == home_id,
        Board.is_paired == True
    ).all()
    return boards

@router.get("/{board_id}", response_model=BoardResponse)
def get_board(
    board_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Chi tiết board"""
    board = db.query(Board).filter(Board.id == board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    if board.home_id:
        check_home_access(board.home_id, current_user, db)
    
    return board

@router.put("/{board_id}", response_model=BoardResponse)
def update_board(
    board_id: int,
    board_update: BoardUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cập nhật board (tên)"""
    board = db.query(Board).filter(Board.id == board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    if board.home_id:
        check_home_access(board.home_id, current_user, db, required_role=RoleEnum.admin)
    
    if board_update.name is not None:
        board.name = board_update.name
    
    db.commit()
    db.refresh(board)
    return board

@router.delete("/{board_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_board(
    board_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Xóa board (unpair)"""
    board = db.query(Board).filter(Board.id == board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    if board.home_id:
        check_home_access(board.home_id, current_user, db, required_role=RoleEnum.admin)
    
    log = BoardLog(
        board_id=board.id,
        event="unpaired",
        details=f"Board removed from home by user {current_user.id}"
    )
    db.add(log)
    db.commit()
    
    # Publish MQTT message 
    try:
        mqtt_service.send_board_command(board.mac_address, "unpair", {})
    except Exception as e:
        print(f"Error sending unpair command: {e}")
    
    db.delete(board)
    db.commit()
    return None

@router.post("/{board_id}/restart")
def restart_board(
    board_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Restart board qua MQTT"""
    board = db.query(Board).filter(Board.id == board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    if board.home_id:
        check_home_access(board.home_id, current_user, db, required_role=RoleEnum.admin)
    
    # Publish MQTT restart command 
    success = mqtt_service.send_board_restart(board.mac_address)
    
    if not success:
        raise HTTPException(status_code=503, detail="MQTT offline")
        # pass
    
    log = BoardLog(
        board_id=board.id,
        event="restart_requested",
        details=f"Restart requested by user {current_user.id}"
    )
    db.add(log)
    db.commit()
    
    return {"message": "Restart command sent"}

@router.get("/{board_id}/logs", response_model=List[BoardLogResponse])
def get_board_logs(
    board_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = 100
):
    """Lịch sử logs của board"""
    board = db.query(Board).filter(Board.id == board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    if board.home_id:
        check_home_access(board.home_id, current_user, db)
    
    logs = db.query(BoardLog).filter(
        BoardLog.board_id == board_id
    ).order_by(BoardLog.timestamp.desc()).limit(limit).all()
    
    return logs

@router.get("/profiles/list")
def list_board_profiles(current_user: User = Depends(get_current_user)):
    """Lấy danh sách board profiles có sẵn"""
    return {
        "profiles": board_profile_service.list_profiles()
    }

@router.get("/profiles/{board_type}")
def get_board_profile(
    board_type: str,
    current_user: User = Depends(get_current_user)
):
    """Lấy chi tiết board profile"""
    profile = board_profile_service.get_profile(board_type)
    if not profile:
        raise HTTPException(status_code=404, detail="Board profile not found")
    return profile

@router.post("/profiles/reload")
def reload_board_profiles(current_user: User = Depends(get_current_user)):
    """Reload board profiles (admin only)"""
    board_profile_service.reload_profiles()
    return {
        "message": "Board profiles reloaded",
        "count": len(board_profile_service.profiles)
    }