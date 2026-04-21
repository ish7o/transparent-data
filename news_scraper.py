"""
News Scraper - zbiera newsy z:
1. Google News RSS (główne źródło, PL)
2. Bing News RSS
3. DuckDuckGo News

Dla każdej firmy szuka:
- Newsów o firmie + słowa kluczowe
- Newsów o prezesie + słowa kluczowe
"""

import time
import logging
import hashlib
import requests
import feedparser
from datetime import datetime, timezone
from typing import List, Dict, Optional, Any
from urllib.parse import quote

from keywords import ALL_KEYWORDS_PL, ALL_KEYWORDS_EN

logger = logging.getLogger(__name__)

# Rate limiting - przerwy między requestami (sekundy)
DELAY_BETWEEN_QUERIES = 2.0
DELAY_BETWEEN_COMPANIES = 1.5

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8",
}


def _entry_to_article(entry: Any, source: str, query: str) -> Dict:
    """Konwertuje wpis z feedparser do słownika artykułu."""
    # Data publikacji
    pub_date = None
    if hasattr(entry, "published_parsed") and entry.published_parsed:
        try:
            pub_date = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc).isoformat()
        except Exception:
            pub_date = None

    title = entry.get("title", "").strip()
    link = entry.get("link", "").strip()
    summary = entry.get("summary", "").strip()

    # Unikalny hash artykułu
    uid = hashlib.md5(f"{title}{link}".encode()).hexdigest()[:12]

    # Sprawdź które słowa kluczowe pasują
    full_text = (title + " " + summary).lower()
    matched_keywords = []
    for kw in ALL_KEYWORDS_PL + ALL_KEYWORDS_EN:
        if kw.lower() in full_text:
            matched_keywords.append(kw)

    return {
        "id": uid,
        "title": title,
        "url": link,
        "summary": summary,
        "published_at": pub_date,
        "source": source,
        "source_query": query,
        "matched_keywords": list(set(matched_keywords)),
    }


def _relevance_score(article: Dict) -> int:
    """Im więcej pasujących słów kluczowych, tym wyższy score."""
    return len(article.get("matched_keywords", []))


# ─────────────────────────── GOOGLE NEWS RSS ────────────────────────────────

def fetch_google_news(query: str, lang: str = "pl", max_results: int = 20) -> List[Dict]:
    """Pobiera newsy z Google News RSS."""
    results = []
    try:
        encoded = quote(query)
        url = f"https://news.google.com/rss/search?q={encoded}&hl={lang}&gl=PL&ceid=PL:{lang}"
        # feedparser musi dostać nagłówki przez request_headers, nie przez HEADERS dict
        feed = feedparser.parse(
            url,
            request_headers={
                "User-Agent": HEADERS["User-Agent"],
                "Accept-Language": HEADERS["Accept-Language"],
                "Accept": "application/rss+xml, application/xml, text/xml",
            },
        )

        for entry in feed.entries[:max_results]:
            article = _entry_to_article(entry, source="google_news", query=query)
            results.append(article)

        logger.debug(f"[GoogleNews] '{query}' → {len(results)} artykułów")

    except Exception as e:
        logger.error(f"[GoogleNews] Błąd dla '{query}': {e}")

    return results


# ─────────────────────────── BING NEWS RSS ──────────────────────────────────

def fetch_bing_news(query: str, max_results: int = 15) -> List[Dict]:
    """Pobiera newsy z Bing News RSS."""
    results = []
    try:
        encoded = quote(query)
        url = f"https://www.bing.com/news/search?q={encoded}&format=RSS&mkt=pl-PL"
        feed = feedparser.parse(url, request_headers=HEADERS)

        for entry in feed.entries[:max_results]:
            article = _entry_to_article(entry, source="bing_news", query=query)
            results.append(article)

        logger.debug(f"[BingNews] '{query}' → {len(results)} artykułów")

    except Exception as e:
        logger.error(f"[BingNews] Błąd dla '{query}': {e}")

    return results


# ─────────────────────────── DUCKDUCKGO NEWS ────────────────────────────────

def fetch_ddg_news(query: str, session: requests.Session, max_results: int = 15) -> List[Dict]:
    """Pobiera newsy z DuckDuckGo News."""
    results = []
    try:
        # DDG nie ma publicznego RSS dla news, używamy lite search
        encoded = quote(query)
        url = f"https://html.duckduckgo.com/html/?q={encoded}&ia=news"
        resp = session.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()

        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "html.parser")

        # Wyciągnij wyniki news
        for item in soup.select(".result.result--news")[:max_results]:
            title_el = item.select_one(".result__title")
            link_el = item.select_one(".result__url")
            snippet_el = item.select_one(".result__snippet")
            date_el = item.select_one(".result__timestamp")

            title = title_el.get_text(strip=True) if title_el else ""
            url_text = ""
            if link_el:
                href = link_el.get("href", "")
                if href.startswith("//duckduckgo.com/l/?uddg="):
                    from urllib.parse import unquote
                    url_text = unquote(href.split("uddg=")[-1].split("&")[0])
                else:
                    url_text = href

            snippet = snippet_el.get_text(strip=True) if snippet_el else ""

            if not title:
                continue

            uid = hashlib.md5(f"{title}{url_text}".encode()).hexdigest()[:12]
            full_text = (title + " " + snippet).lower()
            matched_keywords = [
                kw for kw in ALL_KEYWORDS_PL + ALL_KEYWORDS_EN
                if kw.lower() in full_text
            ]

            results.append({
                "id": uid,
                "title": title,
                "url": url_text,
                "summary": snippet,
                "published_at": None,
                "source": "duckduckgo_news",
                "source_query": query,
                "matched_keywords": list(set(matched_keywords)),
            })

        logger.debug(f"[DDG] '{query}' → {len(results)} artykułów")

    except Exception as e:
        logger.error(f"[DDG] Błąd dla '{query}': {e}")

    return results


