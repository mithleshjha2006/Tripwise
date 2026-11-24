from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import jwt

from backend.database.connection import get_db
from backend.core.security import verify_token
from backend.models.users import User


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/users/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"}
    )

    # 1. Verify JWT
    try:
        payload = verify_token(token)
    except jwt.InvalidTokenError:
        raise credentials_exception

    # 2. Extract email from JWT
    email = payload.get("sub")

    if email is None:
        raise credentials_exception

    # 3. Find user in database
    user = db.query(User).filter(User.email == email).first()

    # 4. Verify user exists
    if user is None:
        raise credentials_exception

    # 5. Return authenticated user
    return user