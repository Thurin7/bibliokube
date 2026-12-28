"""Service auth : création de compte, connexion et délivrance des jetons JWT."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, field_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field, Session, SQLModel, select

from .database import create_tables, get_session
from .security import create_token, get_current_user, hash_password, verify_password


class User(SQLModel, table=True):
    """Table des comptes. Le mot de passe n'y est jamais stocké en clair."""

    __tablename__ = "users"  # « user » est un mot réservé de PostgreSQL

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    password_hash: str


class Credentials(BaseModel):
    """Données attendues à l'inscription."""

    username: str
    password: str

    @field_validator("username")
    @classmethod
    def check_username(cls, value: str) -> str:
        value = value.strip().lower()
        if not 3 <= len(value) <= 30 or not value.isalnum():
            raise ValueError("3 à 30 lettres ou chiffres")
        return value

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        if len(value) < 8 or len(value.encode()) > 72:
            raise ValueError("8 caractères minimum, 72 octets maximum")
        return value


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()  # exécuté une fois, avant la première requête
    yield


app = FastAPI(title="Service auth", lifespan=lifespan)


@app.get("/healthz")
def healthz():
    """Liveness : le processus répond. Ne teste pas la base volontairement."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz(session: Session = Depends(get_session)):
    """Readiness : le service peut travailler, donc la base répond."""
    session.exec(select(1)).one()
    return {"status": "ready"}


@app.post("/register", status_code=201)
def register(credentials: Credentials, session: Session = Depends(get_session)):
    session.add(
        User(
            username=credentials.username,
            password_hash=hash_password(credentials.password),
        )
    )
    try:
        session.commit()
    except IntegrityError:  # contrainte d'unicité sur username
        raise HTTPException(409, "Ce nom d'utilisateur est déjà pris.")
    return {"username": credentials.username}


@app.post("/login")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_session),
):
    username = form.username.strip().lower()
    user = session.exec(select(User).where(User.username == username)).first()
    # Même message dans les deux cas, pour ne pas révéler quels comptes existent.
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Nom d'utilisateur ou mot de passe incorrect.")
    return {"access_token": create_token(user.username), "token_type": "bearer"}


@app.get("/me")
def me(username: str = Depends(get_current_user)):
    return {"username": username}
