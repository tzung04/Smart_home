from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
import random
import string
from app.database import get_db
from app.utils.security import verify_password, get_password_hash, create_access_token, create_refresh_token, decode_token
from app.config import settings
from app.models.user import User
from app.models.firmware import PasswordResetOTP
from app.schemas.user import UserCreate, UserLogin, UserResponse, TokenResponse, ForgotPasswordRequest, VerifyOTPRequest, ResetPasswordRequest
from app.services.email_service import email_service

router = APIRouter()

@router.post("/register", response_model=UserResponse)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """Đăng ký tài khoản mới"""
    # Check if email exists
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    user = User(
        email=user_in.email,
        full_name=user_in.full_name,
        hashed_password=get_password_hash(user_in.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user

@router.post("/login", response_model=TokenResponse)
def login(user_in: UserLogin, db: Session = Depends(get_db)):
    """Đăng nhập"""
    user = db.query(User).filter(User.email == user_in.email).first()
    
    if not user or not verify_password(user_in.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }

@router.post("/refresh", response_model=TokenResponse)
def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    """Refresh access token"""
    payload = decode_token(refresh_token)
    
    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type"
        )
    
    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    new_access_token = create_access_token(data={"sub": str(user.id)})
    new_refresh_token = create_refresh_token(data={"sub": str(user.id)})
    
    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }

@router.post("/forgot-password")
async def forgot_password(request: ForgotPasswordRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Yêu cầu OTP reset mật khẩu"""
    user = db.query(User).filter(User.email == request.email).first()
    
    if not user:
        # Don't reveal if email exists
        return {"message": "If email exists, OTP has been sent"}
    
    # Generate 6-digit OTP
    otp = ''.join(random.choices(string.digits, k=6))
    
    # Create OTP record
    otp_record = PasswordResetOTP(
        user_id=user.id,
        otp=get_password_hash(otp),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
        attempts_left=settings.OTP_MAX_ATTEMPTS
    )
    db.add(otp_record)
    db.commit()
    
    # send email
    subject = "Mã OTP đặt lại mật khẩu"
    body = (
        f"Xin chào {user.full_name},\n\n"
        f"Mã OTP của bạn là: {otp}\n"
        f"Mã sẽ hết hạn sau {settings.OTP_EXPIRE_MINUTES} phút.\n"
    )
    background_tasks.add_task(
        email_service.send_email, 
        to=user.email, 
        subject=subject, 
        body=body
    )
    
    return {"message": "OTP has been sent to your Email. Check your email for OTP"}  

@router.post("/verify-otp")
def verify_otp(request: VerifyOTPRequest, db: Session = Depends(get_db)):
    """Xác thực OTP"""
    user = db.query(User).filter(User.email == request.email).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get latest OTP
    otp_record = db.query(PasswordResetOTP).filter(
        PasswordResetOTP.user_id == user.id,
        PasswordResetOTP.used == False,
        PasswordResetOTP.expires_at > datetime.now(timezone.utc)
    ).order_by(PasswordResetOTP.created_at.desc()).first()
    
    if not otp_record:
        raise HTTPException(status_code=400, detail="OTP expired or not found")
    
    if otp_record.attempts_left <= 0:
        raise HTTPException(status_code=400, detail="Too many attempts")
    
    if not verify_password(request.otp, otp_record.otp):
        otp_record.attempts_left -= 1
        db.commit()
        raise HTTPException(
            status_code=400,
            detail=f"Invalid OTP. {otp_record.attempts_left} attempts left"
        )
    
    return {"message": "OTP verified successfully"}

@router.post("/reset-password")
def reset_password(request: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Reset mật khẩu với OTP"""
    user = db.query(User).filter(User.email == request.email).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Verify OTP
    otp_record = db.query(PasswordResetOTP).filter(
        PasswordResetOTP.user_id == user.id,
        PasswordResetOTP.used == False,
        PasswordResetOTP.expires_at > datetime.now(timezone.utc)
    ).order_by(PasswordResetOTP.created_at.desc()).first()
    
    if not otp_record or not verify_password(request.otp, otp_record.otp):
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")
    
    # Update password
    user.hashed_password = get_password_hash(request.new_password)
    otp_record.used = True
    db.commit()
    
    return {"message": "Password reset successfully"}