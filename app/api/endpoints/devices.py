from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.api.deps import get_current_user, check_home_access
from app.models.user import User
from app.models.board import Board
from app.models.device import Device, DeviceLog
from app.models.home import Home, Room, RoleEnum
from app.schemas.device import DeviceUpdate, DeviceControl, DeviceResponse, DeviceLogResponse
from app.services.board_profile_service import board_profile_service
from app.services.mqtt_service import mqtt_service 

router = APIRouter()

@router.get("/boards/{board_id}/devices", response_model=List[DeviceResponse], tags=["Boards"])
def get_board_devices(
    board_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lấy danh sách devices của board"""
    board = db.query(Board).filter(Board.id == board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    if board.home_id:
        check_home_access(board.home_id, current_user, db)
    
    devices = db.query(Device).filter(Device.board_id == board_id).all()
    return devices

@router.get("/rooms/{room_id}/devices", response_model=List[DeviceResponse], tags=["Rooms"])
def get_room_devices(
    room_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lấy danh sách devices trong room"""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    check_home_access(room.home_id, current_user, db)
    
    devices = db.query(Device).filter(Device.room_id == room_id).all()
    return devices

@router.get("/homes/{home_id}/devices", response_model=List[DeviceResponse], tags=["Homes"])
def get_home_devices(
    home_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lấy danh sách devices trong home.
    """
    home = db.query(Home).filter(Home.id == home_id).first() 
    if not home:
        raise HTTPException(status_code=404, detail="Home not found")
    
    check_home_access(home_id, current_user, db)

    devices = db.query(Device).join(Board).filter(Board.home_id == home_id).all()
    return devices

@router.get("/{device_id}", response_model=DeviceResponse)
def get_device(
    device_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Chi tiết device"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    board = db.query(Board).filter(Board.id == device.board_id).first()
    if board and board.home_id:
        check_home_access(board.home_id, current_user, db)
    
    return device

@router.put("/{device_id}", response_model=DeviceResponse)
def update_device(
    device_id: int,
    device_update: DeviceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cập nhật device (tên, room)"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    board = db.query(Board).filter(Board.id == device.board_id).first()
    if board and board.home_id:
        check_home_access(board.home_id, current_user, db, required_role=RoleEnum.admin)
    
    if device_update.name is not None:
        device.name = device_update.name
    
    if device_update.room_id is not None:
        # Verify room exists and belongs to same home
        room = db.query(Room).filter(Room.id == device_update.room_id).first()
        if not room:
            raise HTTPException(status_code=404, detail="Room not found")
        if board and room.home_id != board.home_id:
            raise HTTPException(status_code=400, detail="Room must be in same home")
        device.room_id = device_update.room_id
    
    db.commit()
    db.refresh(device)
    return device

@router.post("/{device_id}/control")
def control_device(
    device_id: int,
    control: DeviceControl,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Điều khiển device"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    board = db.query(Board).filter(Board.id == device.board_id).first()
    if board and board.home_id:
        check_home_access(board.home_id, current_user, db, required_role=RoleEnum.member)

    if not device.is_online:
        raise HTTPException(
            status_code=400, 
            detail="Device is currently offline. Please check connection."
        )

    # VALIDATE COMMAND
    is_valid = board_profile_service.validate_device_command(
        board.board_type,
        device.capability_index,
        control.command,
        control.value
    )
    
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid command '{control.command}' with value '{control.value}' for device type '{device.device_type}'"
        )
    
    # SEND MQTT COMMAND 
    try:
        success = mqtt_service.send_device_command(
            board.mac_address,
            device.capability_index,
            control.command,
            control.value
        )
        
        if not success:
            raise HTTPException(
                status_code=503,
                detail="Failed to send command to device (MQTT Error)"
            )
            
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"MQTT Connection Error: {str(e)}")

    # UPDATE DB & LOG 
    previous_status = device.status.copy() if device.status else {}
    
    # Build new status based on command
    if control.command == "turn_on":
        new_status = {
            "state": "on",
            "timeout": None
        }
    elif control.command == "turn_off":
        new_status = {
            "state": "off",
            "timeout": None
        }
    elif control.command == "set_timeout":
        new_status = {
            "state": "on",
            "timeout": control.value
        }
        
    device.status = new_status
    device.is_online = True
    
    log = DeviceLog(
        device_id=device.id,
        action=f"{control.command}={control.value}",
        previous_status=previous_status,
        new_status=new_status
    )
    db.add(log)
    db.commit()
    
    return {"message": "Command sent", "status": new_status}

@router.get("/{device_id}/status")
def get_device_status(
    device_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Trạng thái realtime của device"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    board = db.query(Board).filter(Board.id == device.board_id).first()
    if board and board.home_id:
        check_home_access(board.home_id, current_user, db)
    
    return {
        "device_id": device.id,
        "status": device.status,
        "is_online": device.is_online,
        "last_seen": device.last_seen
    }

@router.get("/{device_id}/logs", response_model=List[DeviceLogResponse])
def get_device_logs(
    device_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = 100
):
    """Lịch sử logs của device"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    board = db.query(Board).filter(Board.id == device.board_id).first()
    if board and board.home_id:
        check_home_access(board.home_id, current_user, db)
    
    logs = db.query(DeviceLog).filter(
        DeviceLog.device_id == device_id
    ).order_by(DeviceLog.timestamp.desc()).limit(limit).all()
    
    return logs

@router.get("/{device_id}/capabilities")
def get_device_capabilities(
    device_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lấy capabilities của device từ board profile"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    board = db.query(Board).filter(Board.id == device.board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    if board.home_id:
        check_home_access(board.home_id, current_user, db)
    
    capability = board_profile_service.get_device_capabilities(
        board.board_type,
        device.capability_index
    )
    
    if not capability:
        raise HTTPException(status_code=404, detail="Device capabilities not found")
    
    return capability