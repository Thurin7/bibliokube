"""Hachage des mots de passe et jetons JWT."""

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

# os.environ[...] (et non os.getenv) : sans secret, le service refuse de démarrer.
JWT_SECRET = os.environ["JWT_SECRET"]
ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(hours=1)

# Lit l'en-tête « Authorization: Bearer <jeton> » de la requête.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


def hash_password(password: str) -> str:
    # gensalt() ajoute un sel aléatoire : deux mots de passe identiques
    # donnent deux empreintes différentes.
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    # bcrypt refuse les mots de passe de plus de 72 octets.
    if len(password.encode()) > 72:
        return False
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(username: str) -> str:
    expires_at = datetime.now(timezone.utc) + TOKEN_LIFETIME
    return jwt.encode({"sub": username, "exp": expires_at}, JWT_SECRET, ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme)) -> str:
    """Vérifie la signature et la date d'expiration, puis renvoie l'utilisateur."""
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])["sub"]
    except (jwt.InvalidTokenError, KeyError):
        raise HTTPException(401, "Session expirée, reconnecte-toi.")
