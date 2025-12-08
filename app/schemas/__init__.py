from app.schemas.user import UserBase, UserCreate, UserLogin, UserUpdate, UserPasswordUpdate, UserResponse, TokenResponse, ForgotPasswordRequest, VerifyOTPRequest, ResetPasswordRequest
from app.schemas.home import HomeBase, HomeCreate, HomeUpdate, HomeResponse, HomeMembershipCreate, HomeMembershipUpdate, HomeMembershipResponse
from app.schemas.board import BoardLogResponse, BoardPairConfirm, BoardPairingRequest, BoardResponse, BoardUpdate
from app.schemas.device import DeviceUpdate, DeviceResponse, DeviceControl, DeviceLogResponse
from app.schemas.firmware import FirmwareCreate, FirmwareResponse, OTATrigger, OTALogResponse

__all__ = [
    # User schemas
    "UserBase", "UserCreate", "UserResponse", "UserUpdate", "UserPasswordUpdate", "TokenResponse", "ForgotPasswordRequest", "VerifyOTPRequest", "ResetPasswordRequest", "UserLogin",
    
    # Home schemas
    "HomeBase", "HomeCreate", "HomeUpdate", "HomeResponse", "HomeMembershipCreate", "HomeMembershipUpdate", "HomeMembershipResponse", 
    
    # Board schemas
    "BoardLogResponse", "BoardPairConfirm", "BoardPairingRequest", "BoardResponse", "BoardUpdate",
    
    # Device schemas
    "DeviceUpdate", "DeviceResponse", "DeviceControl", "DeviceLogResponse",

    # Firmware schemas
    "FirmwareCreate", "FirmwareResponse", "OTATrigger", "OTALogResponse"
]

