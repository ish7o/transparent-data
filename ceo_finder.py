"""
CEO Finder - szuka prezesa firmy przez:
1. Wikipedia (PL)
2. DuckDuckGo instant answers
3. Google News snippet
"""

import re
import time
import logging
import requests
from bs4 import BeautifulSoup
from typing import Optional

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8",
}

# Regex do wyłapywania nazw CEO z tekstu
CEO_TITLE_PATTERNS = [
    r'prezes(?:\s+zarządu)?[:\s]+([A-ZŁŚŻŹĆŃÓĘ][a-złśżźćńóę]+\s+[A-ZŁŚŻŹĆŃÓĘ][a-złśżźćńóę]+(?:\s+[A-ZŁŚŻŹĆŃÓĘ][a-złśżźćńóę]+)?)',
    r'CEO[:\s]+([A-Z][a-z]+\s+[A-Z][a-z]+)',
    r'([A-ZŁŚŻŹĆŃÓĘ][a-złśżźćńóę]+\s+[A-ZŁŚŻŹĆŃÓĘ][a-złśżźćńóę]+)\s*[-–—]\s*prezes',
    r'([A-ZŁŚŻŹĆŃÓĘ][a-złśżźćńóę]+\s+[A-ZŁŚŻŹĆŃÓĘ][a-złśżźćńóę]+)\s*,\s*prezes',
]


def _extract_ceo_from_text(text: str) -> Optional[str]:
    """Wyciąga nazwisko CEO z kawałka tekstu."""
    for pattern in CEO_TITLE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            # Filtruj zbyt krótkie lub zbyt długie
            words = name.split()
            if 2 <= len(words) <= 4:
                return name
    return None


def find_ceo_wikipedia(company_name: str, session: requests.Session) -> Optional[str]:
    """Szuka prezesa w artykule Wikipedii PL."""
    try:
        # Wikipedia API search
        search_url = "https://pl.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": company_name,
            "srlimit": 3,
            "format": "json",
        }
        resp = session.get(search_url, params=params, timeout=10, headers=HEADERS)
        resp.raise_for_status()
        data = resp.json()

        results = data.get("query", {}).get("search", [])
        if not results:
            return None

        # Weź pierwszy wynik
        page_title = results[0]["title"]

        # Pobierz treść strony
        content_url = "https://pl.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "titles": page_title,
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "format": "json",
            "rvsection": "0",
        }
        resp = session.get(content_url, params=params, timeout=10, headers=HEADERS)
        resp.raise_for_status()
        data = resp.json()

        pages = data.get("query", {}).get("pages", {})
        for page in pages.values():
            content = page.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")
            if content:
                ceo = _extract_ceo_from_text(content)
                if ceo:
                    logger.debug(f"[Wikipedia] CEO dla '{company_name}': {ceo}")
                    return ceo

    except Exception as e:
        logger.debug(f"[Wikipedia] Błąd dla '{company_name}': {e}")

    return None


def find_ceo_duckduckgo(company_name: str, session: requests.Session) -> Optional[str]:
    """Szuka prezesa przez DuckDuckGo instant answer."""
    try:
        query = f"prezes {company_name} CEO"
        url = f"https://api.duckduckgo.com/?q={requests.utils.quote(query)}&format=json&no_redirect=1&no_html=1"
        resp = session.get(url, timeout=10, headers=HEADERS)
        resp.raise_for_status()
        data = resp.json()

        # Sprawdź AbstractText
        abstract = data.get("AbstractText", "")
        if abstract:
            ceo = _extract_ceo_from_text(abstract)
            if ceo:
                return ceo

        # Sprawdź Infobox
        infobox = data.get("Infobox", {})
        if infobox:
            for item in infobox.get("content", []):
                if any(k in item.get("label", "").lower() for k in ["prezes", "ceo", "dyrektor"]):
                    value = item.get("value", "")
                    if value and len(value.split()) >= 2:
                        return value.strip()

    except Exception as e:
        logger.debug(f"[DuckDuckGo] Błąd dla '{company_name}': {e}")

    return None


def find_ceo_google_snippet(company_name: str, session: requests.Session) -> Optional[str]:
    """Szuka prezesa przez Google News RSS snippet."""
    try:
        import feedparser
        query = requests.utils.quote(f'prezes "{company_name}"')
        feed_url = f"https://news.google.com/rss/search?q={query}&hl=pl&gl=PL&ceid=PL:pl"
        feed = feedparser.parse(feed_url)

        for entry in feed.entries[:5]:
            text = entry.get("title", "") + " " + entry.get("summary", "")
            ceo = _extract_ceo_from_text(text)
            if ceo:
                logger.debug(f"[GoogleNews snippet] CEO dla '{company_name}': {ceo}")
                return ceo

    except Exception as e:
        logger.debug(f"[Google snippet] Błąd dla '{company_name}': {e}")

    return None


def find_ceo(company_name: str, known_ceo: Optional[str], session: requests.Session) -> Optional[str]:
    """
    Zwraca CEO firmy.
    Jeśli jest znany - zwraca go od razu.
    Jeśli nie - próbuje znaleźć przez Wikipedia, DuckDuckGo, Google.
    """
    if known_ceo:
        return known_ceo

    logger.info(f"Szukam CEO dla: {company_name}")

    # Wikipedia PL
    ceo = find_ceo_wikipedia(company_name, session)
    if ceo:
        return ceo

    time.sleep(0.5)

    # DuckDuckGo
    ceo = find_ceo_duckduckgo(company_name, session)
    if ceo:
        return ceo

    time.sleep(0.5)

    # Google News snippet
    ceo = find_ceo_google_snippet(company_name, session)
    return ceo
