"""
scorer.py - Oblicza score bezpieczeństwa dla firm na podstawie newsów.

Score 0-100:
  100 = Brak sygnałów ryzyka (bezpieczna współpraca)
  0   = Bardzo wysoki poziom ryzyka

Formuła: score = max(0, 100 − total_risk × 4)

Każdy artykuł z dopasowanymi słowami kluczowymi wnosi ryzyko:
  ryzyko_artykułu = waga_kategorii × mnożnik_czasu

Wagi kategorii ryzyka:
  5 — Powiązania z Rosją
  4 — Korupcja, Pranie pieniędzy
  3 — Unikanie podatków, Powiązania z Chinami, Śledztwa
  2 — Konflikt interesów
  1 — Ogólny skandal/afera

Mnożnik czasu (time decay):
  < 3 miesiące  → 1.00  (pełne ryzyko)
  3–6 miesięcy  → 0.90
  6–12 miesięcy → 0.75
  1–2 lata      → 0.50
  2–5 lat       → 0.20
  > 5 lat       → 0.05
  brak daty     → 0.30

Użycie jako skrypt:
    python scorer.py --input results/news_results.json
    python scorer.py --input results/news_results.json --company "PKN Orlen"
    python scorer.py --input results/news_results.json --output results/scores.json
"""

import json
import argparse
import logging
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple

logger = logging.getLogger(__name__)

# ─────────────────────── KATEGORIE RYZYKA ───────────────────────────────────

KEYWORD_CATEGORIES: Dict[str, Dict[str, Any]] = {
    "russia": {
        "label": "Russia ties",
        "label_pl": "Powiązania z Rosją",
        "weight": 5,
        "keywords": [
            "rosja", "rosyjski", "russia", "russian", "kreml", "kremlin", "fsb",
            "oligarcha", "oligarch", "sanctions russia", "omijanie sankcji",
            "sanctions evasion", "powiązania z rosją", "sankcje rosja",
            "ties to russia",
        ],
    },
    "money_laundering": {
        "label": "Money laundering",
        "label_pl": "Pranie pieniędzy",
        "weight": 4,
        "keywords": [
            "pranie pieniędzy", "money laundering", "czarne pieniądze", "giif",
            "finansowanie terroryzmu", "nielegalne przelewy", "podejrzane transakcje",
        ],
    },
    "corruption": {
        "label": "Corruption",
        "label_pl": "Korupcja",
        "weight": 4,
        "keywords": [
            "korupcja", "łapówka", "łapówkarstwo", "przekupstwo", "malwersacja",
            "defraudacja", "nepotyzm", "corruption", "bribery", "kickback",
            "fraud", "embezzlement", "przekręt",
        ],
    },
    "tax_evasion": {
        "label": "Tax evasion",
        "label_pl": "Unikanie podatków",
        "weight": 3,
        "keywords": [
            "unikanie podatków", "tax evasion", "tax avoidance", "tax haven",
            "offshore", "karuzela vat", "vat fraud", "rajy podatkowe",
            "optymalizacja podatkowa",
        ],
    },
    "china_ties": {
        "label": "China ties",
        "label_pl": "Powiązania z Chinami",
        "weight": 3,
        "keywords": [
            "chiny powiązania", "china ties", "huawei", "szpiegostwo przemysłowe",
            "industrial espionage", "chiński kapitał",
        ],
    },
    "investigation": {
        "label": "Investigation",
        "label_pl": "Śledztwo/zarzuty",
        "weight": 2,
        "keywords": [
            "cba", "abw", "prokuratura", "zarzuty", "aresztowany", "zatrzymany",
            "arrested", "charged", "investigation", "śledztwo",
        ],
    },
    "conflict_of_interest": {
        "label": "Conflict of interest",
        "label_pl": "Konflikt interesów",
        "weight": 2,
        "keywords": [
            "konflikt interesów", "conflict of interest", "lobbying", "lobbing",
            "revolving door", "polityczne powiązania",
        ],
    },
    "scandal": {
        "label": "Scandal",
        "label_pl": "Skandal/afera",
        "weight": 1,
        "keywords": ["afera", "skandal", "scandal"],
    },
}

SCORE_LABELS = {
    "low":      "🟢 LOW RISK",
    "moderate": "🟡 MODERATE",
    "elevated": "🟠 ELEVATED",
    "high":     "🔴 HIGH RISK",
    "critical": "🔴 CRITICAL",
}


