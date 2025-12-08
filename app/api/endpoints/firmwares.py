from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timezone
import os
import shutil
from pathlib import Path

from app.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.firmware import Firmware, OTALog, OTAStatusEnum
from app.models.board import Board
from app.schemas.firmware import FirmwareResponse, OTATrigger, OTALogResponse
from app.services.mqtt_service import mqtt_service

router = APIRouter()

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
FIRMWARE_DIR = BASE_DIR / "firmwares"
os.makedirs(FIRMWARE_DIR, exist_ok=True)

@router.post("", response_model=FirmwareResponse, status_code=status.HTTP_201_CREATED)
def upload_firmware(
    board_type: str = Form(...),
    version: str = Form(...),
    release_notes: str = Form(""),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not file.filename.endswith(".bin"):
        raise HTTPException(status_code=400, detail="Only .bin files are allowed")

    existing = db.query(Firmware).filter(
        Firmware.board_type == board_type,
        Firmware.version == version
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=409, 
            detail=f"Firmware {board_type} version {version} already exists"
        )

    filename = f"{board_type}_{version}.bin"
    file_path = FIRMWARE_DIR / filename
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not save file: {str(e)}")
    
    firmware = Firmware(
        board_type=board_type,
        version=version,
        file_path=str(file_path),
        release_notes=release_notes
    )
    db.add(firmware)
    db.commit()
    db.refresh(firmware)
    
    return firmware

@router.get("", response_model=List[FirmwareResponse])
def get_firmwares(
    board_type: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Firmware)
    if board_type:
        query = query.filter(Firmware.board_type == board_type)
    return query.order_by(Firmware.created_at.desc()).all()

@router.get("/download/{filename}")
def download_firmware(filename: str):
    file_path = FIRMWARE_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Firmware file not found")
    
    return FileResponse(
        path=file_path, 
        filename=filename, 
        media_type="application/octet-stream"
    )

@router.get("/{firmware_id}", response_model=FirmwareResponse)
def get_firmware(
    firmware_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    firmware = db.query(Firmware).filter(Firmware.id == firmware_id).first()
    if not firmware:
        raise HTTPException(status_code=404, detail="Firmware not found")
    return firmware

@router.delete("/{firmware_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_firmware(
    firmware_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    firmware = db.query(Firmware).filter(Firmware.id == firmware_id).first()
    if not firmware:
        raise HTTPException(status_code=404, detail="Firmware not found")
    
    if firmware.file_path and os.path.exists(firmware.file_path):
        try:
            os.remove(firmware.file_path)
        except OSError:
            pass
    
    db.delete(firmware)
    db.commit()
    return None

@router.post("/boards/{board_id}/ota", response_model=OTALogResponse, tags=["Boards"])
def trigger_ota(
    board_id: int,
    ota_data: OTATrigger,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    board = db.query(Board).filter(Board.id == board_id).first()
    if not board:
        raise HTTPException(status_code=404, detail="Board not found")
    
    firmware = db.query(Firmware).filter(Firmware.id == ota_data.firmware_id).first()
    if not firmware:
        raise HTTPException(status_code=404, detail="Firmware not found")
    
    if firmware.board_type != board.board_type:
        raise HTTPException(
            status_code=400, 
            detail=f"Incompatible: Board '{board.board_type}' vs Firmware '{firmware.board_type}'"
        )

    if not board.is_online:
        raise HTTPException(status_code=400, detail="Board is currently offline")
    
    ota_log = OTALog(
        board_id=board_id,
        firmware_id=firmware.id,
        status=OTAStatusEnum.pending,
        requested_at=datetime.now(timezone.utc)
    )
    db.add(ota_log)
    db.commit()
    db.refresh(ota_log)
    
    # Generate Download URL
    base_url = str(request.base_url).rstrip("/")
    filename = os.path.basename(firmware.file_path)
    download_url = f"{base_url}/api/firmwares/download/{filename}"
    
    success = mqtt_service.send_ota_update(
        mac_address=board.mac_address,
        firmware_url=download_url,
        firmware_version=firmware.version
    )
    
    if not success:
        ota_log.status = OTAStatusEnum.failed
        ota_log.details = "Failed to publish MQTT message"
        db.commit()
        raise HTTPException(status_code=503, detail="Failed to send OTA command")

    return ota_log

@router.get("/boards/{board_id}/ota/status", response_model=OTALogResponse, tags=["Boards"])
def get_ota_status(
    board_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    ota_log = db.query(OTALog).filter(
        OTALog.board_id == board_id
    ).order_by(OTALog.requested_at.desc()).first()
    
    if not ota_log:
        raise HTTPException(status_code=404, detail="No OTA history found")
    return ota_log

@router.get("/ota-logs", response_model=List[OTALogResponse])
def get_ota_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = 100
):
    return db.query(OTALog).order_by(OTALog.requested_at.desc()).limit(limit).all()