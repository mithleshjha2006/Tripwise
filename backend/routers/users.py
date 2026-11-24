from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.models.users import User
from backend.schemas.users import UserCreate
from backend.core.security import (
    hash_password,
    verify_password,
    create_access_token
)

user_router = APIRouter(prefix="/users", tags=["Users"])


@user_router.post("/register", status_code=201)
def register_user(
    register_data: UserCreate,
    db: Session = Depends(get_db)
):
    if db.query(User).filter(
        User.email == register_data.email
    ).first():
        raise HTTPException(
            status_code=409,
            detail="Email already exists"
        )

    hashed_password = hash_password(register_data.password)

    new_user = User(
        email=register_data.email,
        hashed_password=hashed_password
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "id": new_user.id,
        "email": new_user.email
    }


@user_router.post("/login", status_code=200)
def login_user(
    login_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == login_data.username
    ).first()

    if user is None or not verify_password(
        login_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token = create_access_token(user.email)

    return {
        "access_token": token,
        "token_type": "bearer"
    }