from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app.utils.security import decode_token
from app.models.user import User
from app.models.home import Home, HomeMembership, RoleEnum

security = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    token = credentials.credentials
    payload = decode_token(token)
    
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type"
        )
    
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )
    
    user = db.query(User).filter(User.id == int(user_id)).first()
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    return user

def check_home_access(
    home_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    required_role: RoleEnum = RoleEnum.member
) -> Home:
    home = db.query(Home).filter(Home.id == home_id).first()
    
    if not home:
        raise HTTPException(status_code=404, detail="Home not found")
    
    # Check if owner
    if home.owner_id == user.id:
        return home
    
    # Check membership
    membership = db.query(HomeMembership).filter(
        HomeMembership.home_id == home_id,
        HomeMembership.user_id == user.id
    ).first()
    
    if not membership:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Role hierarchy
    role_hierarchy = {
        RoleEnum.owner: 4,
        RoleEnum.admin: 3,
        RoleEnum.member: 2,
        RoleEnum.guest: 1
    }
    
    if role_hierarchy.get(membership.role, 0) < role_hierarchy.get(required_role, 0):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    return home