# ─────────────────────── CORE SCORING ───────────────────────────────────────

def get_time_multiplier(published_at: Optional[str]) -> float:
    """Zwraca mnożnik czasu dla artykułu (im starszy, tym mniejszy wpływ)."""
    if not published_at:
        return 0.30
    try:
        dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        months_ago = (datetime.now(timezone.utc) - dt).days / 30
    except (ValueError, TypeError):
        return 0.30

    if months_ago < 3:   return 1.00
    if months_ago < 6:   return 0.90
    if months_ago < 12:  return 0.75
    if months_ago < 24:  return 0.50
    if months_ago < 60:  return 0.20
    return 0.05


def classify_keywords(keywords: List[str]) -> Tuple[Optional[str], float]:
    """
    Przypisuje listę słów kluczowych do kategorii o najwyższej wadze.
    Zwraca (nazwa_kategorii, waga) lub (None, 0) gdy brak dopasowania.
    """
    best_cat: Optional[str] = None
    best_weight: float = 0.0

    for kw in keywords:
        kw_lower = kw.lower()
        for cat_key, cat in KEYWORD_CATEGORIES.items():
            for pattern in cat["keywords"]:
                if pattern in kw_lower or kw_lower in pattern:
                    if cat["weight"] > best_weight:
                        best_weight = float(cat["weight"])
                        best_cat = cat_key
                    break

    return best_cat, best_weight


