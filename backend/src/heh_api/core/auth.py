"""Pinned issuer/JWKS verification; no caller-supplied URL or symmetric JWT authority."""

import uuid
from typing import Any

import jwt
from fastapi import HTTPException
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError

MAX_ACCESS_TOKEN_SECONDS = 3600


class IdentityVerifier:
    def __init__(self, project_url: str) -> None:
        self.issuer = f"{project_url}/auth/v1"
        self.keys = PyJWKClient(f"{self.issuer}/.well-known/jwks.json", timeout=3, lifespan=300)

    def verify(self, token: str) -> str:
        try:
            if len(token) > 8192:
                raise ValueError("Token too long")
            header = jwt.get_unverified_header(token)
            if header.get("alg") not in {"RS256", "ES256"} or not isinstance(
                header.get("kid"), str
            ):
                raise ValueError("Unapproved signing algorithm/key")
            key = self.keys.get_signing_key_from_jwt(token)
            claims: dict[str, Any] = jwt.decode(
                token,
                key.key,
                algorithms=["RS256", "ES256"],
                audience="authenticated",
                issuer=self.issuer,
                leeway=10,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
            subject = str(uuid.UUID(claims["sub"]))
            if (
                claims.get("role") != "authenticated"
                or claims.get("is_anonymous", False)
                or claims["exp"] - claims["iat"] > MAX_ACCESS_TOKEN_SECONDS
            ):
                raise ValueError("Unapproved identity or token lifetime")
            return subject
        except PyJWKClientConnectionError:
            raise HTTPException(503, "Kimlik doğrulama hizmetine ulaşılamıyor.") from None
        except (jwt.PyJWTError, ValueError, TypeError, KeyError):
            raise HTTPException(
                401,
                "Geçersiz veya süresi dolmuş oturum.",
                headers={
                    "WWW-Authenticate": "Bearer",
                    "Cache-Control": "no-store",
                },
            ) from None
