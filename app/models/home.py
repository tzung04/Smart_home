from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.database import Base

class Home(Base):
    __tablename__ = "homes"
    
    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    address = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    owner = relationship("User", back_populates="owned_homes", foreign_keys=[owner_id])
    memberships = relationship("HomeMembership", back_populates="home", cascade="all, delete-orphan")
    rooms = relationship("Room", back_populates="home", cascade="all, delete-orphan")
    boards = relationship("Board", back_populates="home", cascade="all, delete-orphan")

class RoleEnum(str, enum.Enum):
    owner = "owner"
    admin = "admin"
    member = "member"
    guest = "guest"

class HomeMembership(Base):
    __tablename__ = "home_memberships"
    
    id = Column(Integer, primary_key=True, index=True)
    home_id = Column(Integer, ForeignKey("homes.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role = Column(Enum(RoleEnum), nullable=False, default=RoleEnum.member)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    home = relationship("Home", back_populates="memberships")
    user = relationship("User", back_populates="memberships")

class Room(Base):
    __tablename__ = "rooms"
    
    id = Column(Integer, primary_key=True, index=True)
    home_id = Column(Integer, ForeignKey("homes.id"), nullable=False)
    name = Column(String, nullable=False)
    room_type = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    home = relationship("Home", back_populates="rooms")
    devices = relationship("Device", back_populates="room")