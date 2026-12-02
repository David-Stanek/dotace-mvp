# Dotační kompas (dotace-mvp) – Kompletní přehled projektu a architektury

> **Účel tohoto dokumentu:** Tento soubor slouží jako kompletní znalostní báze (kontextový přehled) o projektu **Dotační kompas (`dotace-mvp`)**. Je strukturován tak, aby z něj jakýkoliv AI nástroj (NotebookLM, ChatGPT, Claude, prezentátory, generátory dokumentace či diagramů) dokázal okamžitě pochopit účel projektu, jeho byznysovou hodnotu, technickou architekturu, datové toky i jednotlivé zdrojové moduly.

---

## 1. O čem projekt je (Executive Summary)

**Dotační kompas** je univerzální poradenská AI aplikace v jazyce Python, která automatizuje vyhledávání a odborné vyhodnocování (screening) dotačních příležitostí v České republice.

Uživatel zadá **profil žadatele** (typ subjektu/právní formu, kraj/lokalitu, velikost obce či podniku, orientační rozpočet) a **popis svého projektového záměru** (např. *rekonstrukce mateřské školy*, *pořízení fotovoltaiky a CNC strojů pro firmu*, *revitalizace brownfieldu* nebo *komunitní sportovní akce*).

Aplikace následně v reálném čase:
1. **Živě prohledá oficiální české a evropské dotační portály** pomocí AI napojené na živé vyhledávání Google Search Grounding (nepoužívá zastaralou statickou databázi).
2. **Přímo stáhne a přečte nalezené webové stránky výzev i připojené PDF dokumenty** (texty výzev, pravidla a příručky pro žadatele).
3. **Metodicky vyhodnotí oprávněnost žadatele** pomocí velkého jazykového modelu (`gemini-3.6-flash`) se striktním datovým schématem. Zkontroluje právní formu, věcný soulad záměru, územní omezení (kraje a regiony soudržnosti NUTS 2), termín uzávěrky, finanční alokaci, míru podpory, požadovanou připravenost projektu, povinné přílohy i rizika.

---

## 2. Jaký problém projekt řeší

Dotační prostředí v ČR je extrémně fragmentované a nepřehledné:
- **Roztříštěnost zdrojů:** Existují desítky oddělených portálů (fondy EU, Národní plán obnovy, ministerstva, státní fondy, 14 krajských portálů, místní akční skupiny MAS).
- **Složitost dokumentace:** Klíčové podmínky (kdo přesně může žádat, jaké území je vyloučeno, jaká je maximální velikost obce či nutná stavební připravenost) jsou skryté v dlouhých PDF přílohách.
- **Zastarávání informací a AI halucinace:** Běžné AI chaty bez živého vyhledávání a bez čtení PDF dokumentace často doporučují dávno uzavřené výzvy z minulých let nebo si vymýšlejí podmínky.
- **Časová náročnost:** Manuální rešerše jednoho záměru zabere dotačnímu poradci, starostovi obce nebo majiteli firmy hodiny práce. Dotační kompas tento proces zkracuje na desítky sekund.

---

## 3. Pro koho je aplikace určena (13 typů subjektů)

Systém je navržen jako **univerzální** a pokrývá všechny hlavní kategorie žadatelů v ČR:

