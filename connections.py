"""
connections.py - buduje graf połączeń między firmami.

Logika:
- Wczytuje news_results.json
- Dla każdego artykułu sprawdza, ile firm z listy jest w nim wymienionych
- Jeśli >= 2 firmy → tworzy krawędź (połączenie) między nimi
- Liczy wagę połączenia (ile artykułów je łączy) i ryzyko (ile z kw. niebezpiecznymi)

Użycie:
    python connections.py --input results/news_results.json
    python connections.py --input results/news_results.json --output results/connections.json
    python connections.py --input results/news_results.json --company "PKN Orlen"
"""

import json
import argparse
import logging
from pathlib import Path
from collections import defaultdict
from itertools import combinations
from datetime import datetime, timezone
from typing import Dict, List, Tuple, Any

from keywords import ALL_KEYWORDS_PL, ALL_KEYWORDS_EN

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

RISK_KEYWORDS = set([kw.lower() for kw in ALL_KEYWORDS_PL + ALL_KEYWORDS_EN])

# ─────────────────────── HELPERS ────────────────────────────────────────────

def load_results(path: str) -> Dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_all_company_names(results: Dict) -> List[str]:
    return list(results.get("companies", {}).keys())


def collect_all_articles(results: Dict) -> List[Dict]:
    """
    Zbiera WSZYSTKIE artykuły ze wszystkich firm w jedną płaską listę.
    Każdy artykuł dostaje pole 'source_company' - z jakiej firmy pochodzi.
    Deduplikuje po (title[:60]) żeby ten sam artykuł nie był liczony wielokrotnie.
    """
    seen = set()
    articles = []

    for company_name, data in results.get("companies", {}).items():
        for field in ("company_news", "company_news_general", "ceo_news"):
            for article in data.get(field, []):
                key = article.get("title", "")[:60].lower()
                if key in seen or not key:
                    continue
                seen.add(key)
                enriched = dict(article)
                enriched["source_company"] = company_name
                articles.append(enriched)

    logger.info(f"Zebrano {len(articles)} unikalnych artykułów")
    return articles


def find_companies_in_article(
    article: Dict,
    company_names: List[str],
    name_index: Dict[str, str],  # lowercase_variant -> canonical_name
) -> List[str]:
    """
    Sprawdza które firmy z listy są wymienione w tytule lub opisie artykułu.
    Zwraca listę nazw kanoicznych.
    """
    title = article.get("title", "").lower()
    summary = article.get("summary", "").lower()
    full_text = title + " " + summary

    found = set()
    for variant, canonical in name_index.items():
        if variant in full_text:
            found.add(canonical)

    return list(found)


GENERIC_WORDS = {
    "polska", "polsk", "polskie", "polskich", "group", "grupa", "spółka",
    "holding", "capital", "invest", "trade", "media", "energy", "power",
    "solutions", "services", "finance", "technologies", "technology",
}

def build_name_index(company_names: List[str]) -> Dict[str, str]:
    """
    Buduje indeks: wariant_lowercase → nazwa_kanoniczna.
    Obsługuje:
    - Pełną nazwę
    - Akronimy (KGHM, PGE, PKN) - wszystkie wielkie litery >= 2 znaki
    - Słowa >= 5 liter które nie są słowami generycznymi
    """
    index = {}
    for name in company_names:
        # Pełna nazwa lowercase
        index[name.lower()] = name

        for word in name.split():
            clean = word.strip(".,()&-/")
            if not clean:
                continue

            # Akronimy: wszystkie duże litery, >= 2 znaki (np. KGHM, PGE, PKN, CCC)
            if clean.isupper() and len(clean) >= 2:
                index[clean.lower()] = name

            # Słowa >= 5 liter, nie generyczne, nie liczby
            elif len(clean) >= 5 and not clean.isdigit():
                w = clean.lower()
                if w not in GENERIC_WORDS:
                    index[w] = name

    return index


def is_risky_article(article: Dict) -> bool:
    """Zwraca True jeśli artykuł zawiera słowa kluczowe ryzyka."""
    if article.get("matched_keywords"):
        return True
    full_text = (article.get("title", "") + " " + article.get("summary", "")).lower()
    return any(kw in full_text for kw in RISK_KEYWORDS)


