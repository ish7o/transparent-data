"""
Słowa kluczowe do wyszukiwania newsów - PL + EN.
Pogrupowane tematycznie.
"""

KEYWORDS = {
    "korupcja": [
        "korupcja", "łapówka", "łapówkarstwo", "przekupstwo", "przekręt",
        "malwersacja", "defraudacja", "nepotyzm", "przetarg korupcja",
        "corruption", "bribery", "kickback", "fraud", "embezzlement",
    ],
    "rosja": [
        "Rosja", "rosyjski", "powiązania z Rosją", "sankcje Rosja",
        "Russia", "Russian", "sanctions Russia", "ties to Russia",
        "Kreml", "Kremlin", "FSB", "oligarcha", "oligarch",
        "omijanie sankcji", "sanctions evasion",
    ],
    "pranie_pieniedzy": [
        "pranie pieniędzy", "money laundering", "czarne pieniądze",
        "nielegalne przelewy", "finansowanie terroryzmu", "GIIF",
        "podejrzane transakcje",
    ],
    "unikanie_podatkow": [
        "unikanie podatków", "optymalizacja podatkowa", "rajy podatkowe",
        "tax evasion", "tax avoidance", "tax haven", "offshore",
        "karuzela VAT", "VAT fraud",
    ],
    "konflikt_interesow": [
        "konflikt interesów", "spółka skarbu państwa afera",
        "polityczne powiązania", "lobbing", "revolving door",
        "conflict of interest", "lobbying",
    ],
    "chinskie_powiazania": [
        "Chiny powiązania", "chiński kapitał", "China ties",
        "Huawei", "szpiegostwo przemysłowe", "industrial espionage",
    ],
}

# Płaskie listy do wyszukiwania
ALL_KEYWORDS_PL = [
    "korupcja", "afera", "przekręt", "łapówka", "Rosja", "sankcje",
    "pranie pieniędzy", "śledztwo", "CBA", "ABW", "prokuratura",
    "zarzuty", "aresztowany", "zatrzymany", "malwersacja",
]

ALL_KEYWORDS_EN = [
    "corruption", "scandal", "fraud", "bribery", "Russia",
    "sanctions", "money laundering", "investigation", "arrested",
    "charged", "embezzlement",
]

# Domyślne zapytanie dla Google News (OR query)
def build_query(company_name: str, use_keywords: bool = True) -> str:
    if use_keywords:
        kw = " OR ".join([f'"{k}"' for k in ALL_KEYWORDS_PL[:6]])
        return f'"{company_name}" ({kw})'
    return f'"{company_name}"'


def build_ceo_query(ceo_name: str, company_name: str) -> str:
    kw = " OR ".join([f'"{k}"' for k in ALL_KEYWORDS_PL[:5]])
    return f'"{ceo_name}" ("{company_name}") ({kw})'