def score_company(company_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Oblicza score bezpieczeństwa dla jednej firmy.

    Zwraca słownik:
    {
        "score": int (0–100),
        "risk_total": float,
        "risk_label": str,          # "low" | "moderate" | "elevated" | "high" | "critical"
        "risk_articles": [...],     # artykuły z sygnałami ryzyka, posortowane wg wpływu
        "category_hits": {...},     # liczba artykułów per kategoria
        "top_categories": [...],    # max 3 najgroźniejsze kategorie
    }
    """
    articles = (
        company_data.get("company_news", [])
        + company_data.get("ceo_news", [])
    )

    total_risk = 0.0
    risk_articles: List[Dict] = []
    category_hits: Dict[str, int] = {}

    for article in articles:
        keywords = article.get("matched_keywords", [])
        if not keywords:
            continue

        cat_key, weight = classify_keywords(keywords)
        if not cat_key or weight == 0:
            continue

        time_mult = get_time_multiplier(article.get("published_at"))
        risk = weight * time_mult
        total_risk += risk

        category_hits[cat_key] = category_hits.get(cat_key, 0) + 1

        risk_articles.append({
            "id": article.get("id", ""),
            "title": article.get("title", ""),
            "url": article.get("url", ""),
            "published_at": article.get("published_at"),
            "source": article.get("source", ""),
            "matched_keywords": keywords,
            "category": cat_key,
            "category_label": KEYWORD_CATEGORIES[cat_key]["label"],
            "risk_score": round(risk, 3),
            "time_multiplier": round(time_mult, 2),
        })

    risk_articles.sort(key=lambda x: x["risk_score"], reverse=True)

    score = max(0, min(100, round(100 - total_risk * 4)))
    label = _score_label(score)

    top_categories = sorted(
        category_hits.keys(),
        key=lambda c: KEYWORD_CATEGORIES[c]["weight"],
        reverse=True,
    )[:3]

    return {
        "score": score,
        "risk_total": round(total_risk, 2),
        "risk_label": label,
        "risk_articles": risk_articles,
        "risk_articles_count": len(risk_articles),
        "category_hits": category_hits,
        "top_categories": top_categories,
    }


def _score_label(score: int) -> str:
    if score >= 80: return "low"
    if score >= 60: return "moderate"
    if score >= 40: return "elevated"
    if score >= 20: return "high"
    return "critical"


# ─────────────────────── BATCH SCORING ──────────────────────────────────────

def score_all(results: Dict[str, Any]) -> Dict[str, Any]:
    """
    Przelicza score dla wszystkich firm w wynikach scrapera.
    Modyfikuje 'results' w miejscu — dodaje klucz 'safety' do każdej firmy.
    Zwraca słownik podsumowania z rankingiem.
    """
    ranking = []

    for company_name, data in results.get("companies", {}).items():
        safety = score_company(data)
        data["safety"] = safety          # wstrzyknij do oryginalnych wyników
        ranking.append({
            "company": company_name,
            "sector": data.get("sector"),
            "ceo": data.get("ceo"),
            "score": safety["score"],
            "risk_label": safety["risk_label"],
            "risk_total": safety["risk_total"],
            "risk_articles_count": safety["risk_articles_count"],
            "top_categories": safety["top_categories"],
        })

    ranking.sort(key=lambda x: x["score"])  # riskiest first

    by_label: Dict[str, List] = {
        "critical": [], "high": [], "elevated": [], "moderate": [], "low": []
    }
    for entry in ranking:
        by_label.get(entry["risk_label"], []).append(entry)

    return {
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "total_companies": len(ranking),
        "ranking": ranking,
        "by_risk_level": by_label,
    }


# ─────────────────────── CLI ────────────────────────────────────────────────

def _print_summary(summary: Dict, company_filter: Optional[str] = None) -> None:
    """Drukuje czytelne podsumowanie w terminalu."""
    if company_filter:
        hits = [r for r in summary["ranking"] if company_filter.lower() in r["company"].lower()]
        if not hits:
            print(f"\n⚠️  Nie znaleziono firmy: '{company_filter}'")
            return
        for r in hits:
            _print_company_detail(r)
        return

    print("\n" + "═" * 62)
    print("  SAFETY SCORE RANKING")
    print("═" * 62)

    for level in ("critical", "high", "elevated", "moderate", "low"):
        entries = summary["by_risk_level"].get(level, [])
        if not entries:
            continue
        label = {"critical": "🔴 CRITICAL", "high": "🔴 HIGH RISK",
                 "elevated": "🟠 ELEVATED", "moderate": "🟡 MODERATE",
                 "low": "🟢 LOW RISK"}[level]
        print(f"\n  {label} ({len(entries)} firm{'a' if len(entries)==1 else 'y' if len(entries)<5 else ''})")
        for r in entries:
            cats = ", ".join(KEYWORD_CATEGORIES[c]["label"] for c in r["top_categories"]) or "—"
            print(
                f"    [{r['score']:>3}] {r['company']:<40} "
                f"| artykuły ryzyka: {r['risk_articles_count']:<4}"
                f"| {cats}"
            )

    print("\n" + "═" * 62)
    print(f"  Łącznie: {summary['total_companies']} firm")
    print("═" * 62 + "\n")


def _print_company_detail(r: Dict) -> None:
    print(f"\n{'═'*62}")
    print(f"  {r['company']}")
    print(f"  Score: {r['score']}/100  ({SCORE_LABELS.get(r['risk_label'], r['risk_label'])})")
    if r.get("sector"):
        print(f"  Sektor: {r['sector']}")
    if r.get("ceo"):
        print(f"  CEO: {r['ceo']}")
    if r.get("top_categories"):
        cats = ", ".join(KEYWORD_CATEGORIES[c]["label"] for c in r["top_categories"])
        print(f"  Kategorie ryzyka: {cats}")
    print(f"  Artykuły ryzyka: {r['risk_articles_count']}")
    print(f"{'═'*62}\n")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    parser = argparse.ArgumentParser(
        description="Oblicza score bezpieczeństwa firm na podstawie wyników scrapera"
    )
    parser.add_argument(
        "--input", "-i", default="results/news_results.json",
        help="Plik JSON z wynikami scrapera (domyślnie: results/news_results.json)"
    )
    parser.add_argument(
        "--output", "-o", default=None,
        help="Zapisz wyniki do pliku JSON (opcjonalne)"
    )
    parser.add_argument(
        "--company", "-c", default=None,
        help='Pokaż szczegóły tylko dla jednej firmy (np. --company "PKN Orlen")'
    )
    parser.add_argument(
        "--save-enriched", action="store_true",
        help="Zapisz wzbogacone wyniki (z polem 'safety') do pliku wejściowego"
    )
    args = parser.parse_args()

    logger.info(f"Wczytuję wyniki: {args.input}")
    with open(args.input, "r", encoding="utf-8") as f:
        results = json.load(f)

    logger.info("Obliczam score…")
    summary = score_all(results)

    _print_summary(summary, company_filter=args.company)

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        logger.info(f"Wyniki score zapisane: {args.output}")

    if args.save_enriched:
        with open(args.input, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        logger.info(f"Wzbogacone wyniki zapisane: {args.input}")


if __name__ == "__main__":
    main()
