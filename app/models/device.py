from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class Device(Base):
    __tablename__ = "devices"
    
    id = Column(Integer, primary_key=True, index=True)
    board_id = Column(Integer, ForeignKey("boards.id"), nullable=False)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=True)
    device_type = Column(String, nullable=False)
    capability_index = Column(Integer)
    gpio_pin = Column(Integer)
    mqtt_topic = Column(String, unique=True)
    name = Column(String, nullable=False)
    status = Column(JSON, default={})
    is_online = Column(Boolean, default=False)
    last_seen = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    board = relationship("Board", back_populates="devices")
    room = relationship("Room", back_populates="devices")
    device_logs = relationship("DeviceLog", back_populates="device", cascade="all, delete-orphan")

class DeviceLog(Base):
    __tablename__ = "device_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    action = Column(String, nullable=False)
    previous_status = Column(JSON)
    new_status = Column(JSON)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    device = relationship("Device", back_populates="device_logs")