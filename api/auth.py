"""Demo-user sign-in with JWTs.

The three demo users (data/seed/users.yaml) sign in by name and get a signed token. Every
/chat request must send it; retrieval filters chunks by the groups of the user the token
was issued to, never by anything in the question or from the model.
"""

from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
import yaml
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from api.config import get_settings

ALGORITHM = "HS256"


class User(BaseModel):
    username: str
    name: str
    department: str
    groups: list[str]


@lru_cache
def demo_users() -> dict[str, User]:
    data = yaml.safe_load(get_settings().users_file.read_text(encoding="utf-8"))
    return {u["username"]: User(**u) for u in data["users"]}


def issue_token(user: User) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    claims = {
        "sub": user.username,
        "name": user.name,
        "groups": user.groups,
        "iat": now,
        "exp": now + timedelta(minutes=s.jwt_ttl_minutes),
    }
    return jwt.encode(claims, s.jwt_secret, algorithm=ALGORITHM)


def verify_token(token: str) -> User:
    """The user a token was issued to. Raises jwt.InvalidTokenError if it is forged or expired."""
    claims = jwt.decode(
        token, get_settings().jwt_secret, algorithms=[ALGORITHM], options={"require": ["exp"]}
    )
    user = demo_users().get(claims["sub"])
    if user is None:
        raise jwt.InvalidTokenError("unknown user")
    # Groups come from the user list, not the token, so removing someone from a group takes
    # effect at once instead of when their token expires.
    return user


_bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> User:  # noqa: B008
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in first")
    try:
        return verify_token(creds.credentials)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
