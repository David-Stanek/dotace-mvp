# Projekt: Univerzální dotační vyhledávač a evaluátor v ČR

## Cíl
Univerzální poradenská Python aplikace, která přijme zadání žadatele (profil + libovolný projektový záměr), aktivně vyhledá na internetu **aktuálně otevřené nebo plánované** české a evropské dotační výzvy (fondy EU, národní programy, státní fondy, krajské a sektorové dotace), stáhne text nalezených stránek/PDF a vyhodnotí oprávněnost žadatele včetně kontroly právní formy, věcného souladu a regionálního omezení (kraj, NUTS 2, velikost obce).

## Technický stack
- Python 3.12+ (spouštět vždy přes `.venv/bin/python` a `.venv/bin/pytest`).
- Knihovny: `google-genai` (nové SDK `from google import genai` a `from google.genai import types`), `pydantic`, `requests`, `beautifulsoup4`, `pypdf`, `python-dotenv`, `streamlit`, `pytest`.
- Model: `gemini-3.6-flash`.
- API klíč načítat výhradně z `.env` (`GEMINI_API_KEY`).

## Architektura a moduly

### 1. `src/models.py` (Pydantic modely a číselníky)
- Podporované hodnoty `typ_subjektu` (`SUBJEKT_LABELS` – v UI vždy zobrazené čistým českým názvem bez podtržítek a pomlček):
  - `neurceno` – Neurčeno (odvodit z textu)
  - `obec` – Obec nebo město
  - `dobrovolny_svazek_obci` – Dobrovolný svazek obcí
  - `kraj` – Kraj
  - `skola_prispevkova` – Škola nebo příspěvková organizace
  - `MSP` – Malý a střední podnik (MSP)
  - `velky_podnik` – Velký podnik
  - `OSVC` – OSVČ nebo živnostník
  - `NNO` – Nezisková organizace, spolek nebo církev
  - `fyzicka_osoba` – Fyzická osoba nebo domácnost
  - `SVJ_bytove_druzstvo` – SVJ nebo bytové družstvo
  - `zemedelec` – Zemědělský podnikatel
  - `vyzkumna_organizace` – Vysoká škola nebo výzkumná organizace
- `ZadatelProfil`:
  - `typ_subjektu` (výchozí `neurceno`)
  - `kraj` (14 krajů ČR nebo `Celá ČR (bez omezení kraje)`)
  - `nuts2` (příslušný region soudržnosti nebo `Celá ČR`)
  - `pocet_obyvatel` (int | None – relevantní jen pro obce a svazky obcí)
  - `zamer_text` (popis projektového záměru)
  - `orientacni_rozpocet_czk` (int | None)
  - `orp`, `mas` (str | None – relevantní pro obce a svazky obcí)
- `NalezenyKandidat`:
  - `nazev`, `program`, `url`, `datum_ukonceni`, `alokace_vyzvy`, `strucny_popis_z_vyhledavani`, `seznam_priloh`, `pdf_links`
- `VyhodnoceniVyzvy`:
  - `vyzva_nazev`, `program`, `url`
  - `stav_vyzvy` (`OTEVRENA` | `PLANOVANA` | `UZAVRENA` | `NEJISTE`)
  - `datum_ukonceni` (str | None)
  - `opravnenost` (`SPLNUJE` | `MOZNA_S_PODMINKOU` | `NESPLNUJE`)
  - `shoda_procent` (int, 0–100)
  - `uzemni_soulad` (bool – zda výzva platí pro zadaný kraj/NUTS 2)
  - `alokace_vyzvy`, `mira_podpory`, `min_vyse_dotace`, `max_vyse_dotace`, `pripravenost_projektu`, `citace_z_textu_vyzvy`
  - `duvod_shody` (str)
  - `seznam_priloh`, `rizika_a_podminky` (list[str])
  - `zdroj_overen_primym_stazenim` (bool)