def risk_level(weight: int, risky_weight: int) -> str:
    """Prosta klasyfikacja poziomu ryzyka połączenia."""
    if risky_weight == 0:
        return "neutral"
    ratio = risky_weight / weight
    if ratio >= 0.7 or risky_weight >= 5:
        return "high"
    if ratio >= 0.3 or risky_weight >= 2:
        return "medium"
    return "low"


# ─────────────────────── GŁÓWNA LOGIKA ──────────────────────────────────────

def build_connections(results: Dict) -> Dict[str, Any]:
    """
    Buduje graf połączeń z wyników scrapera.

    Zwraca:
    {
        "nodes": { "PKN Orlen": { "total_articles": N, "risk_score": X, ... } },
        "edges": [
            {
                "company_a": "PKN Orlen",
                "company_b": "PGE",
                "weight": 3,          # ile artykułów łączy obie firmy
                "risky_weight": 2,    # ile z nich ma słowa kluczowe ryzyka
                "risk_level": "medium",
                "articles": [ { title, url, published_at, matched_keywords } ]
            }
        ],
        "meta": { ... }
    }
    """
    company_names = get_all_company_names(results)
    logger.info(f"Firm na liście: {len(company_names)}")

    name_index = build_name_index(company_names)
    articles = collect_all_articles(results)

    # edge_key → lista artykułów które tworzą połączenie
    edges: Dict[Tuple[str, str], List[Dict]] = defaultdict(list)
    # edge_key → ile z nich to ryzykowne
    edges_risky: Dict[Tuple[str, str], int] = defaultdict(int)

    # Statystyki węzłów
    node_article_count: Dict[str, int] = defaultdict(int)
    node_risky_count: Dict[str, int] = defaultdict(int)

    for article in articles:
        found = find_companies_in_article(article, company_names, name_index)

        # Aktualizuj statystyki węzłów
        for company in found:
            node_article_count[company] += 1
            if is_risky_article(article):
                node_risky_count[company] += 1

        # Jeśli artykuł wymienia >= 2 firmy → utwórz krawędzie
        if len(found) < 2:
            continue

        risky = is_risky_article(article)

        article_summary = {
            "title": article.get("title", ""),
            "url": article.get("url", ""),
            "published_at": article.get("published_at"),
            "source": article.get("source", ""),
            "matched_keywords": article.get("matched_keywords", []),
            "is_risky": risky,
        }

        # Utwórz krawędź dla każdej pary firm w artykule
        for a, b in combinations(sorted(found), 2):
            key = (a, b)
            edges[key].append(article_summary)
            if risky:
                edges_risky[key] += 1

    # Zbuduj listę krawędzi
    edge_list = []
    for (a, b), article_list in edges.items():
        w = len(article_list)
        rw = edges_risky[(a, b)]
        edge_list.append({
            "company_a": a,
            "company_b": b,
            "weight": w,
            "risky_weight": rw,
            "risk_level": risk_level(w, rw),
            "articles": article_list,
        })

    # Sortuj: najpierw najcięższe / najbardziej ryzykowne
    edge_list.sort(key=lambda e: (e["risky_weight"], e["weight"]), reverse=True)

    # Zbuduj węzły (tylko firmy które mają jakieś artykuły lub połączenia)
    connected_companies = set()
    for e in edge_list:
        connected_companies.add(e["company_a"])
        connected_companies.add(e["company_b"])

    nodes = {}
    for company in company_names:
        total = node_article_count.get(company, 0)
        risky = node_risky_count.get(company, 0)
        connections = sum(
            1 for e in edge_list
            if e["company_a"] == company or e["company_b"] == company
        )
        if total == 0 and connections == 0:
            continue
        nodes[company] = {
            "total_articles": total,
            "risky_articles": risky,
            "connections_count": connections,
            "risk_score": round(risky / total, 2) if total > 0 else 0.0,
            "safety_score": results["companies"].get(company, {}).get("safety", {}).get("score"),
            "safety_label": results["companies"].get(company, {}).get("safety", {}).get("risk_label"),
            "ceo": results["companies"].get(company, {}).get("ceo"),
            "sector": results["companies"].get(company, {}).get("sector"),
        }

    high_risk_edges = [e for e in edge_list if e["risk_level"] == "high"]
    medium_risk_edges = [e for e in edge_list if e["risk_level"] == "medium"]

    logger.info(
        f"Graf: {len(nodes)} węzłów, {len(edge_list)} krawędzi "
        f"(high: {len(high_risk_edges)}, medium: {len(medium_risk_edges)})"
    )

    return {
        "meta": {
            "built_at": datetime.now(timezone.utc).isoformat(),
            "total_nodes": len(nodes),
            "total_edges": len(edge_list),
            "high_risk_edges": len(high_risk_edges),
            "medium_risk_edges": len(medium_risk_edges),
            "neutral_edges": len([e for e in edge_list if e["risk_level"] == "neutral"]),
        },
        "nodes": nodes,
        "edges": edge_list,
    }