| Kód v systému | Čitelný název v UI | Specifické parametry a kontext |
| :--- | :--- | :--- |
| `neurceno` | **Neurčeno (odvodit z textu)** | AI sama odvodí nejpravděpodobnější typ žadatele přímo z popisu projektového záměru. |
| `obec` | **Obec nebo město** | Zpřístupní pole: *Počet obyvatel*, *ORP* (Obec s rozšířenou působností) a *MAS* (Místní akční skupina). |
| `dobrovolny_svazek_obci` | **Dobrovolný svazek obcí (DSO)** | Zpřístupní pole: *Počet obyvatel*, *ORP* a *MAS*. |
| `kraj` | **Kraj** | Krajská samospráva. |
| `skola_prispevkova` | **Škola nebo příspěvková organizace** | Mateřské, základní, střední školy a veřejné příspěvkové organizace. |
| `MSP` | **Malý a střední podnik (MSP)** | Zpřístupní volbu velikosti podniku (*Mikro do 10 zam.*, *Malý do 50 zam.*, *Střední do 250 zam.*). |
| `velky_podnik` | **Velký podnik** | Podniky nad 250 zaměstnanců. |
| `OSVC` | **OSVČ nebo živnostník** | Fyzické osoby podnikající. |
| `NNO` | **Nezisková organizace, spolek nebo církev** | Spolky, nadace, ústavy, obecně prospěšné společnosti, církevní organizace. |
| `fyzicka_osoba` | **Fyzická osoba nebo domácnost** | Občané, majitelé rodinných domů (např. Nová zelená úsporám). |
| `SVJ_bytove_druzstvo` | **SVJ nebo bytové družstvo** | Společenství vlastníků jednotek a bytová družstva. |
| `zemedelec` | **Zemědělský podnikatel** | Farmáři, zemědělské, lesnické a rybářské subjekty. |
| `vyzkumna_organizace` | **Vysoká škola nebo výzkumná organizace** | Univerzity, výzkumné ústavy a akademické instituce. |


---

## 4. Jak aplikace funguje (3kroková AI & Web Pipeline)

Jádrem systému je třífázová pipeline, která kombinuje živé vyhledávání, web/PDF scraping a strukturovanou LLM evaluaci:

```text
[Vstup: Profil žadatele + Popis projektového záměru]
                         │
                         ▼
┌────────────────────────────────────────────────────────────────────┐
│ KROK 1: Dynamické živé vyhledávání (src/online_search.py)          │
│ • Dynamický výběr cílových domén (25+ portálů + krajský web)       │
│ • Volání modelu gemini-3.6-flash s nástrojem GoogleSearch()        │
│ • Vložení aktuálního dnešního data (filtr na otevřené/plánované)   │
│ • Extrakce reálných URL z grounding_chunks a kontrola HTTP 200     │
└────────────────────────────────────────────────────────────────────┘
                         │
                         ▼  (Seznam objektů NalezenyKandidat)
┌────────────────────────────────────────────────────────────────────┐
│ KROK 2: Kontrola SQLite Cache & Web/PDF Fetcher                    │
│         (src/db.py + src/web_fetcher.py)                           │
│ • Kontrola, zda URL již není vyhodnocena v SQLite databázi         │
│ • Pokud ne (nebo je zapnut force-refresh):                         │
│   - Stažení HTML stránky výzvy a vyčištění DOMu (BeautifulSoup4)   │
│   - Vyhledání odkazů na PDF přílohy/pravidla (max. 3 PDF na výzvu) │
│   - Stažení PDF souborů a extrakce textu přes knihovnu pypdf       │
└────────────────────────────────────────────────────────────────────┘
                         │
                         ▼  (Plný text stránky + texty PDF příloh)
┌────────────────────────────────────────────────────────────────────┐
│ KROK 3: Striktní AI Evaluátor (src/evaluator.py)                   │
│ • Volání gemini-3.6-flash se Structured Output (VyhodnoceniVyzvy)  │
│ • Kontrola oprávněnosti subjektu, věcného souladu a NUTS 2 / kraje │
│ • Detekce rozporu mezi zvoleným subjektem a textem záměru          │
│ • Extrakce alokace, míry podpory, uzávěrky, příloh, rizik a citace │
│ • Uložení výsledku do SQLite cache a označení nových výzev         │
└────────────────────────────────────────────────────────────────────┘
                         │
                         ▼
[Výstup: Webové UI (Streamlit) + output/report.md + output/report.json]
```

---

## 5. Struktura projektu a popis jednotlivých částí

