"""
Main orchestrator - uruchamia scraping dla wszystkich firm z listy.

Użycie:
    python main.py                          # scraping wszystkich firm
    python main.py --limit 10              # tylko 10 firm (test)
    python main.py --company "PKN Orlen"   # jedna firma
    python main.py --resume                # wznów od miejsca, gdzie skończyłeś
    python main.py --output wyniki.json    # własny plik wyjściowy
"""

import json
import time
import logging
import argparse
import requests
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Dict, Optional

from companies import COMPANIES
from ceo_finder import find_ceo
from news_scraper import scrape_company_news, DELAY_BETWEEN_COMPANIES
from scorer import score_company, score_all, SCORE_LABELS

# ─────────────────────── KONFIGURACJA ───────────────────────────────────────

DEFAULT_OUTPUT = "results/news_results.json"
PROGRESS_FILE = "results/progress.json"
LOG_FILE = "results/scraper.log"

# Utwórz folder results zanim logger spróbuje zapisać plik
Path("results").mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


# ─────────────────────── HELPERS ────────────────────────────────────────────

def load_progress(progress_file: str) -> set:
    """Ładuje listę już przetworzonych firm (do wznawiania)."""
    try:
        with open(progress_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data.get("done", []))
    except FileNotFoundError:
        return set()


def save_progress(done: set, progress_file: str):
    """Zapisuje postęp."""
    Path(progress_file).parent.mkdir(parents=True, exist_ok=True)
    with open(progress_file, "w", encoding="utf-8") as f:
        json.dump({"done": list(done), "updated_at": datetime.now().isoformat()}, f)


def load_existing_results(output_file: str) -> Dict:
    """Ładuje istniejące wyniki (do wznawiania)."""
    try:
        with open(output_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_results(results: Dict, output_file: str):
    """Zapisuje wyniki do JSON."""
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    logger.info(f"💾 Zapisano wyniki do: {output_file}")


def build_summary(results: Dict) -> Dict:
    """Tworzy podsumowanie statystyk."""
    total_companies = len(results.get("companies", {}))
    total_articles = sum(
        v.get("total_articles", 0)
        for v in results.get("companies", {}).values()
    )

    companies_with_hits = [
        name for name, data in results.get("companies", {}).items()
        if data.get("total_articles", 0) > 0
    ]

    # Top firmy po liczbie artykułów
    top_companies = sorted(
        results.get("companies", {}).items(),
        key=lambda x: x[1].get("total_articles", 0),
        reverse=True,
    )[:20]

    return {
        "total_companies_scraped": total_companies,
        "total_articles_found": total_articles,
        "companies_with_news": len(companies_with_hits),
        "top_20_by_article_count": [
            {"company": name, "articles": data.get("total_articles", 0)}
            for name, data in top_companies
        ],
    }


# ─────────────────────── GŁÓWNA LOGIKA ──────────────────────────────────────

def run_scraper(
    companies: List[Dict],
    output_file: str = DEFAULT_OUTPUT,
    resume: bool = False,
    delay: float = DELAY_BETWEEN_COMPANIES,
):
    """Uruchamia scraping dla listy firm."""

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8",
    })

    # Załaduj istniejące wyniki jeśli wznowienie
    if resume:
        existing = load_existing_results(output_file)
        done = load_progress(PROGRESS_FILE)
        logger.info(f"↩️  Wznawianie: już przetworzone {len(done)} firm")
    else:
        existing = {}
        done = set()

    results = existing if resume else {
        "meta": {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "total_companies": len(companies),
            "keywords_used": [
                "korupcja", "afera", "Rosja", "sankcje", "przekręt",
                "łapówka", "pranie pieniędzy", "CBA", "ABW", "prokuratura",
            ],
        },
        "companies": {},
        "summary": {},
    }

    total = len(companies)

    for idx, company in enumerate(companies, 1):
        name = company["name"]

        if resume and name in done:
            logger.info(f"[{idx}/{total}] ⏭  Pominięto (już zrobione): {name}")
            continue

        logger.info(f"\n[{idx}/{total}] ▶ {name}")

        try:
            # Znajdź CEO (znany lub przez scraping)
            ceo = find_ceo(
                company_name=name,
                known_ceo=company.get("ceo"),
                session=session,
            )
            if ceo and ceo != company.get("ceo"):
                logger.info(f"  → CEO znaleziony dynamicznie: {ceo}")

            # Scraping newsów
            news_data = scrape_company_news(
                company_name=name,
                ceo_name=ceo,
                session=session,
            )

            # Dodaj metadane firmy
            news_data["sector"] = company.get("sector")
            news_data["ticker"] = company.get("ticker")

            # Oblicz safety score
            news_data["safety"] = score_company(news_data)

            results["companies"][name] = news_data
            done.add(name)

            # Zapisz po każdej firmie (checkpoint)
            results["summary"] = build_summary(results)
            save_results(results, output_file)
            save_progress(done, PROGRESS_FILE)

            safety = news_data["safety"]
            score_display = SCORE_LABELS.get(safety["risk_label"], safety["risk_label"])
            logger.info(
                f"[{idx}/{total}] ✅ {name}: "
                f"{news_data['total_articles']} artykułów | "
                f"Score: {safety['score']}/100 {score_display} "
                f"(CEO: {ceo or 'nieznany'})"
            )

        except KeyboardInterrupt:
            logger.warning("⚠️  Przerwano przez użytkownika. Zapisuję postęp...")
            results["summary"] = build_summary(results)
            save_results(results, output_file)
            save_progress(done, PROGRESS_FILE)
            raise

        except Exception as e:
            logger.error(f"[{idx}/{total}] ❌ Błąd dla '{name}': {e}", exc_info=True)
            results["companies"][name] = {
                "company": name,
                "ceo": company.get("ceo"),
                "error": str(e),
                "total_articles": 0,
            }

        # Przerwa między firmami
        if idx < total:
            time.sleep(delay)

    # Finalne zapisanie
    results["meta"]["finished_at"] = datetime.now(timezone.utc).isoformat()
    results["summary"] = build_summary(results)
    save_results(results, output_file)

    logger.info(
        f"\n🏁 Zakończono!\n"
        f"   Firmy: {results['summary']['total_companies_scraped']}\n"
        f"   Artykuły: {results['summary']['total_articles_found']}\n"
        f"   Wyniki: {output_file}"
    )

    # Drukuj ranking score
    scored = sorted(
        [
            (name, data.get("safety", {}))
            for name, data in results.get("companies", {}).items()
            if "safety" in data
        ],
        key=lambda x: x[1].get("score", 100),
    )
    if scored:
        print("\n📊 TOP RYZYKOWNYCH FIRM (score od najniższego):")
        for name, s in scored[:15]:
            label = SCORE_LABELS.get(s.get("risk_label", ""), "")
            cats = ", ".join(s.get("top_categories", [])) or "—"
            print(f"   [{s.get('score', '?'):>3}/100] {name:<42} {label}  {cats}")

    return results


