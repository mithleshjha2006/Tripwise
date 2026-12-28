from pwdlib import PasswordHash
import jwt
from backend.core.config import SECRET_KEY,ALGORITHM
from datetime import datetime,timedelta,timezone
pwd_context = PasswordHash.recommended()

def hash_password(plain_password:str):
    return pwd_context.hash(plain_password)

def verify_password(plain_password:str,hashed_password:str):
    return pwd_context.verify(plain_password,hashed_password)

def create_access_token(user_email:str):
    expire = datetime.now(timezone.utc) + timedelta(minutes=30)
    payload = {
        "sub":user_email,
        "exp":expire
    }
    token = jwt.encode(payload,SECRET_KEY,algorithm=ALGORITHM)
    return token

def verify_token(token:str):
    verification_token = jwt.decode(token,SECRET_KEY,algorithms=[ALGORITHM])
    return verification_token

