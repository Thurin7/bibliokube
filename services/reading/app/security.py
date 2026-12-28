"""Vérification des jetons JWT créés par le service auth."""

import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

JWT_SECRET = os.environ["JWT_SECRET"]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme)) -> str:
    # Les deux services partagent JWT_SECRET. reading vérifie donc la signature
    # lui-même, sans appeler auth : si auth tombe, les listes restent accessibles.
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])["sub"]
    except (jwt.InvalidTokenError, KeyError):
        raise HTTPException(401, "Session expirée, reconnecte-toi.")
