"""
api.py - FastAPI dla scorera bezpieczeństwa firm.

Uruchomienie:
    uvicorn api:app --reload

Endpointy:
    GET  /health                     — status serwera i cache
    GET  /companies                  — lista firm dostępnych w cache
    GET  /company/{name}             — score + artykuły ryzyka dla firmy
    POST /company/{name}/refresh     — odświeżenie danych przez scraper
"""

import json
import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from scorer import score_company, score_all, KEYWORD_CATEGORIES, _score_label

# ─────────────────────── KONFIGURACJA ───────────────────────────────────────

CACHE_FILE = Path("results/news_results.json")

SCRAPER_CMD = ["python", "scraper.py", "--company", "{company}"]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ─────────────────────── APP ────────────────────────────────────────────────

app = FastAPI(
    title="Company Safety Score API",
    description="Ocena wiarygodności firm na podstawie analizy newsów.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# ─────────────────────── MODELE ODPOWIEDZI ───────────────────────────────────

class RiskArticle(BaseModel):
    id: str
    title: str
    url: str
    published_at: Optional[str]
    source: str
    matched_keywords: List[str]
    category: str
    category_label: str
    risk_score: float
    time_multiplier: float


class CompanyScore(BaseModel):
    company: str
    sector: Optional[str]
    ceo: Optional[str]
    score: int
    risk_label: str
    risk_total: float
    risk_articles_count: int
    top_categories: List[str]
    top_categories_labels: List[str]
    risk_articles: List[RiskArticle]
    cached_at: Optional[str]


class CompanyListItem(BaseModel):
    company: str
    sector: Optional[str]
    ceo: Optional[str]
    score: Optional[int]
    risk_label: Optional[str]
    cached_at: Optional[str]


class HealthResponse(BaseModel):
    status: str
    cache_exists: bool
    cache_file: str
    cache_companies: int
    cache_updated_at: Optional[str]
    timestamp: str


class RefreshResponse(BaseModel):
    company: str
    status: str
    message: str
    score: Optional[CompanyScore]


# ─────────────────────── HELPERS ────────────────────────────────────────────

def _load_cache() -> Dict[str, Any]:
    """Wczytuje plik cache. Zwraca pusty słownik gdy brak pliku."""
    if not CACHE_FILE.exists():
        return {"companies": {}}
    with open(CACHE_FILE, encoding="utf-8") as f:
        return json.load(f)


def _save_cache(data: Dict[str, Any]) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _find_company(cache: Dict, name: str) -> Optional[str]:
    """
    Wyszukuje firmę case-insensitive i po częściowym dopasowaniu.
    Zwraca oryginalny klucz lub None.
    """
    companies = cache.get("companies", {})
    name_lower = name.strip().lower()

    if name in companies:
        return name

    for key in companies:
        if key.lower() == name_lower:
            return key

    matches = [key for key in companies if name_lower in key.lower()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        return min(matches, key=len)

    return None


def _build_company_score(company_name: str, data: Dict[str, Any]) -> CompanyScore:
    """Buduje obiekt CompanyScore z danych firmy."""
    safety = data.get("safety") or score_company(data)

    top_labels = [
        KEYWORD_CATEGORIES[c]["label"]
        for c in safety["top_categories"]
        if c in KEYWORD_CATEGORIES
    ]

    return CompanyScore(
        company=company_name,
        sector=data.get("sector"),
        ceo=data.get("ceo"),
        score=safety["score"],
        risk_label=safety["risk_label"],
        risk_total=safety["risk_total"],
        risk_articles_count=safety["risk_articles_count"],
        top_categories=safety["top_categories"],
        top_categories_labels=top_labels,
        risk_articles=[RiskArticle(**a) for a in safety["risk_articles"]],
        cached_at=data.get("fetched_at"),
    )


# ─────────────────────── ENDPOINTY ──────────────────────────────────────────

@app.get("/health", response_model=HealthResponse, tags=["System"])
def health():
    """Status serwera i informacje o cache."""
    cache = _load_cache()
    companies = cache.get("companies", {})
    updated_at = cache.get("fetched_at") or cache.get("scraped_at")

    return HealthResponse(
        status="ok",
        cache_exists=CACHE_FILE.exists(),
        cache_file=str(CACHE_FILE),
        cache_companies=len(companies),
        cache_updated_at=updated_at,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/companies", response_model=List[CompanyListItem], tags=["Companies"])
def list_companies(
    q: Optional[str] = Query(None, description="Filtruj po nazwie firmy"),
):
    """
    Zwraca listę firm dostępnych w cache.
    Opcjonalnie filtruje po fragmencie nazwy (?q=orlen).
    """
    cache = _load_cache()
    companies = cache.get("companies", {})

    result = []
    for name, data in companies.items():
        if q and q.lower() not in name.lower():
            continue

        safety = data.get("safety")
        result.append(CompanyListItem(
            company=name,
            sector=data.get("sector"),
            ceo=data.get("ceo"),
            score=safety["score"] if safety else None,
            risk_label=safety["risk_label"] if safety else None,
            cached_at=data.get("fetched_at"),
        ))

    result.sort(key=lambda x: (x.score or 101))
    return result


@app.get("/company/{name}", response_model=CompanyScore, tags=["Companies"])
def get_company(name: str):
    """
    Zwraca pełny score bezpieczeństwa dla firmy.

    Wyszukiwanie jest case-insensitive i obsługuje częściowe dopasowanie,
    np. 'orlen' znajdzie 'PKN Orlen S.A.'.
    """
    cache = _load_cache()
    key = _find_company(cache, name)

    if not key:
        raise HTTPException(
            status_code=404,
            detail=f"Firma '{name}' nie została znaleziona w cache. "
                   f"Użyj POST /company/{name}/refresh aby pobrać dane.",
        )

    data = cache["companies"][key]

    if "safety" not in data:
        logger.info(f"Brak safety w cache dla '{key}', przeliczam…")
        data["safety"] = score_company(data)
        _save_cache(cache)

    return _build_company_score(key, data)


@app.post("/company/{name}/refresh", response_model=RefreshResponse, tags=["Companies"])
def refresh_company(name: str):
    """
    Uruchamia scraper dla podanej firmy, aktualizuje cache i zwraca nowy score.

    Scraper powinien być skonfigurowany w zmiennej SCRAPER_CMD.
    """
    logger.info(f"Odświeżanie danych dla firmy: '{name}'")

    cmd = [c.replace("{company}", name) for c in SCRAPER_CMD]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            logger.error(f"Scraper błąd:\n{result.stderr}")
            raise HTTPException(
                status_code=502,
                detail={
                    "message": "Scraper zakończył się błędem.",
                    "stderr": result.stderr[-500:],
                },
            )

        logger.info(f"Scraper zakończony dla '{name}'")

    except subprocess.TimeoutExpired:
        raise HTTPException(
            status_code=504,
            detail="Scraper przekroczył limit czasu (120s).",
        )
    except FileNotFoundError:
        raise HTTPException(
            status_code=500,
            detail=f"Nie znaleziono scrapera: {cmd[0]}. Sprawdź SCRAPER_CMD w api.py.",
        )

    cache = _load_cache()
    key = _find_company(cache, name)

    if not key:
        return RefreshResponse(
            company=name,
            status="error",
            message=f"Scraper zakończył się pomyślnie, ale firma '{name}' nie pojawiła się w cache.",
            score=None,
        )

    data = cache["companies"][key]
    data["safety"] = score_company(data)
    _save_cache(cache)

    return RefreshResponse(
        company=key,
        status="refreshed",
        message=f"Dane zaktualizowane pomyślnie.",
        score=_build_company_score(key, data),
    )