def query_company(graph: Dict, company_name: str) -> Dict:
    """
    Zwraca wszystkie połączenia dla konkretnej firmy.
    Szuka częściowego dopasowania nazwy.
    """
    match = None
    for node in graph["nodes"]:
        if company_name.lower() in node.lower():
            match = node
            break

    if not match:
        return {"error": f"Nie znaleziono firmy: {company_name}"}

    connected_edges = [
        e for e in graph["edges"]
        if e["company_a"] == match or e["company_b"] == match
    ]
    connected_edges.sort(key=lambda e: (e["risky_weight"], e["weight"]), reverse=True)

    return {
        "company": match,
        "node_data": graph["nodes"][match],
        "connections": [
            {
                "connected_to": e["company_b"] if e["company_a"] == match else e["company_a"],
                "weight": e["weight"],
                "risky_weight": e["risky_weight"],
                "risk_level": e["risk_level"],
                "sample_articles": e["articles"][:3],
            }
            for e in connected_edges
        ],
    }


# ─────────────────────── CLI ────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Buduje graf połączeń między firmami z wyników scrapera"
    )
    parser.add_argument(
        "--input", type=str, default="results/news_results.json",
        help="Plik JSON z wynikami scrapera (domyślnie: results/news_results.json)"
    )
    parser.add_argument(
        "--output", type=str, default="results/connections.json",
        help="Plik wyjściowy JSON z grafem (domyślnie: results/connections.json)"
    )
    parser.add_argument(
        "--company", type=str, default=None,
        help='Pokaż połączenia tylko dla jednej firmy (np. --company "PKN Orlen")'
    )
    args = parser.parse_args()

    # Wczytaj wyniki
    logger.info(f"Wczytuję: {args.input}")
    results = load_results(args.input)

    # Zbuduj graf
    graph = build_connections(results)

    # Zapisz pełny graf
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(graph, f, ensure_ascii=False, indent=2)
    logger.info(f"Graf zapisany: {args.output}")

    # Opcjonalne: pokaż połączenia dla jednej firmy
    if args.company:
        result = query_company(graph, args.company)
        print("\n" + "═" * 60)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("═" * 60)

    # Podsumowanie w terminalu
    print("\n📊 PODSUMOWANIE GRAFU:")
    print(f"   Węzły (firmy): {graph['meta']['total_nodes']}")
    print(f"   Krawędzie (połączenia): {graph['meta']['total_edges']}")
    print(f"   🔴 High risk:   {graph['meta']['high_risk_edges']}")
    print(f"   🟡 Medium risk: {graph['meta']['medium_risk_edges']}")
    print(f"   ⚪ Neutral:     {graph['meta']['neutral_edges']}")

    print("\n🔴 TOP 10 NAJBARDZIEJ RYZYKOWNYCH POŁĄCZEŃ:")
    for e in graph["edges"][:10]:
        flag = {"high": "🔴", "medium": "🟡", "low": "🟢", "neutral": "⚪"}.get(e["risk_level"], "")
        print(
            f"   {flag} {e['company_a']} ↔ {e['company_b']}"
            f" | artykuły: {e['weight']} (ryzykowne: {e['risky_weight']})"
        )

    print(f"\n✅ Gotowe! Pełny graf: {args.output}")


if __name__ == "__main__":
    main()
