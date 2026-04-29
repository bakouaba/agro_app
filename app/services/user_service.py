"""
UserService — logique métier pour la gestion des utilisateurs.
Aucun objet SQLAlchemy ne sort de ce module : tout est converti en DTO.
"""
from datetime import datetime
from typing import Optional
import logging

from app.database.config import SessionLocal
from app.models.user import User
from app.dto.data_dto import UserDTO, UserCreateDTO, UserLoginDTO

logger = logging.getLogger(__name__)


class UserService:

    # --- Authentification ---

    @staticmethod
    def authenticate(dto: UserLoginDTO) -> Optional[UserDTO]:
        """
        Authentifie un utilisateur.
        Retourne un UserDTO si succès, None sinon.
        Met à jour last_login en cas de succès.
        """
        db = SessionLocal()
        try:
            user = db.query(User).filter(
                User.username == dto.username,
                User.is_active == True
            ).first()

            if not user or not user.check_password(dto.password):
                logger.warning(f"Échec authentification pour '{dto.username}'")
                return None

            user.last_login = datetime.utcnow()
            db.commit()
            db.refresh(user)
            logger.info(f"Utilisateur '{user.username}' connecté.")
            return UserDTO.from_model(user)

        except Exception as e:
            db.rollback()
            logger.error(f"Erreur authenticate: {e}")
            raise
        finally:
            db.close()

    @staticmethod
    def register(dto: UserCreateDTO) -> UserDTO:
        """
        Crée un nouvel utilisateur.
        Lève ValueError si le username/email est déjà pris.
        """
        db = SessionLocal()
        try:
            # Unicité
            existing = db.query(User).filter(
                (User.username == dto.username) | (User.email == dto.email)
            ).first()
            if existing:
                raise ValueError("Nom d'utilisateur ou email déjà utilisé.")

            user = User(username=dto.username, email=dto.email)
            user.set_password(dto.password)
            db.add(user)
            db.commit()
            db.refresh(user)
            logger.info(f"Utilisateur '{user.username}' créé (id={user.id}).")
            return UserDTO.from_model(user)

        except ValueError:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            logger.error(f"Erreur register: {e}")
            raise
        finally:
            db.close()

    @staticmethod
    def get_by_id(user_id: int) -> Optional[UserDTO]:
        """Récupère un UserDTO par son id."""
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.id == user_id).first()
            return UserDTO.from_model(user) if user else None
        finally:
            db.close()
