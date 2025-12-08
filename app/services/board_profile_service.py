"""
Board Profile Service
Load board profiles và auto-create devices
"""
import json
import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from app.models.device import Device
from app.models.board import Board

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
BOARD_PROFILES_DIR = BASE_DIR / "board_profiles"

class BoardProfileService:
    """Service quản lý board profiles"""
    
    def __init__(self):
        self.profiles: Dict[str, Dict] = {}
        self._load_all_profiles()
    
    def _load_all_profiles(self):
        """Load tất cả board profiles từ thư mục"""
        if not os.path.exists(BOARD_PROFILES_DIR):
            logger.warning(f"Board profiles directory not found at: {BOARD_PROFILES_DIR}")
            # Tạo thư mục mẫu nếu chưa có để tránh crash
            os.makedirs(BOARD_PROFILES_DIR, exist_ok=True)
            return
        
        count = 0
        for filename in os.listdir(BOARD_PROFILES_DIR):
            if filename.endswith('.json'):
                filepath = os.path.join(BOARD_PROFILES_DIR, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        profile = json.load(f)
                        board_type = profile.get('board_type')
                        if board_type:
                            self.profiles[board_type] = profile
                            count += 1
                        else:
                            logger.warning(f"Profile missing board_type: {filename}")
                except Exception as e:
                    logger.error(f"Failed to load profile {filename}: {e}")
        
        logger.info(f"Loaded {count} board profiles from {BOARD_PROFILES_DIR}")
    
    def get_profile(self, board_type: str) -> Optional[Dict]:
        return self.profiles.get(board_type)
    
    def list_profiles(self) -> List[Dict]:
        """Lấy danh sách tất cả board profiles"""
        return [
            {
                "board_type": p["board_type"],
                "name": p.get("name", "Unknown"),
                "description": p.get("description", ""),
                "manufacturer": p.get("manufacturer", "Generic"),
                "capabilities_count": len(p.get("capabilities", []))
            }
            for p in self.profiles.values()
        ]
    
    def create_devices_from_profile(
        self,
        db: Session,
        board: Board
    ) -> List[Device]:
        """
        Tự động tạo hoặc cập nhật devices từ board profile\
        """
        profile = self.get_profile(board.board_type)
        if not profile:
            logger.error(f"Cannot create devices: Profile not found for {board.board_type}")
            return []
        
        capabilities = profile.get("capabilities", [])
        created_devices = []
        
        for cap in capabilities:
            try:
                # Kiểm tra xem device này đã tồn tại chưa
                capability_index = cap.get("index")
                existing_device = db.query(Device).filter(
                    Device.board_id == board.id,
                    Device.capability_index == capability_index
                ).first()

                if existing_device:
                    # Nếu tồn tại -> Cập nhật thông tin (phòng trường hợp profile thay đổi)
                    logger.info(f"Device exists, updating info: {existing_device.name}")
                    self._update_device_from_capability(existing_device, cap)
                    created_devices.append(existing_device)
                else:
                    # Nếu chưa -> Tạo mới
                    device = self._create_device_from_capability(db, board, cap)
                    created_devices.append(device)
                    logger.info(f"Created new device: {device.name}")
                    
            except Exception as e:
                logger.error(f"Failed to process capability {cap}: {e}")
        
        db.commit()
        return created_devices
    
    def _create_device_from_capability(
        self,
        db: Session,
        board: Board,
        capability: Dict
    ) -> Device:
        device_type = capability.get("type")
        capability_index = capability.get("index")
        name = capability.get("name", f"{device_type.title()} {capability_index}")
        gpio_pin = capability.get("gpio")
        
        mqtt_topic = f"/devices/{board.mac_address}/{capability_index}/status"
        status = self._build_initial_status(capability)
        
        device = Device(
            board_id=board.id,
            room_id=None,
            device_type=device_type,
            capability_index=capability_index,
            gpio_pin=gpio_pin,
            mqtt_topic=mqtt_topic,
            name=name,
            status=status,
            is_online=True 
        )
        db.add(device)
        return device

    def _update_device_from_capability(self, device: Device, capability: Dict):
        """Helper để cập nhật thông tin device nếu profile thay đổi"""
        device.name = capability.get("name", device.name) 
        pass

    def _build_initial_status(self, capability: Dict) -> Dict:
        device_type = capability.get("type")
        
        if device_type == "relay":
            return {"state": capability.get("default_state", "off")}
        elif device_type in ["temperature", "humidity", "dht22"]:
            return {"value": 0.0, "unit": capability.get("unit", "")}
        elif device_type == "rgb":
            return {"state": "off", "color": "#FFFFFF", "brightness": 100}
        
        return {}
    
    def get_device_capabilities(self, board_type: str, capability_index: int) -> Optional[Dict]:
        profile = self.get_profile(board_type)
        if not profile:
            return None
        
        for cap in profile.get("capabilities", []):
            if cap.get("index") == capability_index:
                return cap
        return None
    
    def validate_device_command(
        self,
        board_type: str,
        capability_index: int,
        command: str,
        value: Any
    ) -> bool:
        
        capability = self.get_device_capabilities(board_type, capability_index)
        if not capability:
            return False
        
        device_type = capability.get("type")
        
        # Relay Control
        if device_type == "relay":
            if command == "turn_on":
                return True
            if command == "turn_off" :
                return True
            if command == "set_timeout" and isinstance(value, int) and value >= 0:
                return True

        return False
    
    def reload_profiles(self):
        self.profiles.clear()
        self._load_all_profiles()
        logger.info("Board profiles reloaded")

# Singleton instance
board_profile_service = BoardProfileService()