from pydantic import BaseModel, field_validator, ValidationInfo
from datetime import datetime
from typing import Literal, Optional, Dict, Any

class DeviceUpdate(BaseModel):
    name: Optional[str] = None
    room_id: Optional[int] = None

class DeviceControl(BaseModel):
    """
    Device Control 
    
    Commands:
    - "turn_on": Bật relay
    - "turn_off": Tắt relay
    - "set_timeout": Bật relay với timeout (tự động tắt)
    """
    command: Literal["turn_on", "turn_off", "set_timeout"]
    value: Optional[int] = None  # Chỉ dùng cho set_timeout (seconds)
    
    @field_validator('value')
    def validate_timeout(cls, v, info: ValidationInfo):
        """Validate timeout value nếu command = set_timeout"""
        if info.data.get('command') == 'set_timeout':
            if v is None:
                raise ValueError('set_timeout requires value (seconds)')
            if not isinstance(v, int):
                raise ValueError('timeout value must be integer')
            if v <= 0:
                raise ValueError('timeout must be > 0')
            if v > 86400:  # Max 24 hours
                raise ValueError('timeout max is 86400 seconds (24 hours)')
        return v

class DeviceResponse(BaseModel):
    id: int
    board_id: int
    room_id: Optional[int]
    device_type: str
    capability_index: Optional[int]
    gpio_pin: Optional[int]
    mqtt_topic: Optional[str]
    name: str
    status: Dict[str, Any]
    is_online: bool
    last_seen: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True

class DeviceLogResponse(BaseModel):
    id: int
    device_id: int
    action: str
    previous_status: Optional[Dict[str, Any]]
    new_status: Optional[Dict[str, Any]]
    timestamp: datetime
    
    class Config:
        from_attributes = True
