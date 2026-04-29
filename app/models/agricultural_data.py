"""
Modèle AgriculturalData — table principale des données agricoles.
Contient les données numériques ET catégorielles collectées via formulaire ou scraping.
"""
from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, Float, String, Date, DateTime,
    Enum, Text, ForeignKey, Index
)
from sqlalchemy.orm import relationship
import enum
from app.database.config import Base


# --- Enums pour les données catégorielles ---
class CultureType(str, enum.Enum):
    BLE = "blé"
    MAIS = "maïs"
    RIZ = "riz"
    SOJA = "soja"
    COTON = "coton"
    CACAO = "cacao"
    CAFE = "café"
    MANIOC = "manioc"
    AUTRE = "autre"


class SoilType(str, enum.Enum):
    ARGILEUX = "argileux"
    SABLEUX = "sableux"
    LIMONEUX = "limoneux"
    HUMIFERE = "humifère"
    LATERITIQUE = "latéritique"
    AUTRE = "autre"


class FarmingMethod(str, enum.Enum):
    TRADITIONNEL = "traditionnel"
    INTENSIF = "intensif"
    BIOLOGIQUE = "biologique"
    IRRIGATION = "irrigation"
    PERMACULTURE = "permaculture"


class Region(str, enum.Enum):
    CENTRE = "Centre"
    LITTORAL = "Littoral"
    OUEST = "Ouest"
    NORD = "Nord"
    SUD = "Sud"
    EST = "Est"
    ADAMAOUA = "Adamaoua"
    NORD_OUEST = "Nord-Ouest"
    SUD_OUEST = "Sud-Ouest"
    EXTREME_NORD = "Extrême-Nord"


class DataSource(str, enum.Enum):
    MANUEL = "manuel"
    SCRAPING = "scraping"


class AgriculturalData(Base):
    __tablename__ = "agricultural_data"

    # --- Clé primaire ---
    id = Column(Integer, primary_key=True, autoincrement=True)

    # --- Clé étrangère ---
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    # --- Données catégorielles ---
    culture_type = Column(Enum(CultureType), nullable=False, index=True)
    soil_type = Column(Enum(SoilType), nullable=True)
    farming_method = Column(Enum(FarmingMethod), nullable=True)
    region = Column(Enum(Region), nullable=False, index=True)

    # --- Données numériques ---
    superficie = Column(Float, nullable=False)          # en hectares
    quantity_produced = Column(Float, nullable=False)   # en tonnes
    price_per_unit = Column(Float, nullable=False)      # FCFA/tonne
    production_cost = Column(Float, nullable=False)     # FCFA total

    # --- Indicateurs calculés (dénormalisés pour performance) ---
    rendement = Column(Float, nullable=True)            # tonnes/hectare
    profit = Column(Float, nullable=True)               # FCFA

    # --- Métadonnées ---
    harvest_date = Column(Date, nullable=True)
    source = Column(Enum(DataSource), default=DataSource.MANUEL, nullable=False)
    source_url = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # --- Relations ---
    user = relationship("User", backref="agricultural_data")

    # --- Index composites pour les requêtes fréquentes ---
    __table_args__ = (
        Index("idx_culture_region", "culture_type", "region"),
        Index("idx_harvest_date", "harvest_date"),
        Index("idx_user_created", "user_id", "created_at"),
    )

    def compute_indicators(self) -> None:
        """Calcule et met à jour les indicateurs dérivés."""
        if self.superficie and self.superficie > 0:
            self.rendement = round(self.quantity_produced / self.superficie, 4)
        revenue = self.quantity_produced * self.price_per_unit
        self.profit = round(revenue - self.production_cost, 2)

    def __repr__(self) -> str:
        return (
            f"<AgriculturalData id={self.id} culture={self.culture_type} "
            f"region={self.region} date={self.harvest_date}>"
        )
