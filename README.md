# 🔍 Polish Companies News Scraper

Scraper newsów o największych polskich firmach — szuka artykułów powiązanych z korupcją, powiązaniami z Rosją, aferami, praniem pieniędzy i innymi słowami kluczowymi. Automatycznie wykrywa prezesów firm i oblicza **safety score** dla każdej firmy.

## 📋 Instalacja

```bash
pip install -r requirements.txt
```

## 🚀 Użycie

```bash
# Wszystkie firmy z listy (~100 firm) — scraping + automatyczny scoring
python main.py

# Test na 5 firmach
python main.py --limit 5

# Tylko jedna firma
python main.py --company "PKN Orlen"

# Wznów po przerwie
python main.py --resume
```

## 🎯 Safety Score — osobny skrypt

```bash
# Oblicz score dla istniejącego pliku wyników
python scorer.py --input results/news_results.json

# Pokaż szczegóły jednej firmy
python scorer.py --input results/news_results.json --company "PKN Orlen"

# Zapisz wyniki score do oddzielnego pliku
python scorer.py --input results/news_results.json --output results/scores.json

# Wzbogać plik wejściowy o pole 'safety' (in-place)
python scorer.py --input results/news_results.json --save-enriched
```

## 📊 Safety Score — jak działa?

Każda firma dostaje score od **0 do 100** (im wyższy, tym bezpieczniejsza).

**Formuła:** `score = max(0, 100 − Σ(waga × mnożnik_czasu))`

### Wagi kategorii ryzyka

| Kategoria              | Waga | Przykłady słów kluczowych               |
|------------------------|------|-----------------------------------------|
| Powiązania z Rosją     | 5    | Rosja, FSB, oligarcha, sankcje          |
| Korupcja               | 4    | korupcja, łapówka, bribery, fraud       |
| Pranie pieniędzy       | 4    | pranie pieniędzy, money laundering      |
| Unikanie podatków      | 3    | karuzela VAT, tax haven, offshore       |
| Powiązania z Chinami   | 3    | Huawei, szpiegostwo przemysłowe         |
| Śledztwo/zarzuty       | 2    | CBA, ABW, prokuratura, zarzuty          |
| Konflikt interesów     | 2    | lobbying, revolving door                |
| Skandal/afera          | 1    | afera, skandal                          |

### Mnożnik czasu (time decay)

| Wiek artykułu   | Mnożnik |
|-----------------|---------|
| < 3 miesiące    | 1.00    |
| 3–6 miesięcy    | 0.90    |
| 6–12 miesięcy   | 0.75    |
| 1–2 lata        | 0.50    |
| 2–5 lat         | 0.20    |
| > 5 lat         | 0.05    |
| brak daty       | 0.30    |

### Progi ryzyka

| Score   | Poziom                |
|---------|-----------------------|
| 80–100  | 🟢 LOW RISK           |
| 60–79   | 🟡 MODERATE           |
| 40–59   | 🟠 ELEVATED           |
| 20–39   | 🔴 HIGH RISK          |
| 0–19    | 🔴 CRITICAL           |

## 📁 Struktura plików

```
scraper/
├── main.py           # Główny orchestrator — scraping + scoring
├── scorer.py         # ✨ Silnik scoringu (nowy)
├── companies.py      # Lista ~100 polskich firm z CEO
├── keywords.py       # Słowa kluczowe (PL + EN)
├── ceo_finder.py     # Automatyczne wyszukiwanie prezesów
├── news_scraper.py   # Scraping z Google News, Bing News, DDG
├── connections.py    # Graf połączeń między firmami
├── requirements.txt
└── results/
    ├── news_results.json   # Główny plik wynikowy (zawiera pole 'safety')
    ├── scores.json         # Opcjonalny dedykowany plik scoringu
    ├── connections.json    # Graf połączeń
    ├── progress.json       # Postęp scrapingu
    └── scraper.log
```

## 📊 Format wyników — pole `safety`

Po scraping każda firma w `news_results.json` zawiera pole `safety`:

```json
{
  "PKN Orlen": {
    "company": "PKN Orlen",
    "ceo": "Ireneusz Fąfara",
    "safety": {
      "score": 62,
      "risk_label": "moderate",
      "risk_total": 9.5,
      "risk_articles_count": 12,
      "top_categories": ["corruption", "investigation"],
      "category_hits": {
        "corruption": 7,
        "investigation": 5
      },
      "risk_articles": [
        {
          "title": "Korupcja w PKN Orlen...",
          "url": "https://...",
          "published_at": "2024-01-10T08:00:00Z",
          "category": "corruption",
          "category_label": "Corruption",
          "risk_score": 3.75,
          "time_multiplier": 0.75
        }
      ]
    }
  }
}
```

Scraper newsów o największych polskich firmach — szuka artykułów powiązanych z korupcją, powiązaniami z Rosją, aferami, praniem pieniędzy i innymi słowami kluczowymi. Automatycznie wykrywa prezesów firm.

## 📋 Instalacja

```bash
pip install -r requirements.txt
```

## 🚀 Użycie

```bash
# Wszystkie firmy z listy (~100 firm)
python main.py

# Test na 5 firmach
python main.py --limit 5

# Tylko jedna firma
python main.py --company "PKN Orlen"

# Własny plik wyjściowy
python main.py --output moje_wyniki.json

# Wznów po przerwie (nie zaczyna od nowa)
python main.py --resume

# Szybszy scraping (mniejsza przerwa między firmami)
python main.py --delay 1.0
```

## 📁 Struktura plików

```
scraper/
├── main.py           # Główny orchestrator, CLI
├── companies.py      # Lista ~100 polskich firm z CEO
├── keywords.py       # Słowa kluczowe (PL + EN)
├── ceo_finder.py     # Automatyczne wyszukiwanie prezesów
├── news_scraper.py   # Scraping z Google News, Bing News, DDG
├── requirements.txt
└── results/
    ├── news_results.json   # Główny plik wynikowy
    ├── progress.json       # Postęp (do wznawiania)
    └── scraper.log         # Logi
```

## 📊 Format wyników (JSON)

```json
{
  "meta": {
    "started_at": "2024-01-15T10:00:00Z",
    "finished_at": "2024-01-15T12:30:00Z",
    "total_companies": 100,
    "keywords_used": ["korupcja", "afera", "Rosja", ...]
  },
  "summary": {
    "total_companies_scraped": 100,
    "total_articles_found": 3420,
    "companies_with_news": 87,
    "top_20_by_article_count": [...]
  },
  "companies": {
    "PKN Orlen": {
      "company": "PKN Orlen",
      "ceo": "Ireneusz Fąfara",
      "sector": "energia/paliwa",
      "ticker": "PKN",
      "company_news": [
        {
          "id": "abc123def456",
          "title": "Orlen - zarzuty korupcyjne",
          "url": "https://...",
          "summary": "...",
          "published_at": "2024-01-10T08:00:00Z",
          "source": "google_news",
          "matched_keywords": ["korupcja", "zarzuty"]
        }
      ],
      "company_news_general": [...],
      "ceo_news": [...],
      "total_articles": 45,
      "scraped_at": "2024-01-15T10:05:00Z"
    }
  }
}
```

## 🔑 Słowa kluczowe

| Kategoria | Przykłady |
|-----------|-----------|
| Korupcja | korupcja, łapówka, przekręt, malwersacja, bribery |
| Rosja | Rosja, sankcje, oligarcha, powiązania z Rosją, Kremlin |
| Afery | afera, skandal, CBA, ABW, prokuratura, zarzuty |
| Pranie pieniędzy | pranie pieniędzy, money laundering, GIIF |
| Podatki | karuzela VAT, rajy podatkowe, tax evasion |

## ⚙️ Źródła newsów

1. **Google News RSS** - główne źródło, język PL
2. **Bing News RSS** - dodatkowe źródło
3. **DuckDuckGo News** - uzupełnienie

## 🤖 Automatyczne wykrywanie CEO

Jeśli CEO nie jest znany, scraper szuka go przez:
1. Wikipedia PL (API)
2. DuckDuckGo instant answers
3. Google News snippety

## ⚠️ Uwagi

- Scraping ~100 firm zajmuje ~45-90 minut (ze względu na rate limiting)
- Checkpoint co każdą firmę - bezpieczne przerywanie i wznawianie
- Google News czasem blokuje po wielu zapytaniach — dodaj proxy jeśli potrzeba
