"""
Data Transfer Objects (DTO) — découplage entre modèles DB et couche présentation.
Aucun ORM object ne quitte les services : seuls des DTO circulent vers les controllers.
"""
from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional, List
from app.models.agricultural_data import CultureType, SoilType, FarmingMethod, Region, DataSource


# ============================================================
# USER DTOs
# ============================================================

@dataclass
class UserDTO:
    """DTO de lecture pour un utilisateur (jamais le hash exposé)."""
    id: int
    username: str
    email: str
    is_admin: bool
    created_at: datetime
    last_login: Optional[datetime] = None

    @classmethod
    def from_model(cls, user) -> "UserDTO":
        return cls(
            id=user.id,
            username=user.username,
            email=user.email,
            is_admin=user.is_admin,
            created_at=user.created_at,
            last_login=user.last_login,
        )


@dataclass
class UserCreateDTO:
    """DTO d'entrée pour la création d'un utilisateur."""
    username: str
    email: str
    password: str


@dataclass
class UserLoginDTO:
    """DTO d'entrée pour la connexion."""
    username: str
    password: str


# ============================================================
# AGRICULTURAL DATA DTOs
# ============================================================

@dataclass
class AgriculturalDataDTO:
    """DTO de lecture complet pour une entrée agricole."""
    id: int
    user_id: int
    culture_type: str
    soil_type: Optional[str]
    farming_method: Optional[str]
    region: str
    superficie: float
    quantity_produced: float
    price_per_unit: float
    production_cost: float
    rendement: Optional[float]
    profit: Optional[float]
    harvest_date: Optional[date]
    source: str
    source_url: Optional[str]
    notes: Optional[str]
    created_at: datetime

    @classmethod
    def from_model(cls, m) -> "AgriculturalDataDTO":
        return cls(
            id=m.id,
            user_id=m.user_id,
            culture_type=m.culture_type.value if m.culture_type else None,
            soil_type=m.soil_type.value if m.soil_type else None,
            farming_method=m.farming_method.value if m.farming_method else None,
            region=m.region.value if m.region else None,
            superficie=m.superficie,
            quantity_produced=m.quantity_produced,
            price_per_unit=m.price_per_unit,
            production_cost=m.production_cost,
            rendement=m.rendement,
            profit=m.profit,
            harvest_date=m.harvest_date,
            source=m.source.value if m.source else None,
            source_url=m.source_url,
            notes=m.notes,
            created_at=m.created_at,
        )


@dataclass
class AgriculturalDataCreateDTO:
    """DTO d'entrée pour la création d'une entrée agricole (formulaire)."""
    culture_type: str
    region: str
    superficie: float
    quantity_produced: float
    price_per_unit: float
    production_cost: float
    soil_type: Optional[str] = None
    farming_method: Optional[str] = None
    harvest_date: Optional[date] = None
    notes: Optional[str] = None
    source: str = DataSource.MANUEL.value
    source_url: Optional[str] = None


@dataclass
class AgriculturalDataFilterDTO:
    """DTO de filtrage pour les requêtes dashboard."""
    culture_type: Optional[str] = None
    region: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    farming_method: Optional[str] = None


# ============================================================
# STATISTIQUES DTOs
# ============================================================

@dataclass
class IndicatorDTO:
    """Statistiques calculées sur un ensemble de données."""
    count: int
    total_superficie: float
    total_production: float
    total_revenue: float
    total_cost: float
    total_profit: float
    avg_rendement: float
    avg_profit: float
    min_rendement: float
    max_rendement: float
    min_profit: float
    max_profit: float


@dataclass
class ChartDataDTO:
    """Données formatées pour les graphiques frontend."""
    chart_type: str          # "bar", "histogram", "line"
    title: str
    labels: List[str]
    datasets: List[dict]
    image_base64: Optional[str] = None  # image matplotlib encodée


@dataclass
class DashboardDTO:
    """Agrégat complet pour le rendu du dashboard."""
    filters_applied: AgriculturalDataFilterDTO
    indicators: IndicatorDTO
    records: List[AgriculturalDataDTO]
    charts: List[ChartDataDTO]
    available_cultures: List[str]
    available_regions: List[str]