### 2. `src/online_search.py` (Krok 1 – dynamické živé vyhledávání)
- Použije `client.models.generate_content` s nástrojem `types.Tool(google_search=types.GoogleSearch())`.
- Do promptu vždy dynamicky vloží aktuální dnešní datum (`datetime.date.today().isoformat()`).
- Funkce `select_target_domains(profil)` dynamicky vybírá relevantní dotační portály podle kombinace typu subjektu, tématu záměru a kraje:
  - **Obecné a EU fondy / NPO / Transformace:** `dotaceeu.cz`, `irop.gov.cz`, `opzp.cz`, `sfzp.cz`, `npobnova.cz`, `opst.cz`
  - **Doprava a dopravní infrastruktura:** `opd.cz` (OP Doprava), `sfdi.cz` (SFDI), `md.gov.cz`
  - **Podnikání, inovace, energetika firem:** `optak.gov.cz`, `agentura-api.org`, `mpo.gov.cz`, `nrb.cz`, `tacr.cz`, `czechinvest.gov.cz`
  - **Obce, regionální rozvoj, bydlení:** `mmr.gov.cz`, `sfpi.cz`, portál příslušného kraje
  - **Domácnosti a bytové domy:** `novazelenausporam.cz`, `sfzp.cz`, `sfpi.cz`
  - **Zemědělství, lesnictví, rybářství a venkov:** `szif.gov.cz`, `mze.gov.cz`, `oprybarstvi.cz`
  - **Vzdělávání, výzkum, sociální oblast, kultura, sport, digitalizace:** `opjak.cz`, `msmt.gov.cz`, `esfcr.cz`, `mpsv.cz`, `mzd.gov.cz`, `mk.gov.cz`, `nsa.gov.cz`, `dia.gov.cz`, `mv.gov.cz`
- Reálné URL adresy extrahuje přednostně z `grounding_metadata.grounding_chunks` a ověřuje jejich dostupnost.

### 3. `src/web_fetcher.py` (Krok 2 – stažení obsahu)
- Pro každou nalezenou URL stáhne HTML i odkazované PDF přílohy, vyčistí text a předá evaluátoru.

### 4. `src/evaluator.py` (Krok 3 – přísné vyhodnocení a pravidla přednosti)
- Pro každého kandidáta zavolá Gemini API (`gemini-3.6-flash`) se Structured Output (`response_schema=VyhodnoceniVyzvy`).
- Pravidla přednosti `typ_subjektu` vs. `zamer_text`:
  1. **Konkrétní `typ_subjektu`:** Má přednost jako hlavní filtr oprávněnosti. Pokud text záměru zjevně odporuje zvolenému subjektu (např. vybrána obec, ale text popisuje projekt pro s.r.o. nebo rodinný dům), evaluátor na tento rozpor výslovně upozorní v `rizika_a_podminky` (a UI zobrazí varování).
  2. **Režim `neurceno`:** Evaluátor odvodí nejpravděpodobnější typ žadatele z `zamer_text` a explicitně v `duvod_shody` uvede, pro jaký odvozený typ subjektu výzvu vyhodnotil.
  3. **Volba `Celá ČR (bez omezení kraje)`:** Regionální filtr se neuplatňuje striktně, ale v `rizika_a_podminky` se vypíše případné územní omezení výzvy (např. jen mimo Prahu nebo jen uhelné kraje).

### 5. `src/app.py` & `src/main.py` (Webové rozhraní a CLI)
- `src/app.py` poskytuje přehledné Streamlit rozhraní pro univerzální dotační poradenství:
  - Výchozí pole záměru je prázdné s neutrálním `placeholder` textem a 3 tlačítky rychlých šablon (Obec: rekonstrukce MŠ, Firma MSP: pořízení FVE / strojů, Spolek: komunitní / sportovní akce).
  - Pole `Počet obyvatel`, `ORP` a `MAS` se zobrazují podmíněně pouze pro `obec` a `dobrovolny_svazek_obci`.
  - Všechny výběrové seznamy (`selectbox`) zobrazují čisté české názvy bez podtržítek a pomlček.