Projekt je rozdělen do logických adresářů a modulů:

```text
dotace-mvp/
├── SPEC.md                          # Technická a produktová specifikace projektu
├── PROJECT_OVERVIEW.md              # Kompletní přehled projektu pro AI nástroje
├── .env                             # Konfigurace prostředí (GEMINI_API_KEY)
├── src/                             # Hlavní zdrojové kódy aplikace
│   ├── models.py                    # Pydantic datové modely a číselníky subjektů
│   ├── online_search.py             # Krok 1: Katalog portálů a Google Search Grounding
│   ├── web_fetcher.py               # Krok 2: Stahování HTML stránek a extrakce textu z PDF
│   ├── evaluator.py                 # Krok 3: AI evaluace výzev a kontrola rozporů
│   ├── db.py                        # SQLite databázová vrstva (cache a historie výzev)
│   ├── main.py                      # CLI rozhraní, řazení výsledků a generátor reportů
│   ├── app.py                       # Webové uživatelské rozhraní ve Streamlitu (Dotační kompas)
│   └── generate_presentation.py     # Skript pro generování PPTX prezentace o projektu
├── data/                            # Vstupní data a lokální databáze
│   ├── profil.json                  # Výchozí JSON profil žadatele
│   ├── vyzvy/profil.json            # Záložní profil žadatele
│   └── dotace_cache.db              # Lokální SQLite databáze vyhodnocených výzev
├── output/                          # Výstupní artefakty a reporty
│   ├── report.json                  # Strukturovaný JSON výstup posledního běhu
│   ├── report.md                    # Přehledný manažerský report v Markdownu
│   ├── prezentace_dotacni_kompas.md # Prezentace projektu ve formátu Marp Markdown
│   └── prezentace_dotacni_kompas.pptx # Vygenerovaná PowerPoint prezentace (16:9)
├── logs/                            # Aplikační logy
│   └── run.log                      # Detailní záznam průběhu vyhledávání a evaluace
└── tests/                           # Automatizované jednotkové a integrační testy (pytest)
    ├── test_models.py               # Testy Pydantic modelů a číselníků
    ├── test_online_search.py        # Testy výběru domén a vyhledávací logiky
    ├── test_web_fetcher.py          # Testy čištění HTML, kontroly URL a čtení PDF
    ├── test_evaluator.py            # Testy evaluátoru a detekce rozporu subjektu/záměru
    ├── test_db.py                   # Testy SQLite cache a detekce známých URL
    ├── test_main.py                 # Testy CLI, řazení, detekce starých výzev a reportů
    └── test_app.py                  # Testy UI pomocných funkcí, filtrů a metrik
```

---

## 6. Detailní popis hlavních modulů v `src/`

### 6.1 `src/models.py` – Datové modely a číselníky (Pydantic v2)
Definuje datové struktury používané napříč celou aplikací:
1. **`SUBJEKT_LABELS` a `get_subjekt_label()`**: Mapování interních kódů 13 typů subjektů na čisté české názvy zobrazované v UI.
2. **`ZadatelProfil`**: Vstupní model reprezentující žadatele a jeho projekt:
   - `typ_subjektu` (výchozí `"neurceno"`), `kraj` (14 krajů ČR nebo `"Celá ČR (bez omezení kraje)"`), `nuts2` (region soudržnosti), `pocet_obyvatel`, `zamer_text`, `orientacni_rozpocet_czk`, `orp`, `mas`.
3. **`NalezenyKandidat`**: Mezivýsledek z 1. kroku (vyhledávání):
   - `nazev`, `program`, `url`, `datum_ukonceni`, `alokace_vyzvy`, `strucny_popis_z_vyhledavani`, `seznam_priloh`, `pdf_links`.
