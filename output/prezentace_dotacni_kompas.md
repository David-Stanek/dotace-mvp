---
marp: true
theme: default
paginate: true
size: 16:9
title: "Dotační kompas – Univerzální AI vyhledávač a evaluátor dotačních výzev v ČR"
author: "Dotační kompas MVP"
---

# Dotační kompas
### Univerzální AI vyhledávač a evaluátor dotačních výzev v ČR

**Od projektového záměru k ověřeným dotačním příležitostem během několika sekund.**

- Živé vyhledávání otevřených a plánovaných výzev (EU fondy, NPO, národní a krajské programy)
- Hloubková analýza textu výzev a připojených PDF dokumentů
- Automatické vyhodnocení oprávněnosti žadatele, územního souladu a rizik

---

## 1. Problém: Roztříštěnost dotačního prostředí v ČR

Zorientovat se v českých a evropských dotacích je pro žadatele extrémně časově i odborně náročné:

- **Desítky roztříštěných portálů:** *DotaceEU, IROP, OP TAK, OP ŽP, SFŽP, NZÚ, MMR, SFPI, SZIF, OP JAK, TAČR, krajské portály a MAS.*
- **Složitá dokumentace:** Podmínky oprávněnosti jsou často skryté ve stovkách stran PDF příloh, příruček pro žadatele a specifických pravidel.
- **Riziko přehlédnutí detailů:** Omezení podle velikosti obce, regionu soudržnosti (NUTS 2), právní formy nebo požadované stavební připravenosti.
- **Vysoké náklady na vstupní screening:** Manuální rešerše zabere dotačním poradcům i samotným žadatelům hodiny až dny práce.

---

## 2. Řešení: Dotační kompas (Hodnota produktu)

Univerzální poradenská aplikace, která automatizuje dotační screening od vyhledání až po detailní verdikt:

1. **Živé vyhledávání v reálném čase (Live Web Search)**
   - Nespoléhá na statickou, zastarávající databázi – aktivně prohledává oficiální české dotační portály k aktuálnímu datu.
2. **Hloubková analýza primárních zdrojů (HTML + PDF)**
   - Stahuje obsah cílových stránek i připojených PDF dokumentů výzev a ověřuje skutečné podmínky.
3. **Jasný verdikt a strukturovaný výstup**
   - Každá výzva získá skóre shody (**0–100 %**), stav oprávněnosti (**SPLŇUJE** / **MOŽNÁ S PODMÍNKOU** / **NESPLŇUJE**), přehled financování, povinných příloh a konkrétních rizik.

---

## 3. Pro koho je řešení určeno (13 typů subjektů)

Dotační kompas pokrývá celé spektrum žadatelů v České republice:

| Veřejný sektor a akademie | Podnikatelský sektor | Občanský a bytový sektor |
| :--- | :--- | :--- |
| **Obec nebo město** *(vč. počtu obyv., ORP, MAS)* | **Malý a střední podnik (MSP)** | **Nezisková organizace (NNO), spolek, církev** |
| **Dobrovolný svazek obcí (DSO)** | **Velký podnik** | **SVJ nebo bytové družstvo** |
| **Kraj** | **OSVČ nebo živnostník** | **Fyzická osoba nebo domácnost** |
| **Škola nebo příspěvková organizace** | **Zemědělský podnikatel** | **Režim „Neurčeno“** *(AI odvodí subjekt ze záměru)* |
| **Vysoká škola / výzkumná organizace** | | |

---

## 4. Jak aplikace funguje (3kroková AI & Web Pipeline)

```text
[Profil žadatele + Záměr]
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ KROK 1: Dynamický Online Search (src/online_search.py)   │
│ • Výběr z 25+ oficiálních dotačních domén dle profilu    │
│ • Gemini + Google Search Grounding (s dnešním datem)     │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ KROK 2: Web & PDF Fetcher (src/web_fetcher.py)           │
│ • Stažení HTML stránky výzvy + extrakce textu z PDF      │
│ • Čištění textu a ověření dostupnosti primárního zdroje  │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ KROK 3: Striktní AI Evaluátor (src/evaluator.py)         │
│ • Model gemini-3.6-flash + Pydantic Structured Output    │
│ • Kontrola právní formy, NUTS 2, alokace, příloh a rizik │
└──────────────────────────────────────────────────────────┘
```


---

## 5. Chytrá logika vyhodnocení a hlídání rizik

Evaluátor neuvažuje jen klíčová slova, ale aplikuje přísná metodická pravidla:

- **Územní a regionální soulad (Kraje & NUTS 2):**
  - Automatické mapování všech 14 krajů ČR na regiony soudržnosti **NUTS 2** (např. vyloučení Prahy u mimopražských fondů EU nebo podpora uhelných regionů v OP ST).
  - Podpora celostátního režimu *Celá ČR (bez omezení kraje)* s výpisem územních výjimek.
