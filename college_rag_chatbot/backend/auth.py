"""
Authentication Module for College RAG Chatbot
Handles admin login, password hashing, and session management
"""

from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from typing import Optional
import hashlib
import secrets

from . import models

# Security
security = HTTPBasic()

# Router
router = APIRouter(prefix="/api/auth", tags=["Authentication"])


# ============== Pydantic Models ==============

class UserCreate(BaseModel):
    username: str
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    role: str


class LoginResponse(BaseModel):
    success: bool
    message: str
    user: Optional[UserResponse] = None


# ============== Helper Functions ==============

def hash_password(password: str) -> str:
    """Hash a password using SHA-256 with a salt (simpler than bcrypt, but works offline)"""
    # For MVP, using simple SHA-256 hash
    # In production, consider fixing bcrypt or using argon2
    salt = "college_rag_chatbot_salt_2024"
    salted = f"{salt}{password}{salt}"
    return hashlib.sha256(salted.encode()).hexdigest()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return hash_password(plain_password) == hashed_password


def authenticate_user(username: str, password: str) -> Optional[dict]:
    """Authenticate a user by username and password"""
    user = models.get_user_by_username(username)
    if not user:
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return user


def get_current_user(credentials: HTTPBasicCredentials = Depends(security)) -> dict:
    """Dependency to get current authenticated user"""
    user = authenticate_user(credentials.username, credentials.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return user


# ============== API Endpoints ==============

@router.post("/register", response_model=LoginResponse)
async def register(user_data: UserCreate):
    """
    Register a new admin user
    Only for initial setup - in production, this should be protected
    """
    # Check if user already exists
    existing_user = models.get_user_by_username(user_data.username)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists"
        )
    
    # Hash password and create user
    password_hash = hash_password(user_data.password)
    user_id = models.create_user(user_data.username, password_hash)
    
    return LoginResponse(
        success=True,
        message="User registered successfully",
        user=UserResponse(id=user_id, username=user_data.username, role="admin")
    )


@router.post("/login", response_model=LoginResponse)
async def login(user_data: UserLogin):
    """
    Login endpoint - validates credentials
    """
    user = authenticate_user(user_data.username, user_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
    
    return LoginResponse(
        success=True,
        message="Login successful",
        user=UserResponse(id=user["id"], username=user["username"], role=user["role"])
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    """
    Get current authenticated user info
    """
    return UserResponse(
        id=current_user["id"],
        username=current_user["username"],
        role=current_user["role"]
    )


@router.post("/setup")
async def initial_setup():
    """
    Create default admin user if no users exist
    Default credentials: admin / admin123
    CHANGE THIS IN PRODUCTION!
    """
    existing_user = models.get_user_by_username("admin")
    if existing_user:
        return {"message": "Admin user already exists", "created": False}
    
    password_hash = hash_password("admin123")
    models.create_user("admin", password_hash, "admin")
    
    return {
        "message": "Default admin user created",
        "created": True,
        "username": "admin",
        "password": "admin123",
        "warning": "Please change the default password!"
    }