4. **`VyhodnoceniVyzvy`**: Finální strukturovaný výstup z 3. kroku (evaluace):
   - `vyzva_nazev`, `program`, `url`
   - `stav_vyzvy`: `"OTEVRENA"` | `"PLANOVANA"` | `"UZAVRENA"` | `"NEJISTE"`
   - `opravnenost`: `"SPLNUJE"` | `"MOZNA_S_PODMINKOU"` | `"NESPLNUJE"`
   - `uzemni_soulad`: `bool` (zda výzva platí pro zadaný kraj / NUTS 2)
   - Finanční a věcné parametry: `datum_ukonceni`, `alokace_vyzvy`, `mira_podpory`, `min_vyse_dotace`, `max_vyse_dotace`, `pripravenost_projektu`
   - Důkazní a poradenské pole: `duvod_shody`, `citace_z_textu_vyzvy`, `seznam_priloh`, `rizika_a_podminky`
   - Systémové příznaky: `is_new` (nově objevená výzva), `blizici_se_termin` (uzávěrka do 30 dnů), `zdroj_overen_primym_stazenim` (`bool`).

### 6.2 `src/online_search.py` – Krok 1: Chytrý výběr portálů a Google Search Grounding
Zajišťuje živé vyhledávání aktuálně otevřených a připravovaných výzev:
- **Katalog 25+ oficiálních dotačních domén (`PORTALS_BY_CATEGORY`)** rozdělený do 10 tematických oblastí:
  - *Obecné a EU fondy / NPO / Transformace:* `dotaceeu.cz`, `irop.gov.cz`, `opzp.cz`, `sfzp.cz`, `npobnova.cz`, `opst.cz`
  - *Podnikání a inovace:* `optak.gov.cz`, `agentura-api.org`, `mpo.gov.cz`, `nrb.cz`, `tacr.cz`, `czechinvest.gov.cz`
  - *Obce a regionální rozvoj:* `mmr.gov.cz`, `sfpi.cz`, `irop.gov.cz`, `dotaceeu.cz`, `sfzp.cz`, `opzp.cz`
  - *Doprava:* `opd.cz`, `sfdi.cz`, `md.gov.cz`
  - *Domácnosti a bydlení:* `novazelenausporam.cz`, `sfzp.cz`, `sfpi.cz`
  - *Zemědělství a venkov:* `szif.gov.cz`, `mze.gov.cz`, `oprybarstvi.cz`
  - *Vzdělávání a výzkum:* `opjak.cz`, `msmt.gov.cz`, `tacr.cz`, `dzs.cz`
  - *Sociální oblast a zdravotnictví:* `esfcr.cz`, `mpsv.cz`, `mzd.gov.cz`
  - *Kultura a sport:* `mk.gov.cz`, `nsa.gov.cz`
  - *Digitalizace a bezpečnost:* `dia.gov.cz`, `mv.gov.cz`
- **Krajské portály (`KRAJ_PORTALS`):** Mapování všech 14 krajů ČR na jejich oficiální krajské weby (např. `kraj-jihocesky.cz`, `jmk.cz`, `msk.cz`).
- **Funkce `select_target_domains(profil)`:** Dynamicky nakombinuje cílové portály podle typu subjektu, klíčových slov v textu záměru a zvoleného kraje (včetně automatického přidání `opst.cz` pro uhelné kraje: Karlovarský, Ústecký, Moravskoslezský).
- **Funkce `search_dotacni_vyzvy(profil)`:** Volá `gemini-3.6-flash` s aktivovaným nástrojem `types.Tool(google_search=types.GoogleSearch())`. Z odpovědi modelu i z `grounding_metadata.grounding_chunks` vytáhne URL adresy a pomocí `select_best_working_url()` ověří, že odkazy skutečně fungují (vrací HTTP status < 400).