- **Pravidla přednosti a detekce rozporů:**
  - Zvolený `typ_subjektu` slouží jako hlavní filtr. Pokud text záměru odporuje zvolenému subjektu (např. vybrána *Obec*, ale záměr popisuje *s.r.o.*), systém zobrazí **varování o rozporu**.
- **Důkaz místo slibů (Anti-halucinační mechanismy):**
  - Každé hodnocení obsahuje **doslovnou citaci z textu výzvy** a příznak, zda byl zdroj ověřen přímým stažením (`zdroj_overen_primym_stazenim`).

---

## 6. Uživatelské rozhraní a výstupy (`src/app.py` & `src/main.py`)

Moderní webové rozhraní ve **Streamlitu** navržené pro okamžité použití:

- **Rychlé šablony záměrů na 1 kliknutí:**
  - *Obec: rekonstrukce MŠ* | *Firma (MSP): pořízení FVE a strojů* | *Spolek: komunitní a sportovní akce*
- **Kontextový formulář:**
  - Dynamické zobrazení polí *Počet obyvatel*, *ORP* a *MAS* pouze pro obce a svazky obcí; velikost podniku pro firmy.
- **Vizuální odznaky a chytré řazení:**
  - Štítky **`NOVÁ VÝZVA`** (díky porovnání s lokální SQLite databází), upozornění na **blížící se uzávěrku**, filtrování otevřených/plánovaných výzev.
- **Okamžitý export:**
  - Stažení přehledného manažerského reportu v **Markdownu (`report.md`)** nebo strukturovaných dat v **JSONu (`report.json`)**.

---

## 7. Technická architektura a technologický stack

Projekt je postaven na moderním, typově bezpečném a snadno rozšiřitelném Python stacku:

- **Jazyk a modely:** Python 3.12+, **Pydantic v2** (`ZadatelProfil`, `NalezenyKandidat`, `VyhodnoceniVyzvy`).
- **AI & Grounding vrstva:** Nové SDK **`google-genai`**, model **`gemini-3.6-flash`**, nativní `GoogleSearch` grounding + `response_schema` (Structured Outputs).
- **Web & PDF Scraping:** `requests`, `BeautifulSoup4` (čištění DOMu), `pypdf` (extrakce textu z dotačních PDF dokumentů).
- **Perzistence a historie (`src/db.py`):** Lokální **SQLite** databáze (`data/dotace_cache.db`) pro ukládání vyhodnocených URL a detekci nově vyhlášených výzev mezi běhy.
- **Frontend & Testování:** **Streamlit** (vlastní CSS design *Dotační kompas*) + sada automatizovaných testů v **`pytest`** (`tests/`).

---

## 8. Ukázka reálného výstupu (Case Study)

**Zadání:** *Obec nebo město | Jihočeský kraj (NUTS 2: Jihozápad) | 10 000 obyvatel | Záměr: Revitalizace brownfieldu*

| Výzva | Program | Stav & Uzávěrka | Alokace | Verdikt | Klíčové zjištění evaluátoru |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **73. výzva IROP – Veřejná prostranství – SC 5.1 (CLLD)** `[NOVÁ VÝZVA]` | IROP 2021–2027 | **Vyhlášená** *(do 31. 12. 2027)* | **796,8 mil. Kč** | **MOŽNÁ S PODMÍNKOU** | Věcně i územně odpovídá. Podmínkou je soulad se strategií místní MAS (CLLD) a stavební povolení. |
| **Podpora regenerace brownfieldů pro nepodnikatelské využití** | MMR ČR / SFPI | **Uzavřená** *(31. 5. 2019)* | 350,0 mil. Kč *(až 60 %)* | **NESPLŇUJE** | Obec s 10 000 obyv. by věcně splňovala podmínky, ale výzva je již po lhůtě příjmu žádostí. |

---

## 9. Přínosy a možnosti dalšího rozvoje (Roadmapa)

### Hlavní přínosy MVP
- **Úspora až 90 % času** při úvodním dotačním screeningu pro obce, firmy i dotační poradce.
- **Transparentnost a spolehlivost** – přímé odkazy na oficiální výzvy, citace z dokumentace a seznam povinných příloh.
- **Univerzálnost** – jedno rozhraní pro 13 typů subjektů a 25+ českých dotačních portálů.

### Roadmapa dalšího rozvoje
1. **Automatický hlídač výzev (Monitoring & Notifikace):** Pravidelné spouštění profilů na pozadí a e-mailové upozornění při vyhlášení nové vhodné výzvy.
2. **Napojení na ARES a veřejné rejstříky:** Automatické předvyplnění profilu žadatele (právní forma, kraj, velikost) pouze zadáním IČO.
3. **AI Asistent pro přípravu žádosti:** Generování osnovy projektového záměru, kontrolního checklistu příloh a harmonogramu přípravy projektu.