# ─────────────────────────── DEDUPLIKACJA ───────────────────────────────────

def deduplicate(articles: List[Dict]) -> List[Dict]:
    """Usuwa duplikaty na podstawie tytułu (fuzzy)."""
    seen_titles = set()
    seen_ids = set()
    unique = []

    for article in articles:
        title_key = article["title"].lower()[:60]
        uid = article["id"]

        if uid in seen_ids or title_key in seen_titles:
            continue

        seen_ids.add(uid)
        seen_titles.add(title_key)
        unique.append(article)

    return unique


# ─────────────────────────── GŁÓWNA FUNKCJA ─────────────────────────────────

def scrape_company_news(
    company_name: str,
    ceo_name: Optional[str],
    session: requests.Session,
    max_per_query: int = 20,
) -> Dict[str, Any]:
    """
    Zbiera wszystkie newsy dla jednej firmy i jej prezesa.

    Zwraca słownik:
    {
        "company": str,
        "ceo": str | None,
        "company_news": [...],   # newsy o firmie z kw
        "company_news_general": [...],  # newsy o firmie bez kw
        "ceo_news": [...],      # newsy o prezesie z kw
        "ceo_news_general": [...],  # newsy o prezesie bez kw
        "total_articles": int,
        "scraped_at": str,
    }
    """
    logger.info(f"━━ Scraping: {company_name} (CEO: {ceo_name or 'nieznany'})")

    all_company_news = []
    all_ceo_news = []

    # ── 1. Newsy o firmie + słowa kluczowe ──────────────────────────────────
    kw_sample = " OR ".join(ALL_KEYWORDS_PL[:8])
    q_company_kw = f'"{company_name}" ({kw_sample})'

    google_company = fetch_google_news(q_company_kw, max_results=max_per_query)
    all_company_news.extend(google_company)
    time.sleep(DELAY_BETWEEN_QUERIES)

    bing_company = fetch_bing_news(q_company_kw, max_results=max_per_query)
    all_company_news.extend(bing_company)
    time.sleep(DELAY_BETWEEN_QUERIES)

    # ── 2. Newsy o firmie ogólne (bez kw - dla kontekstu) ───────────────────
    q_company_general = f'"{company_name}"'
    google_general = fetch_google_news(q_company_general, max_results=10)
    time.sleep(DELAY_BETWEEN_QUERIES)

    # ── 3. Newsy o prezesie + słowa kluczowe ────────────────────────────────
    ceo_news_raw = []
    if ceo_name:
        q_ceo_kw = f'"{ceo_name}" ({kw_sample})'
        google_ceo = fetch_google_news(q_ceo_kw, max_results=max_per_query)
        ceo_news_raw.extend(google_ceo)
        time.sleep(DELAY_BETWEEN_QUERIES)

        bing_ceo = fetch_bing_news(q_ceo_kw, max_results=max_per_query)
        ceo_news_raw.extend(bing_ceo)
        time.sleep(DELAY_BETWEEN_QUERIES)

        # CEO + firma (bez kw)
        q_ceo_company = f'"{ceo_name}" "{company_name}"'
        google_ceo_company = fetch_google_news(q_ceo_company, max_results=10)
        ceo_news_raw.extend(google_ceo_company)
        time.sleep(DELAY_BETWEEN_QUERIES)

    # ── 4. DDG dla firmy ─────────────────────────────────────────────────────
    ddg_company = fetch_ddg_news(q_company_kw, session, max_results=10)
    all_company_news.extend(ddg_company)
    time.sleep(DELAY_BETWEEN_QUERIES)

    # ── 5. Deduplikacja i sortowanie ─────────────────────────────────────────
    company_news_dedup = deduplicate(all_company_news)
    company_general_dedup = deduplicate(google_general)
    ceo_news_dedup = deduplicate(ceo_news_raw) if ceo_name else []

    # Sortuj: najpierw artykuły z dopasowanymi słowami kluczowymi
    company_news_dedup.sort(key=_relevance_score, reverse=True)
    ceo_news_dedup.sort(key=_relevance_score, reverse=True)

    total = len(company_news_dedup) + len(ceo_news_dedup)

    logger.info(
        f"✓ {company_name}: {len(company_news_dedup)} firmowe, "
        f"{len(ceo_news_dedup)} CEO, łącznie {total}"
    )

    return {
        "company": company_name,
        "ceo": ceo_name,
        "company_news": company_news_dedup,
        "company_news_general": company_general_dedup,
        "ceo_news": ceo_news_dedup,
        "total_articles": total,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }
