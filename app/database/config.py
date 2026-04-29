"""
Module de configuration de la base de données.
Centralise la connexion SQLAlchemy et fournit les utilitaires de session.
"""
from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, scoped_session
import logging

logger = logging.getLogger(__name__)

# --- Configuration ---
DATABASE_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "agro_db",
    "user": "agro_user",
    "password": "mypassword",
}

DATABASE_URL = (
    f"postgresql://{DATABASE_CONFIG['user']}:{DATABASE_CONFIG['password']}"
    f"@{DATABASE_CONFIG['host']}:{DATABASE_CONFIG['port']}/{DATABASE_CONFIG['database']}"
)

# --- SQLAlchemy Core ---
engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,        # Vérifie la connexion avant utilisation
    pool_recycle=3600,         # Recycle les connexions toutes les heures
    echo=False,                # Mettre True pour debug SQL
)

SessionFactory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
SessionLocal = scoped_session(SessionFactory)

Base = declarative_base()


# --- Utilitaires ---
def get_db():
    """Context manager pour les sessions DB (usage manuel)."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Erreur DB: {e}")
        raise
    finally:
        db.close()


def init_db():
    """Crée toutes les tables définies dans les modèles."""
    from app.models import agricultural_data, user  # noqa: F401 - import pour enregistrer les modèles
    Base.metadata.create_all(bind=engine)
    logger.info("Base de données initialisée avec succès.")


def check_connection() -> bool:
    """Vérifie que la connexion à la DB est fonctionnelle."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"Connexion DB échouée: {e}")
        return False
