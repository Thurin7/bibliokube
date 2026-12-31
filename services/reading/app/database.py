"""Connexion à PostgreSQL."""

import os

from sqlalchemy import URL, text
from sqlmodel import Session, SQLModel, create_engine

# Chaque morceau vient d'une variable d'environnement : .env en local,
# ConfigMap (hôte, port, nom) et Secret (mot de passe) dans Kubernetes.
# URL.create échappe les caractères spéciaux du mot de passe.
DATABASE_URL = URL.create(
    "postgresql+psycopg",
    username=os.getenv("DB_USER", "biblio"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME", "reading"),
)

# pool_pre_ping teste la connexion avant de s'en servir : si le pod PostgreSQL
# a redémarré, SQLAlchemy se reconnecte au lieu de renvoyer une erreur.
engine = create_engine(DATABASE_URL, pool_pre_ping=True)


def create_tables() -> None:
    """Crée les tables manquantes au démarrage."""
    with engine.begin() as connection:
        # Plusieurs réplicas démarrent en même temps. Ce verrou les fait passer
        # un par un, sinon deux pods pourraient créer la même table à la fois.
        connection.execute(text("SELECT pg_advisory_xact_lock(1)"))
        SQLModel.metadata.create_all(connection)


def get_session():
    """Fournit une session par requête, fermée automatiquement à la fin."""
    with Session(engine) as session:
        yield session