### 6.3 `src/web_fetcher.py` – Krok 2: Stahování webu a extrakce PDF dokumentace
Slouží k získání primárního textu výzvy přímo ze zdrojového portálu:
- **`check_url_working(url)`**: Ověřuje přes HTTP HEAD/GET požadavek, zda odkaz reálně existuje a nevrací chybu 404/500.
- **`clean_html(html_content)`**: Odstraní z HTML balast (`<script>`, `<style>`, `<nav>`, `<header>`, `<footer>`, `<aside>`, `<svg>`) a vrátí čistý strukturovaný text (max. 50 000 znaků).
- **`find_pdf_links(html_content, base_url)`**: Automaticky na stránce výzvy vyhledá odkazy na PDF soubory (nebo odkazy obsahující klíčová slova `pdf`, `priloha`, `pravidla`).
- **`extract_pdf_text(pdf_bytes)` & `fetch_page_content(url)`**: Stáhne samotnou HTML stránku (nebo přímé PDF) a navíc stáhne až **3 připojené PDF dokumenty** (každý do 15 000 znaků), přečte jejich obsah přes `pypdf.PdfReader` a spojí je do jednoho kontextového dokumentu pro evaluátor.

### 6.4 `src/evaluator.py` – Krok 3: Metodické vyhodnocení a anti-halucinační pravidla
Obsahuje expertní logiku dotačního auditu:
- **`detect_subject_intent_mismatch(typ_subjektu, zamer_text)`**: Deterministická kontrola v Pythonu, která okamžitě odhalí zjevný rozpor mezi vybraným subjektem a textem záměru (např. v roletce je zvolena *Obec*, ale v textu uživatel píše *„jsme výrobní firma s.r.o.“* nebo *„můj rodinný dům“*). Pokud rozpor nastane, okamžitě zobrazí varování v UI a vloží jej do rizik výzvy.
- **`evaluate_kandidat(profil, kandidat, stazeny_text)`**: Volá model `gemini-3.6-flash` s konfigurací `response_mime_type="application/json"` a `response_schema=VyhodnoceniVyzvy` (nízká teplota `0.1` pro maximální faktickou přesnost).
- **Klíčová metodická pravidla v promptu evaluátoru:**
  1. **Přednost typu subjektu:** Pokud uživatel vybral konkrétní typ subjektu, slouží jako striktní filtr oprávněnosti. Pokud zvolil režim `neurceno`, model nejprve odvodí typ subjektu z textu záměru a na začátku pole `duvod_shody` povinně uvede: *"Vyhodnoceno pro odvozený typ subjektu: [...]"*.
  2. **Regionální a územní soulad (Kraje & NUTS 2):** Kontroluje, zda výzva není omezena na jiné území (např. vyloučení Hl. m. Prahy u mimopražských fondů EU nebo omezení OP Spravedlivá transformace na uhelné kraje) a zda obec splňuje případný limit počtu obyvatel.
  3. **Kontrola data uzávěrky:** Porovnává datum ukončení příjmu žádostí s dnešním datem. Pokud lhůta uplynula, nastaví `stav_vyzvy="UZAVRENA"` a `opravnenost="NESPLNUJE"`.
  4. **Povinná citace:** Model musí do pole `citace_z_textu_vyzvy` vypsat přímou citaci ze staženého textu výzvy nebo PDF přílohy, která jeho rozhodnutí dokládá.

### 6.5 `src/db.py` – Lokální SQLite databáze a cache historie
Zajišťuje perzistenci v souboru `data/dotace_cache.db` (tabulka `evaluations` s primárním klíčem `url`):
- **Šetří čas a API náklady:** Již vyhodnocené URL adresy si pamatuje a při opakovaném dotazu je načte z lokální cache (pokud uživatel nezapne volbu *Vynutit načtení bez SQLite cache* / `--force-refresh`).
- **Detekce nových výzev:** Funkce `is_known_url()` a `has_previous_evaluations()` umožňují porovnat aktuální běh s předchozími běhy v databázi a označit nově se objevující dotační příležitosti štítkem **`NOVÁ VÝZVA`**.

