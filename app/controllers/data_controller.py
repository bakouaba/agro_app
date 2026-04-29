"""
DataController — routes CRUD données agricoles + pipeline scraping.
Délègue intégralement la logique à AgriculturalDataService et ScrapingService.
"""
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from app.controllers.auth_controller import login_required
from app.services.agricultural_data_service import AgriculturalDataService
from app.scraping.scraping_service import ScrapingService, ScrapingError
from app.dto.data_dto import AgriculturalDataCreateDTO
from app.models.agricultural_data import CultureType, SoilType, FarmingMethod, Region, DataSource

data_bp = Blueprint("data", __name__, url_prefix="/data")


def _build_create_dto_from_form() -> AgriculturalDataCreateDTO:
    """Construit un DTO depuis les données du formulaire POST."""
    def to_float(key, default=0.0):
        try:
            return float(request.form.get(key, default))
        except (ValueError, TypeError):
            return default

    def parse_date(key):
        raw = request.form.get(key)
        if raw:
            try:
                return datetime.strptime(raw, "%Y-%m-%d").date()
            except ValueError:
                return None
        return None

    return AgriculturalDataCreateDTO(
        culture_type=request.form.get("culture_type"),
        region=request.form.get("region"),
        superficie=to_float("superficie"),
        quantity_produced=to_float("quantity_produced"),
        price_per_unit=to_float("price_per_unit"),
        production_cost=to_float("production_cost"),
        soil_type=request.form.get("soil_type") or None,
        farming_method=request.form.get("farming_method") or None,
        harvest_date=parse_date("harvest_date"),
        notes=request.form.get("notes") or None,
        source=DataSource.MANUEL.value,
    )


@data_bp.route("/list")
@login_required
def list_data():
    records = AgriculturalDataService.get_all(session["user_id"])
    return render_template("data/list.html", records=records)


@data_bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    if request.method == "POST":
        try:
            dto = _build_create_dto_from_form()
            AgriculturalDataService.create(session["user_id"], dto)
            flash("Données enregistrées avec succès.", "success")
            return redirect(url_for("data.list_data"))
        except (ValueError, KeyError) as e:
            flash(f"Erreur de validation : {e}", "danger")

    context = {
        "cultures": [c.value for c in CultureType],
        "soils": [s.value for s in SoilType],
        "methods": [m.value for m in FarmingMethod],
        "regions": [r.value for r in Region],
    }
    return render_template("data/form.html", **context)


@data_bp.route("/delete/<int:record_id>", methods=["POST"])
@login_required
def delete(record_id: int):
    deleted = AgriculturalDataService.delete(record_id, session["user_id"])
    if deleted:
        flash("Enregistrement supprimé.", "success")
    else:
        flash("Enregistrement introuvable.", "danger")
    return redirect(url_for("data.list_data"))


# ============================================================
# PIPELINE SCRAPING
# ============================================================

@data_bp.route("/scrape", methods=["GET", "POST"])
@login_required
def scrape():
    """
    GET  → formulaire de saisie d'URL
    POST → lance le pipeline scraping et stocke les données
    """
    if request.method == "POST":
        url = request.form.get("url", "").strip()
        if not url:
            flash("URL requise.", "warning")
            return redirect(url_for("data.scrape"))

        try:
            dtos = ScrapingService.scrape_and_extract(url)

            if not dtos:
                flash("Aucune donnée agricole détectée sur cette page.", "warning")
                return redirect(url_for("data.scrape"))

            saved = 0
            for dto in dtos:
                try:
                    AgriculturalDataService.create(session["user_id"], dto)
                    saved += 1
                except Exception:
                    continue

            flash(f"{saved}/{len(dtos)} enregistrement(s) importé(s) depuis {url}", "success")
            return redirect(url_for("data.list_data"))

        except ScrapingError as e:
            flash(f"Erreur scraping : {e}", "danger")

    return render_template("data/scrape.html")


@data_bp.route("/scrape/preview", methods=["POST"])
@login_required
def scrape_preview():
    """API JSON : prévisualise les données extraites sans les sauvegarder."""
    url = request.json.get("url", "").strip() if request.is_json else ""
    if not url:
        return jsonify({"error": "URL requise"}), 400

    try:
        dtos = ScrapingService.scrape_and_extract(url)
        preview = [
            {
                "culture": dto.culture_type,
                "region": dto.region,
                "superficie": dto.superficie,
                "production": dto.quantity_produced,
                "prix": dto.price_per_unit,
                "cout": dto.production_cost,
            }
            for dto in dtos
        ]
        return jsonify({"count": len(preview), "data": preview})
    except ScrapingError as e:
        return jsonify({"error": str(e)}), 422
