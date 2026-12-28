"""Service reading : la liste de lecture de chaque utilisateur."""

from contextlib import asynccontextmanager
from enum import Enum

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from pydantic import Field as Limit
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field, Session, SQLModel, UniqueConstraint, select

from .database import create_tables, get_session
from .security import get_current_user


class Status(str, Enum):
    a_lire = "a_lire"
    en_cours = "en_cours"
    lu = "lu"


class Entry(SQLModel, table=True):
    """Un livre dans la liste d'un utilisateur."""

    __tablename__ = "entries"
    # Un utilisateur ne peut pas ajouter deux fois le même livre.
    __table_args__ = (UniqueConstraint("username", "key"),)

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True)
    key: str
    title: str
    author: str
    year: int | None = None
    cover_id: int | None = None
    status: Status = Status.a_lire


class NewEntry(BaseModel):
    """Livre envoyé par le front. username n'y figure pas : il vient du jeton."""

    key: str = Limit(max_length=100)
    title: str = Limit(min_length=1, max_length=500)
    author: str = Limit(max_length=500)
    year: int | None = None
    cover_id: int | None = None


class StatusUpdate(BaseModel):
    status: Status


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="Service reading", lifespan=lifespan)


def get_own_entry(
    entry_id: int,
    username: str = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Entry:
    """Charge un livre, seulement s'il appartient à l'utilisateur connecté."""
    entry = session.get(Entry, entry_id)
    if entry is None or entry.username != username:
        raise HTTPException(404, "Ce livre n'est pas dans ta liste.")
    return entry


@app.get("/healthz")
def healthz():
    """Liveness : le processus répond."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz(session: Session = Depends(get_session)):
    """Readiness : la base répond."""
    session.exec(select(1)).one()
    return {"status": "ready"}


@app.get("/entries")
def list_entries(
    username: str = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[Entry]:
    query = select(Entry).where(Entry.username == username).order_by(Entry.id)
    return session.exec(query).all()


@app.post("/entries", status_code=201)
def add_entry(
    book: NewEntry,
    username: str = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Entry:
    entry = Entry(username=username, **book.model_dump())
    session.add(entry)
    try:
        session.commit()
    except IntegrityError:  # contrainte d'unicité (username, key)
        raise HTTPException(409, "Ce livre est déjà dans ta liste.")
    session.refresh(entry)  # récupère l'id attribué par la base
    return entry


@app.patch("/entries/{entry_id}")
def update_status(
    update: StatusUpdate,
    entry: Entry = Depends(get_own_entry),
    session: Session = Depends(get_session),
) -> Entry:
    entry.status = update.status
    session.commit()
    session.refresh(entry)
    return entry


@app.delete("/entries/{entry_id}", status_code=204)
def delete_entry(
    entry: Entry = Depends(get_own_entry),
    session: Session = Depends(get_session),
):
    session.delete(entry)
    session.commit()