### 6.6 `src/main.py` – CLI orchestrátor, řazení a generátor reportů
Zajišťuje běh aplikace z příkazové řádky a sdílenou business logiku pro řazení a export:
- **`is_deadline_near(datum_ukonceni_str, days_threshold=30)`**: Rozpozná české (`31. 12. 2026`) i ISO (`2026-12-31`) formáty dat a pokud do uzávěrky zbývá 0 až 30 dní, nastaví příznak `blizici_se_termin = True`.
- **`is_old_call()` & `should_mark_as_new()`**: Inteligentní filtr, který pomocí regulárních výrazů kontroluje roky v názvu výzvy, URL a datu ukončení (přičemž ignoruje označení víceletých období EU jako `2021-2027`), aby štítek `NOVÁ VÝZVA` nikdy nedostala stará či uzavřená výzva.
- **`sort_results(results)`**: Řadí vyhodnocené výzvy čistě podle věcné relevance:
  1. Stav výzvy (`OTEVRENA` -> `PLANOVANA` -> `NEJISTE` -> `UZAVRENA`)
  2. Oprávněnost (`SPLNUJE` -> `MOZNA_S_PODMINKOU` -> `NESPLNUJE`)
  3. Územní soulad (`True` před `False`)
  4. Abecedně podle názvu výzvy
- **`generate_markdown_report()`**: Generuje kompletní manažerský přehled do `output/report.md` (souhrnná tabulka + detailní rozpad všech výzev) a ukládá strukturovaná data do `output/report.json`.

### 6.7 `src/app.py` – Webové uživatelské rozhraní (Streamlit)
Moderní webová aplikace s brandingem **Dotační kompas** a vlastním profesionálním CSS designem (inspirovaným čistým poradenstvím ve stylu Enovation / IROP):
- **Levý postranní panel (Sidebar):**
  - Výběr *Typu subjektu* s dynamickým kontextovým zobrazením: pro obce a DSO zobrazí *Počet obyvatel*, *ORP* a *MAS*; pro firmy zobrazí *Velikost podniku*.
  - Výběr *Kraje sídla nebo realizace* s automatickým dopočtem a zobrazením regionu soudržnosti **NUTS 2** (`KRAJE_NUTS2_MAP`).
  - Zadání *Orientačního rozpočtu (v mil. Kč)* a přepínač pro vynucení obnovy bez SQLite cache.
- **Hlavní sekce – Zadání záměru a rychlé šablony:**
  - Textové pole pro popis projektového záměru s okamžitou kontrolou rozporu subjektu a záměru.
  - **3 tlačítka rychlých šablon na jedno kliknutí (`QUICK_TEMPLATES`)**, která automaticky předvyplní profil i vzorový záměr:
    1. *Obec: rekonstrukce MŠ* (Jihočeský kraj, 2 800 obyv., 18 mil. Kč)
    2. *Firma (MSP): pořízení FVE a strojů* (Jihomoravský kraj, malý podnik, 12 mil. Kč)
    3. *Spolek: komunitní a sportovní akce* (Středočeský kraj, NNO, 2,5 mil. Kč)
- **Zobrazení výsledků (Dashboard):**
  - Automatické odfiltrování historicky uzavřených výzev (`filter_active_calls`), aby uživatel viděl pouze aktuálně využitelné příležitosti.
  - **4 souhrnné metrické karty:** *Aktivní výzvy*, *Vyhlášené (otevřené)*, *Připravované*, *Vhodné pro záměr*.
  - **Interaktivní filtrační lišta:** Přepínání mezi *Všechny (vyhlášené i připravované)* / *Vyhlášené* / *Připravované*, checkbox *Zobrazit pouze vhodné pro záměr*, checkbox *Pouze nové nebo končící výzvy* a tlačítko **Stáhnout report (.md)**.
  - **Karty dotačních titulů:** Každá výzva je vykreslena jako přehledná obdélníková karta s barevným odznakem oprávněnosti (`Splňuje` = zelená, `Možná s podmínkou` = oranžová, `Nesplňuje` = červená), indikátorem stavu, termínem uzávěrky a mírou podpory. Po rozkliknutí expanderu se zobrazí přehledný vertikální rozpad všech 5 sekcí detailu výzvy včetně doslovné citace z dokumentace a přímého prokliku na oficiální web výzvy.

