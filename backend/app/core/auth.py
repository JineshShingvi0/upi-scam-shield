from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import httpx
import jwt
from jwt import PyJWKClient
from app.core.config import get_settings

security = HTTPBearer(auto_error=False)
_jwks_client: PyJWKClient | None = None


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        settings = get_settings()
        jwks_url = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
        _jwks_client = PyJWKClient(jwks_url, cache_keys=True)
    return _jwks_client


def _verify_token(token: str) -> dict:
    settings = get_settings()

    # 1. Fast local verification via Supabase JWKS (asymmetric ES256/RS256 keys)
    try:
        signing_key = _get_jwks_client().get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
        )
        meta = payload.get("user_metadata") or {}
        return {
            "id": payload["sub"],
            "email": payload.get("email", ""),
            "full_name": meta.get("full_name") or meta.get("name") or "",
            "avatar_url": meta.get("avatar_url") or meta.get("picture") or "",
        }
    except Exception:
        pass

    # 2. Universal fallback via Supabase Auth API (covers HS256 & revoked sessions)
    try:
        resp = httpx.get(
            f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/user",
            headers={
                "Authorization": f"Bearer {token}",
                "apikey": settings.SUPABASE_PUBLISHABLE_KEY,
            },
            timeout=5.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            meta = data.get("user_metadata") or {}
            return {
                "id": data["id"],
                "email": data.get("email", ""),
                "full_name": meta.get("full_name") or meta.get("name") or "",
                "avatar_url": meta.get("avatar_url") or meta.get("picture") or "",
            }
    except Exception:
        pass

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired Supabase login session. Please sign in with Google again.",
    )


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> dict | None:
    if not credentials or not credentials.credentials:
        return None
    try:
        return _verify_token(credentials.credentials)
    except HTTPException:
        return None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> dict:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in with Google to perform this action.",
        )
    return _verify_token(credentials.credentials)
