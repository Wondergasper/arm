"""JWT authentication middleware."""
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

from arm.config.settings import settings


class TokenData(BaseModel):
    """JWT token data."""

    sub: str  # Subject (username)
    exp: datetime  # Expiration
    iat: datetime  # Issued at
    roles: list[str] = []  # User roles


class UserCredentials(BaseModel):
    """User credentials for login."""

    username: str
    password: str


# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT settings
SECRET_KEY = settings.security.jwt_secret_key
ALGORITHM = settings.security.jwt_algorithm
ACCESS_TOKEN_EXPIRE_MINUTES = settings.security.jwt_expire_minutes


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash.

    Args:
        plain_password: Plain text password
        hashed_password: Hashed password

    Returns:
        True if password matches
    """
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash password.

    Args:
        password: Plain text password

    Returns:
        Hashed password
    """
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token.

    Args:
        data: Token payload data
        expires_delta: Optional custom expiration

    Returns:
        JWT token string
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        )

    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[TokenData]:
    """Decode JWT access token.

    Args:
        token: JWT token string

    Returns:
        TokenData if valid, None otherwise
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            return None

        return TokenData(
            sub=username,
            exp=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
            iat=datetime.fromtimestamp(payload["iat"], tz=timezone.utc),
            roles=payload.get("roles", []),
        )
    except JWTError:
        return None


def authenticate_user(username: str, password: str) -> Optional[dict]:
    """Authenticate user with username and password.

    In production, this would query the database.
    For now, uses simple hardcoded credentials for demo.

    Args:
        username: Username
        password: Password

    Returns:
        User dict if authenticated, None otherwise
    """
    # Demo users - in production, load from database
    users = {
        "admin": {
            "username": "admin",
            "password": get_password_hash("admin123"),  # Change in production!
            "roles": ["admin", "developer", "client"],
        },
        "developer": {
            "username": "developer",
            "password": get_password_hash("dev123"),
            "roles": ["developer", "client"],
        },
        "client": {
            "username": "client",
            "password": get_password_hash("client123"),
            "roles": ["client"],
        },
    }

    user = users.get(username)
    if not user:
        return None

    if not verify_password(password, user["password"]):
        return None

    return {
        "username": user["username"],
        "roles": user["roles"],
    }


# FastAPI dependency for authentication
async def get_current_user(token: str) -> TokenData:
    """Get current user from token.

    Args:
        token: JWT token from Authorization header

    Returns:
        TokenData with user information

    Raises:
        HTTPException: If token is invalid
    """
    from fastapi import HTTPException, status

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token_data = decode_access_token(token)
    if token_data is None:
        raise credentials_exception

    return token_data


def require_role(required_role: str):
    """Create dependency that requires specific role.

    Args:
        required_role: Role required for access

    Returns:
        Dependency function
    """
    from fastapi import Depends, HTTPException, status

    async def role_checker(current_user: TokenData = Depends(get_current_user)):
        if required_role not in current_user.roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {required_role}",
            )
        return current_user

    return role_checker
