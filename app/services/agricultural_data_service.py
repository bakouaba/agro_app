"""
AgriculturalDataService — cœur de la logique métier.
Gère : CRUD, filtrage, calcul des indicateurs, génération de graphiques.
"""
from typing import List, Optional
from datetime import date
import logging
import io
import base64

import matplotlib
matplotlib.use("Agg")  # Backend non-interactif pour serveur
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
import pandas as pd

from sqlalchemy import func, and_

from app.database.config import SessionLocal
from app.models.agricultural_data import AgriculturalData, CultureType, Region, DataSource
from app.dto.data_dto import (
    AgriculturalDataDTO, AgriculturalDataCreateDTO,
    AgriculturalDataFilterDTO, IndicatorDTO,
    ChartDataDTO, DashboardDTO,
)

logger = logging.getLogger(__name__)

# Palette cohérente pour tous les graphiques
PALETTE = ["#2d6a4f", "#52b788", "#95d5b2", "#d8f3dc", "#b7e4c7", "#40916c", "#1b4332"]
sns.set_theme(style="whitegrid", palette=PALETTE)


class AgriculturalDataService:

    # ========================================================
    # CRUD
    # ========================================================

    @staticmethod
    def create(user_id: int, dto: AgriculturalDataCreateDTO) -> AgriculturalDataDTO:
        """
        Crée une entrée agricole.
        Calcule automatiquement rendement et profit avant persistance.
        """
        db = SessionLocal()
        try:
            record = AgriculturalData(
                user_id=user_id,
                culture_type=CultureType(dto.culture_type),
                region=Region(dto.region),
                superficie=dto.superficie,
                quantity_produced=dto.quantity_produced,
                price_per_unit=dto.price_per_unit,
                production_cost=dto.production_cost,
                soil_type=dto.soil_type,
                farming_method=dto.farming_method,
                harvest_date=dto.harvest_date,
                notes=dto.notes,
                source=DataSource(dto.source),
                source_url=dto.source_url,
            )
            record.compute_indicators()
            db.add(record)
            db.commit()
            db.refresh(record)
            logger.info(f"Donnée agricole créée id={record.id}")
            return AgriculturalDataDTO.from_model(record)
        except Exception as e:
            db.rollback()
            logger.error(f"Erreur create: {e}")
            raise
        finally:
            db.close()

    @staticmethod
    def get_all(user_id: int) -> List[AgriculturalDataDTO]:
        """Récupère toutes les entrées d'un utilisateur."""
        db = SessionLocal()
        try:
            records = (
                db.query(AgriculturalData)
                .filter(AgriculturalData.user_id == user_id)
                .order_by(AgriculturalData.created_at.desc())
                .all()
            )
            return [AgriculturalDataDTO.from_model(r) for r in records]
        finally:
            db.close()

    @staticmethod
    def get_by_id(record_id: int, user_id: int) -> Optional[AgriculturalDataDTO]:
        """Récupère une entrée par id (vérification ownership)."""
        db = SessionLocal()
        try:
            record = db.query(AgriculturalData).filter(
                AgriculturalData.id == record_id,
                AgriculturalData.user_id == user_id,
            ).first()
            return AgriculturalDataDTO.from_model(record) if record else None
        finally:
            db.close()

    @staticmethod
    def delete(record_id: int, user_id: int) -> bool:
        """Supprime une entrée. Retourne True si supprimée."""
        db = SessionLocal()
        try:
            record = db.query(AgriculturalData).filter(
                AgriculturalData.id == record_id,
                AgriculturalData.user_id == user_id,
            ).first()
            if not record:
                return False
            db.delete(record)
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            logger.error(f"Erreur delete: {e}")
            raise
        finally:
            db.close()

    # ========================================================
    # FILTRAGE
    # ========================================================

    @staticmethod
    def filter_records(
        user_id: int, f: AgriculturalDataFilterDTO
    ) -> List[AgriculturalDataDTO]:
        """Applique les filtres du dashboard et retourne les DTOs correspondants."""
        db = SessionLocal()
        try:
            q = db.query(AgriculturalData).filter(AgriculturalData.user_id == user_id)

            if f.culture_type:
                q = q.filter(AgriculturalData.culture_type == CultureType(f.culture_type))
            if f.region:
                q = q.filter(AgriculturalData.region == Region(f.region))
            if f.date_from:
                q = q.filter(AgriculturalData.harvest_date >= f.date_from)
            if f.date_to:
                q = q.filter(AgriculturalData.harvest_date <= f.date_to)
            if f.farming_method:
                q = q.filter(AgriculturalData.farming_method == f.farming_method)

            records = q.order_by(AgriculturalData.harvest_date.desc()).all()
            return [AgriculturalDataDTO.from_model(r) for r in records]
        finally:
            db.close()

    # ========================================================
    # INDICATEURS
    # ========================================================

    @staticmethod
    def compute_indicators(records: List[AgriculturalDataDTO]) -> IndicatorDTO:
        """
        Calcule les statistiques agrégées sur une liste de DTOs.
        Aucun accès DB — travaille sur les objets déjà chargés.
        """
        if not records:
            return IndicatorDTO(
                count=0, total_superficie=0, total_production=0,
                total_revenue=0, total_cost=0, total_profit=0,
                avg_rendement=0, avg_profit=0,
                min_rendement=0, max_rendement=0,
                min_profit=0, max_profit=0,
            )

        rendements = [r.rendement for r in records if r.rendement is not None]
        profits = [r.profit for r in records if r.profit is not None]
        revenues = [r.quantity_produced * r.price_per_unit for r in records]

        return IndicatorDTO(
            count=len(records),
            total_superficie=round(sum(r.superficie for r in records), 2),
            total_production=round(sum(r.quantity_produced for r in records), 2),
            total_revenue=round(sum(revenues), 2),
            total_cost=round(sum(r.production_cost for r in records), 2),
            total_profit=round(sum(profits), 2) if profits else 0,
            avg_rendement=round(sum(rendements) / len(rendements), 3) if rendements else 0,
            avg_profit=round(sum(profits) / len(profits), 2) if profits else 0,
            min_rendement=round(min(rendements), 3) if rendements else 0,
            max_rendement=round(max(rendements), 3) if rendements else 0,
            min_profit=round(min(profits), 2) if profits else 0,
            max_profit=round(max(profits), 2) if profits else 0,
        )

    # ========================================================
    # GRAPHIQUES
    # ========================================================

    @staticmethod
    def _fig_to_base64(fig) -> str:
        """Convertit une figure matplotlib en string base64 PNG."""
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=120, facecolor="white")
        buf.seek(0)
        encoded = base64.b64encode(buf.read()).decode("utf-8")
        plt.close(fig)
        return encoded

    @classmethod
    def generate_production_bar_chart(cls, records: List[AgriculturalDataDTO]) -> ChartDataDTO:
        """Bar chart : production totale par culture."""
        df = pd.DataFrame([
            {"culture": r.culture_type, "production": r.quantity_produced}
            for r in records
        ])
        if df.empty:
            return ChartDataDTO("bar", "Production par culture", [], [], None)

        grouped = df.groupby("culture")["production"].sum().sort_values(ascending=False)

        fig, ax = plt.subplots(figsize=(9, 5))
        bars = ax.bar(grouped.index, grouped.values, color=PALETTE[:len(grouped)])
        ax.set_title("Production totale par type de culture", fontsize=14, pad=15)
        ax.set_xlabel("Type de culture")
        ax.set_ylabel("Production (tonnes)")
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
        for bar, val in zip(bars, grouped.values):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                    f"{val:,.1f}", ha="center", va="bottom", fontsize=9)
        plt.tight_layout()

        return ChartDataDTO(
            chart_type="bar",
            title="Production par culture",
            labels=grouped.index.tolist(),
            datasets=[{"label": "Tonnes", "data": grouped.values.tolist()}],
            image_base64=cls._fig_to_base64(fig),
        )

    @classmethod
    def generate_rendement_histogram(cls, records: List[AgriculturalDataDTO]) -> ChartDataDTO:
        """Histogramme : distribution des rendements."""
        rendements = [r.rendement for r in records if r.rendement]
        if not rendements:
            return ChartDataDTO("histogram", "Distribution des rendements", [], [], None)

        fig, ax = plt.subplots(figsize=(9, 5))
        sns.histplot(rendements, bins=15, kde=True, color=PALETTE[0], ax=ax)
        ax.set_title("Distribution des rendements (t/ha)", fontsize=14, pad=15)
        ax.set_xlabel("Rendement (t/ha)")
        ax.set_ylabel("Fréquence")
        plt.tight_layout()

        return ChartDataDTO(
            chart_type="histogram",
            title="Distribution des rendements",
            labels=[],
            datasets=[{"data": rendements}],
            image_base64=cls._fig_to_base64(fig),
        )

    @classmethod
    def generate_profit_line_chart(cls, records: List[AgriculturalDataDTO]) -> ChartDataDTO:
        """Courbe : évolution du profit dans le temps."""
        df = pd.DataFrame([
            {"date": r.harvest_date, "profit": r.profit}
            for r in records if r.harvest_date and r.profit is not None
        ])
        if df.empty:
            return ChartDataDTO("line", "Évolution du profit", [], [], None)

        df = df.sort_values("date")
        df["date_str"] = df["date"].astype(str)

        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(df["date_str"], df["profit"], marker="o", color=PALETTE[0],
                linewidth=2, markersize=5)
        ax.fill_between(df["date_str"], df["profit"], alpha=0.15, color=PALETTE[1])
        ax.set_title("Évolution du profit dans le temps", fontsize=14, pad=15)
        ax.set_xlabel("Date de récolte")
        ax.set_ylabel("Profit (FCFA)")
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
        plt.xticks(rotation=45, ha="right")
        plt.tight_layout()

        return ChartDataDTO(
            chart_type="line",
            title="Évolution du profit",
            labels=df["date_str"].tolist(),
            datasets=[{"label": "Profit FCFA", "data": df["profit"].tolist()}],
            image_base64=cls._fig_to_base64(fig),
        )

    @classmethod
    def generate_region_bar_chart(cls, records: List[AgriculturalDataDTO]) -> ChartDataDTO:
        """Bar chart : profit moyen par région."""
        df = pd.DataFrame([
            {"region": r.region, "profit": r.profit}
            for r in records if r.profit is not None
        ])
        if df.empty:
            return ChartDataDTO("bar", "Profit par région", [], [], None)

        grouped = df.groupby("region")["profit"].mean().sort_values(ascending=False)

        fig, ax = plt.subplots(figsize=(9, 5))
        colors = [PALETTE[0] if v >= 0 else "#e63946" for v in grouped.values]
        ax.barh(grouped.index, grouped.values, color=colors)
        ax.set_title("Profit moyen par région (FCFA)", fontsize=14, pad=15)
        ax.set_xlabel("Profit moyen (FCFA)")
        ax.axvline(0, color="black", linewidth=0.8, linestyle="--")
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
        plt.tight_layout()

        return ChartDataDTO(
            chart_type="bar",
            title="Profit par région",
            labels=grouped.index.tolist(),
            datasets=[{"label": "Profit moyen FCFA", "data": grouped.values.tolist()}],
            image_base64=cls._fig_to_base64(fig),
        )

    # ========================================================
    # DASHBOARD COMPLET
    # ========================================================

    @classmethod
    def build_dashboard(
        cls, user_id: int, filters: AgriculturalDataFilterDTO
    ) -> DashboardDTO:
        """
        Point d'entrée unique pour le dashboard.
        Applique les filtres, calcule les indicateurs, génère les graphiques.
        """
        records = cls.filter_records(user_id, filters)
        indicators = cls.compute_indicators(records)

        charts = [
            cls.generate_production_bar_chart(records),
            cls.generate_rendement_histogram(records),
            cls.generate_profit_line_chart(records),
            cls.generate_region_bar_chart(records),
        ]

        return DashboardDTO(
            filters_applied=filters,
            indicators=indicators,
            records=records,
            charts=charts,
            available_cultures=[c.value for c in CultureType],
            available_regions=[r.value for r in Region],
        )
