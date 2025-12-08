from fastapi import APIRouter
from app.api.endpoints import auth, users, homes, rooms, boards, devices, firmwares

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(homes.router, prefix="/homes", tags=["Homes"])
api_router.include_router(rooms.router, prefix="/rooms", tags=["Rooms"])
api_router.include_router(boards.router, prefix="/boards", tags=["Boards"])
api_router.include_router(devices.router, prefix="/devices", tags=["Devices"])
api_router.include_router(firmwares.router, prefix="/firmwares", tags=["Firmwares"])