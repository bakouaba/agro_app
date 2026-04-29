"""
ScrapingService — pipeline de collecte de données agricoles via URL.
Flux : URL → HTML → extraction → AgriculturalDataCreateDTO → Service → DB
"""
import re
import logging
from typing import List, Optional, Dict, Any
from datetime import date

import requests
from bs4 import BeautifulSoup

from app.dto.data_dto import AgriculturalDataCreateDTO
from app.models.agricultural_data import DataSource

logger = logging.getLogger(__name__)

# Timeout pour les requêtes HTTP
REQUEST_TIMEOUT = 15

# En-têtes pour simuler un navigateur
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}


class ScrapingError(Exception):
    """Erreur levée lors d'un échec de scraping."""
    pass


class ScrapingService:

    # ========================================================
    # FETCH HTML
    # ========================================================

    @staticmethod
    def fetch_html(url: str) -> BeautifulSoup:
        """
        Télécharge le HTML d'une URL et retourne un objet BeautifulSoup.
        Lève ScrapingError en cas d'échec réseau ou HTTP.
        """
        try:
            response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            return BeautifulSoup(response.content, "html.parser")
        except requests.exceptions.ConnectionError:
            raise ScrapingError(f"Impossible de se connecter à : {url}")
        except requests.exceptions.Timeout:
            raise ScrapingError(f"Délai d'attente dépassé pour : {url}")
        except requests.exceptions.HTTPError as e:
            raise ScrapingError(f"Erreur HTTP {e.response.status_code} pour : {url}")
        except Exception as e:
            raise ScrapingError(f"Erreur inattendue : {e}")

    # ========================================================
    # EXTRACTION DE DONNÉES
    # ========================================================

    @staticmethod
    def _clean_number(raw: str) -> Optional[float]:
        """Nettoie une chaîne et extrait le premier nombre flottant trouvé."""
        if not raw:
            return None
        cleaned = raw.replace("\xa0", "").replace(" ", "").replace(",", ".")
        match = re.search(r"[-+]?\d*\.?\d+", cleaned)
        return float(match.group()) if match else None

    @staticmethod
    def _extract_text(element) -> str:
        return element.get_text(strip=True) if element else ""

    @classmethod
    def extract_from_table(cls, soup: BeautifulSoup, source_url: str) -> List[AgriculturalDataCreateDTO]:
        """
        Stratégie 1 : extraction depuis un tableau HTML <table>.
        Attend des colonnes : culture, région, superficie, production, prix, coût
        """
        dtos = []
        tables = soup.find_all("table")

        for table in tables:
            headers_row = table.find("tr")
            if not headers_row:
                continue

            headers = [th.get_text(strip=True).lower() for th in headers_row.find_all(["th", "td"])]

            # Détecter les colonnes par mot-clé
            col_map = cls._map_columns(headers)
            if not col_map:
                continue

            rows = table.find_all("tr")[1:]  # skip header
            for row in rows:
                cells = [td.get_text(strip=True) for td in row.find_all("td")]
                if len(cells) < 3:
                    continue
                try:
                    dto = cls._row_to_dto(cells, col_map, source_url)
                    if dto:
                        dtos.append(dto)
                except Exception as e:
                    logger.warning(f"Ligne ignorée : {e}")
                    continue

        return dtos

    @classmethod
    def extract_from_structured_divs(cls, soup: BeautifulSoup, source_url: str) -> List[AgriculturalDataCreateDTO]:
        """
        Stratégie 2 : extraction depuis des cartes/divs structurées.
        Compatible avec les sites de type CMS agricole.
        """
        dtos = []
        # Chercher des conteneurs avec des data-attributes ou classes spécifiques
        containers = (
            soup.find_all("div", attrs={"data-culture": True}) or
            soup.find_all("div", class_=re.compile(r"crop|agriculture|farm|data-card", re.I))
        )

        for container in containers:
            try:
                raw: Dict[str, Any] = {}
                for key in ["culture", "region", "superficie", "production", "prix", "cout", "coût"]:
                    el = (
                        container.find(attrs={"data-" + key: True}) or
                        container.find(class_=re.compile(key, re.I))
                    )
                    if el:
                        raw[key] = el.get_text(strip=True)

                dto = cls._dict_to_dto(raw, source_url)
                if dto:
                    dtos.append(dto)
            except Exception as e:
                logger.warning(f"Container ignoré : {e}")

        return dtos

    @classmethod
    def _map_columns(cls, headers: List[str]) -> Dict[str, int]:
        """Mappe les noms de colonnes détectés à des indices."""
        mapping = {}
        keywords = {
            "culture": ["culture", "crop", "type"],
            "region": ["region", "région", "zone", "localité"],
            "superficie": ["superficie", "surface", "area", "ha"],
            "quantity": ["production", "quantité", "quantity", "tonnage", "récolte"],
            "price": ["prix", "price", "tarif"],
            "cost": ["coût", "cout", "cost", "dépense"],
        }
        for field, kws in keywords.items():
            for i, header in enumerate(headers):
                if any(kw in header for kw in kws):
                    mapping[field] = i
                    break
        # Minimum requis
        required = {"superficie", "quantity"}
        if not required.issubset(mapping.keys()):
            return {}
        return mapping

    @classmethod
    def _row_to_dto(
        cls, cells: List[str], col_map: Dict[str, int], source_url: str
    ) -> Optional[AgriculturalDataCreateDTO]:
        def get(field):
            idx = col_map.get(field)
            return cells[idx] if idx is not None and idx < len(cells) else None

        superficie = cls._clean_number(get("superficie"))
        quantity = cls._clean_number(get("quantity"))
        if not superficie or not quantity:
            return None

        return AgriculturalDataCreateDTO(
            culture_type=cls._normalize_culture(get("culture") or "autre"),
            region=cls._normalize_region(get("region") or "Centre"),
            superficie=superficie,
            quantity_produced=quantity,
            price_per_unit=cls._clean_number(get("price")) or 0.0,
            production_cost=cls._clean_number(get("cost")) or 0.0,
            source=DataSource.SCRAPING.value,
            source_url=source_url,
        )

    @classmethod
    def _dict_to_dto(
        cls, raw: Dict[str, str], source_url: str
    ) -> Optional[AgriculturalDataCreateDTO]:
        superficie = cls._clean_number(raw.get("superficie"))
        quantity = cls._clean_number(raw.get("production"))
        if not superficie or not quantity:
            return None
        return AgriculturalDataCreateDTO(
            culture_type=cls._normalize_culture(raw.get("culture", "autre")),
            region=cls._normalize_region(raw.get("region", "Centre")),
            superficie=superficie,
            quantity_produced=quantity,
            price_per_unit=cls._clean_number(raw.get("prix")) or 0.0,
            production_cost=cls._clean_number(raw.get("cout") or raw.get("coût")) or 0.0,
            source=DataSource.SCRAPING.value,
            source_url=source_url,
        )

    # ========================================================
    # NORMALISATION
    # ========================================================

    CULTURE_MAP = {
        "blé": "blé", "ble": "blé", "wheat": "blé",
        "maïs": "maïs", "mais": "maïs", "corn": "maïs", "maize": "maïs",
        "riz": "riz", "rice": "riz",
        "soja": "soja", "soy": "soja",
        "coton": "coton", "cotton": "coton",
        "cacao": "cacao", "cocoa": "cacao",
        "café": "café", "cafe": "café", "coffee": "café",
        "manioc": "manioc", "cassava": "manioc",
    }

    REGION_MAP = {
        "centre": "Centre", "central": "Centre",
        "littoral": "Littoral", "coast": "Littoral",
        "ouest": "Ouest", "west": "Ouest",
        "nord": "Nord", "north": "Nord",
        "sud": "Sud", "south": "Sud",
        "est": "Est", "east": "Est",
        "adamaoua": "Adamaoua",
        "nord-ouest": "Nord-Ouest", "northwest": "Nord-Ouest",
        "sud-ouest": "Sud-Ouest", "southwest": "Sud-Ouest",
        "extrême-nord": "Extrême-Nord", "extreme-nord": "Extrême-Nord", "far north": "Extrême-Nord",
    }

    @classmethod
    def _normalize_culture(cls, raw: str) -> str:
        key = raw.lower().strip()
        return cls.CULTURE_MAP.get(key, "autre")

    @classmethod
    def _normalize_region(cls, raw: str) -> str:
        key = raw.lower().strip()
        return cls.REGION_MAP.get(key, "Centre")

    # ========================================================
    # PIPELINE PRINCIPAL
    # ========================================================

    @classmethod
    def scrape_and_extract(cls, url: str) -> List[AgriculturalDataCreateDTO]:
        """
        Pipeline complet : URL → BeautifulSoup → List[DTO].
        Tente successivement les stratégies d'extraction.
        """
        logger.info(f"Scraping de : {url}")
        soup = cls.fetch_html(url)

        dtos = cls.extract_from_table(soup, url)
        if not dtos:
            logger.info("Aucun tableau trouvé, tentative extraction divs…")
            dtos = cls.extract_from_structured_divs(soup, url)

        logger.info(f"{len(dtos)} enregistrement(s) extrait(s) de {url}")
        return dtos
