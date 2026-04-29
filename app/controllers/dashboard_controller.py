"""
DashboardController — routes du tableau de bord.
Reçoit les filtres, délègue à AgriculturalDataService, passe le DashboardDTO au template.
"""
from datetime import datetime
from flask import Blueprint, render_template, request, session
from app.controllers.auth_controller import login_required
from app.services.agricultural_data_service import AgriculturalDataService
from app.dto.data_dto import AgriculturalDataFilterDTO

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


def _parse_filters() -> AgriculturalDataFilterDTO:
    """Extrait et valide les filtres depuis request.args."""
    def parse_date(key):
        raw = request.args.get(key)
        if raw:
            try:
                return datetime.strptime(raw, "%Y-%m-%d").date()
            except ValueError:
                return None
        return None

    return AgriculturalDataFilterDTO(
        culture_type=request.args.get("culture_type") or None,
        region=request.args.get("region") or None,
        date_from=parse_date("date_from"),
        date_to=parse_date("date_to"),
        farming_method=request.args.get("farming_method") or None,
    )


@dashboard_bp.route("/")
@login_required
def index():
    filters = _parse_filters()
    dashboard = AgriculturalDataService.build_dashboard(
        user_id=session["user_id"],
        filters=filters,
    )
    return render_template("dashboard/index.html", dashboard=dashboard, filters=filters)


@dashboard_bp.route("/analysis/<analysis_type>")
@login_required
def analysis(analysis_type: str):
    """
    Route d'analyse ciblée.
    analysis_type : 'production' | 'prix' | 'rentabilite'
    """
    filters = _parse_filters()
    records = AgriculturalDataService.filter_records(session["user_id"], filters)
    indicators = AgriculturalDataService.compute_indicators(records)

    chart = None
    if analysis_type == "production":
        chart = AgriculturalDataService.generate_production_bar_chart(records)
    elif analysis_type == "prix":
        chart = AgriculturalDataService.generate_profit_line_chart(records)
    elif analysis_type == "rentabilite":
        chart = AgriculturalDataService.generate_region_bar_chart(records)

    return render_template(
        "dashboard/analysis.html",
        analysis_type=analysis_type,
        chart=chart,
        indicators=indicators,
        filters=filters,
    )