# ─────────────────────── CLI ────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Scraper newsów o polskich firmach - korupcja, Rosja, afery"
    )
    parser.add_argument(
        "--limit", type=int, default=None,
        help="Ogranicz do N firm (np. --limit 10 do testów)"
    )
    parser.add_argument(
        "--company", type=str, default=None,
        help='Scraping tylko dla jednej firmy (np. --company "PKN Orlen")'
    )
    parser.add_argument(
        "--output", type=str, default=DEFAULT_OUTPUT,
        help=f"Plik wyjściowy JSON (domyślnie: {DEFAULT_OUTPUT})"
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="Wznów scraping od miejsca, gdzie skończyłeś"
    )
    parser.add_argument(
        "--delay", type=float, default=DELAY_BETWEEN_COMPANIES,
        help=f"Przerwa między firmami w sekundach (domyślnie: {DELAY_BETWEEN_COMPANIES})"
    )
    args = parser.parse_args()

    # Wybierz firmy
    if args.company:
        companies = [c for c in COMPANIES if args.company.lower() in c["name"].lower()]
        if not companies:
            logger.error(f"Nie znaleziono firmy: {args.company}")
            return
        logger.info(f"Tryb pojedynczej firmy: {companies[0]['name']}")
    else:
        companies = COMPANIES
        if args.limit:
            companies = companies[:args.limit]
            logger.info(f"Tryb ograniczony: {args.limit} firm")

    logger.info(
        f"🚀 Start scrapera\n"
        f"   Firm do przetworzenia: {len(companies)}\n"
        f"   Plik wyjściowy: {args.output}\n"
        f"   Wznawianie: {'TAK' if args.resume else 'NIE'}\n"
        f"   Przerwa między firmami: {args.delay}s"
    )

    run_scraper(
        companies=companies,
        output_file=args.output,
        resume=args.resume,
        delay=args.delay,
    )


if __name__ == "__main__":
    main()
