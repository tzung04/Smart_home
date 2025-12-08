from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Enum, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.database import Base

class Firmware(Base):
    __tablename__ = "firmwares"
    
    id = Column(Integer, primary_key=True, index=True)
    board_type = Column(String, nullable=False)
    version = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    release_notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    ota_logs = relationship("OTALog", back_populates="firmware")

class OTAStatusEnum(str, enum.Enum):
    pending = "pending"
    downloading = "downloading"
    flashing = "flashing"
    success = "success"
    failed = "failed"

class OTALog(Base):
    __tablename__ = "ota_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    board_id = Column(Integer, ForeignKey("boards.id"), nullable=False)
    firmware_id = Column(Integer, ForeignKey("firmwares.id"), nullable=False)
    status = Column(Enum(OTAStatusEnum), default=OTAStatusEnum.pending)
    details = Column(Text)
    requested_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))
    
    # Relationships
    board = relationship("Board", back_populates="ota_logs")
    firmware = relationship("Firmware", back_populates="ota_logs")

class PasswordResetOTP(Base):
    __tablename__ = "password_reset_otps"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    otp = Column(String, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    attempts_left = Column(Integer, default=3)
    used = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="password_resets")