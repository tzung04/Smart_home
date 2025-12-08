from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class Board(Base):
    __tablename__ = "boards"
    
    id = Column(Integer, primary_key=True, index=True)
    home_id = Column(Integer, ForeignKey("homes.id"), nullable=True)
    name = Column(String, nullable=False, default="New Board")
    mac_address = Column(String, unique=True, nullable=False, index=True)
    board_type = Column(String, nullable=False)
    ip_address = Column(String)
    firmware_version = Column(String)
    mqtt_lwt_topic = Column(String, unique=True)
    pairing_token = Column(String, unique=True)
    is_paired = Column(Boolean, default=False)
    is_online = Column(Boolean, default=False)
    last_seen = Column(DateTime(timezone=True))
    last_connect = Column(DateTime(timezone=True))
    last_disconnect = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    home = relationship("Home", back_populates="boards")
    devices = relationship("Device", back_populates="board", cascade="all, delete-orphan")
    board_logs = relationship("BoardLog", back_populates="board", cascade="all, delete-orphan")
    ota_logs = relationship("OTALog", back_populates="board", cascade="all, delete-orphan")

class BoardLog(Base):
    __tablename__ = "board_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    board_id = Column(Integer, ForeignKey("boards.id"), nullable=False)
    event = Column(String, nullable=False)
    details = Column(Text)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    board = relationship("Board", back_populates="board_logs")