### 6.8 `src/generate_presentation.py` – Generátor PowerPoint prezentace
Pomocný skript využívající knihovnu `python-pptx`, který programově sestaví 10slidovou širokoúhlou (16:9) prezentaci v korporátních barvách projektu a uloží ji do `output/prezentace_dotacni_kompas.pptx`.

---

## 7. Technologický stack

- **Programovací jazyk:** Python 3.12+
- **Umělá inteligence (LLM & Search Grounding):**
  - Knihovna: `google-genai` (nové oficiální Google GenAI SDK: `from google import genai`)
  - Model: `gemini-3.6-flash`
  - Funkce: `GoogleSearch()` grounding (živé vyhledávání na webu) + `response_schema` (Pydantic Structured Outputs pro garantovaný JSON výstup)
- **Validace dat a schémata:** `pydantic` (v2)
- **Web Scraping & Zpracování PDF:**
  - `requests` + `urllib3` (HTTP komunikace a ověřování dostupnosti URL)
  - `beautifulsoup4` (parsování HTML, čištění DOMu a extrakce odkazů na PDF přílohy)
  - `pypdf` (čtení a extrakce textu ze stažených PDF pravidel a příloh výzev)
- **Databáze a ukládání stavu:** `sqlite3` (vestavěná SQLite databáze v `data/dotace_cache.db`)
- **Frontend (Web UI):** `streamlit` (s vlastním responzivním HTML/CSS designem)
- **Konfigurace a prezentace:** `python-dotenv` (načítání `.env`), `python-pptx` (generování PPTX prezentace)
- **Testování:** `pytest` (kompletní sada testů pro všech 7 modulů v adresáři `tests/`)

---

## 8. Jak se projekt spouští a používá

### 1. Spuštění webové aplikace (Streamlit UI)
```bash
.venv/bin/streamlit run src/app.py
```
Otevře interaktivní webovou aplikaci **Dotační kompas** v prohlížeči.

### 2. Spuštění z příkazové řádky (CLI režim)
```bash
# Spuštění s výchozím profilem data/profil.json
.venv/bin/python src/main.py

# Spuštění s vlastním záměrem a vynuceným přepočítáním bez SQLite cache
.venv/bin/python src/main.py --profil data/profil.json --zamer "Rekonstrukce obecní budovy a FVE" --force-refresh
```
Výsledky se automaticky uloží do `output/report.md` a `output/report.json` a průběh se zaloguje do `logs/run.log`.

### 3. Spuštění automatizovaných testů
```bash
.venv/bin/pytest
```

---

## 9. Klíčové silné stránky a přínosy projektu (Shrnutí pro AI nástroje)

1. **Žádná statická databáze, ale živá data:** Systém kombinuje AI model s Google Search Groundingem a přímým stahováním webů/PDF k dnešnímu datu.
2. **Důkaz místo domněnek (Anti-halucinace):** Evaluátor hodnotí reálně stažený text stránky a PDF příloh a ke každé výzvě přikládá doslovnou citaci z dokumentace a ověřený funkční odkaz.
3. **Hluboká znalost českých reálií:** Rozumí 13 českým právním formám, mapuje všech 14 krajů na regiony soudržnosti NUTS 2, rozlišuje velikosti obcí, ORP, MAS i uhelné regiony a cílí na 25+ oficiálních českých dotačních portálů.
4. **Okamžitý manažerský výstup:** Webový dashboard s rychlými šablonami, semafory oprávněnosti, hlídáním blížících se uzávěrek, detekcí nových výzev a exportem do Markdownu i JSONu.


