# Dotační kompas (`dotace-mvp`)

Univerzální AI vyhledávač a evaluátor dotačních výzev v České republice. Aplikace přijme profil žadatele a popis projektového záměru, živě prohledá oficiální české a evropské dotační portály, stáhne texty výzev i připojené PDF přílohy a vyhodnotí oprávněnost projektu.

## Ukázka aplikace
*(Sem přetáhni myší screenshot aplikace a tento řádek smaž)*

## Co aplikace umí
* **Živé vyhledávání bez zastaralé databáze:** Dynamicky cílí na 25+ oficiálních dotačních portálů (fondy EU, NPO, ministerstva, státní fondy) a weby všech 14 krajů pomocí Google Search Groundingu s filtrem k aktuálnímu datu.
* **Čtení primární dokumentace (HTML + PDF):** Přímo stahuje nalezené stránky výzev i připojené PDF přílohy a pravidla pro žadatele.
* **Metodické vyhodnocení a anti-halucinační kontrola:** Kontroluje oprávněnost pro 13 typů subjektů (obce, DSO, kraje, školy, MSP, velké podniky, OSVČ, spolky, domácnosti, SVJ, zemědělci, výzkumné organizace), územní soulad (kraje a regiony NUTS 2), termíny uzávěrek i rozpory mezi profilem a záměrem. Ke každému vyhodnocení dokládá přímou citaci z dokumentace.
* **Webový dashboard i export reportů:** Rozhraní ve Streamlitu nabízí 3 rychlé šablony, filtry aktivních a nově objevených výzev, lokální SQLite cache a export manažerského reportu do Markdownu (`output/report.md`) a JSONu (`output/report.json`).

## Jak funguje zpracování (3kroková pipeline)
1. **Živé vyhledávání (`src/online_search.py`):** Výběr relevantních portálů podle typu žadatele, záměru a kraje + vyhledání aktuálně otevřených a plánovaných výzev s ověřením funkčnosti URL.
2. **Stažení podkladů a cache (`src/web_fetcher.py`, `src/db.py`):** Kontrola lokální SQLite cache, vyčištění HTML a extrakce textu až ze 3 PDF příloh u každé výzvy.
3. **AI evaluace (`src/evaluator.py`):** Strukturované vyhodnocení pomocí modelu Gemini (`gemini-3.6-flash`) s pevně daným Pydantic schématem.

## Technologie
* **Jazyk:** Python 3.12+
* **AI a vyhledávání:** `google-genai` (`gemini-3.6-flash`, Google Search Grounding, Structured Outputs)
* **Data a scraping:** `pydantic`, `requests`, `beautifulsoup4`, `pypdf`, `sqlite3`
* **Rozhraní a testy:** `streamlit`, `pytest`

## Lokální spuštění
Aplikace pro provoz vyžaduje vlastní **Google Gemini API klíč** (není součástí repozitáře).

1. Naklonuj repozitář a vytvoř virtuální prostředí:
   ```bash
   git clone [https://github.com/David-Stanek/dotace-mvp.git](https://github.com/David-Stanek/dotace-mvp.git)
   cd dotace-mvp
   python -m venv .venv
