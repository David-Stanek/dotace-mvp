import argparse
import json
import logging
import os
import re
import sys
import datetime
from pathlib import Path
from typing import Optional

# Zajistí správný import src balíčku při spuštění skriptu přímo
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
from src.models import ZadatelProfil, VyhodnoceniVyzvy, get_subjekt_label
from src.online_search import search_dotacni_vyzvy
from src.web_fetcher import fetch_page_content
from src.evaluator import evaluate_kandidat
from src.db import init_db, get_evaluation, save_evaluation, is_known_url, has_previous_evaluations

# Načtení .env souboru
load_dotenv()

# Nastavení logování
log_dir = Path("logs")
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("logs/run.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("main")


def load_profile(path_str: str) -> ZadatelProfil:
    path = Path(path_str)
    if not path.exists():
        fallback = Path("data/vyzvy/profil.json")
        if fallback.exists():
            path = fallback
        else:
            raise FileNotFoundError(f"Profil nebyl nalezen na {path_str} ani {fallback}")
    
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return ZadatelProfil.model_validate(data)


def is_deadline_near(datum_ukonceni_str: Optional[str], days_threshold: int = 30) -> bool:
    """Zjistí, zda se blíží termín uzávěrky (např. do 30 dnů)."""
    if not datum_ukonceni_str:
        return False
    try:
        today = datetime.date.today()
        import re
        match = re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", datum_ukonceni_str)
        if match:
            day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
            deadline = datetime.date(year, month, day)
            diff = (deadline - today).days
            return 0 <= diff <= days_threshold
        
        match_iso = re.search(r"(\d{4})-(\d{2})-(\d{2})", datum_ukonceni_str)
        if match_iso:
            year, month, day = int(match_iso.group(1)), int(match_iso.group(2)), int(match_iso.group(3))
            deadline = datetime.date(year, month, day)
            diff = (deadline - today).days
            return 0 <= diff <= days_threshold
    except Exception:
        pass
    return False


def is_old_call(
    vyzva_nazev: str,
    url: str = "",
    current_year: Optional[int] = None,
    datum_ukonceni: Optional[str] = None,
) -> bool:
    """
    Zjistí, zda název, URL nebo datum ukončení výzvy odkazuje na výzvu z minulých let
    (např. 'Výzva 1/2023/117D6310' nebo '.../vyzva-1-2023-...').
    Ignoruje označení víceletých programových období EU (např. 2021-2027, 2014-2020).
    """
    if current_year is None:
        current_year = datetime.date.today().year

    combined = f"{vyzva_nazev or ''} {url or ''} {datum_ukonceni or ''}"
    # Odstraníme běžná programová období (např. 2021-2027, 2021–2027, 2014-2020)
    cleaned = re.sub(r"20\d{2}\s*[-–/]\s*20\d{2}", "", combined)

    years = [int(y) for y in re.findall(r"(?<!\d)(20\d{2})(?!\d)", cleaned)]
    if not years:
        return False

    # Pokud je v názvu/URL/uzávěrce výzvy explicitně uveden rok starší než aktuální rok
    return any(y < current_year for y in years)


def should_mark_as_new(
    is_url_new_in_db: bool,
    had_previous_run: bool,
    vyzva_nazev: str,
    url: str = "",
    stav_vyzvy: str = "OTEVRENA",
    current_year: Optional[int] = None,
    datum_ukonceni: Optional[str] = None,
) -> bool:
    """
    Určí, zda má výzva dostat štítek NOVÁ VÝZVA.
    Štítek 'Nová' dává smysl jen u výzev nově přidaných oproti předchozímu běhu
    (nikoliv při prvním naplnění prázdné DB), které nejsou uzavřené a nejsou staré roky.
    """
    if not had_previous_run or not is_url_new_in_db:
        return False
    if stav_vyzvy == "UZAVRENA":
        return False
    if is_old_call(vyzva_nazev, url, current_year=current_year, datum_ukonceni=datum_ukonceni):
        return False
    return True


def sort_results(results: list[VyhodnoceniVyzvy]) -> list[VyhodnoceniVyzvy]:
    """
    Seřadí výzvy čistě podle věcné relevance bez procent shody:
    1. Stav výzvy (OTEVRENA -> PLANOVANA -> NEJISTE -> UZAVRENA)
    2. Oprávněnost (SPLNUJE -> MOZNA_S_PODMINKOU -> NESPLNUJE)
    3. Územní soulad (True před False)
    4. Abecedně podle názvu výzvy
    """
    stav_rank = {"OTEVRENA": 0, "PLANOVANA": 1, "NEJISTE": 2, "UZAVRENA": 3}
    opravnenost_rank = {"SPLNUJE": 0, "MOZNA_S_PODMINKOU": 1, "NESPLNUJE": 2}

    def sort_key(r: VyhodnoceniVyzvy):
        return (
            stav_rank.get(r.stav_vyzvy, 9),
            opravnenost_rank.get(r.opravnenost, 9),
            0 if r.uzemni_soulad else 1,
            (r.vyzva_nazev or "").lower(),
        )

    return sorted(results, key=sort_key)


def generate_markdown_report(profil: ZadatelProfil, results: list[VyhodnoceniVyzvy], output_path: Path):
    lines = [
        "# Výsledky vyhledávání a evaluace dotačních výzev\n",
        "## Profil žadatele",
        f"- **Typ subjektu:** {get_subjekt_label(profil.typ_subjektu)}",
        f"- **Kraj:** {profil.kraj} (NUTS 2: {profil.nuts2})",
    ]
    if profil.pocet_obyvatel is not None:
        lines.append(f"- **Počet obyvatel:** {profil.pocet_obyvatel}")
    if profil.orientacni_rozpocet_czk is not None:
        lines.append(f"- **Orientační rozpočet:** {profil.orientacni_rozpocet_czk:,} Kč".replace(",", " "))
    if profil.orp:
        lines.append(f"- **ORP:** {profil.orp}")
    if profil.mas:
        lines.append(f"- **MAS:** {profil.mas}")
    lines.append(f"- **Záměr:** {profil.zamer_text}\n")
    lines.extend([
        "## Přehled vyhodnocených výzev\n",
        "| Příznaky | Název výzvy | Program | Stav | Ukončení | Alokace | Míra podpory | Oprávněnost | Odkaz |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |"
    ])

    stav_labels = {
        "OTEVRENA": "Vyhlášená",
        "PLANOVANA": "Připravovaná",
        "UZAVRENA": "Uzavřená",
        "NEJISTE": "V ověření",
    }
    opravnenost_labels = {
        "SPLNUJE": "Splňuje",
        "MOZNA_S_PODMINKOU": "Možná s podmínkou",
        "NESPLNUJE": "Nesplňuje",
    }

    for r in results:
        flags = []
        if r.is_new:
            flags.append("NOVÁ VÝZVA")
        if r.blizici_se_termin:
            flags.append("BLÍŽÍ SE TERMÍN")
        priznaky_str = ", ".join(flags) if flags else "—"

        stav_str = stav_labels.get(r.stav_vyzvy, r.stav_vyzvy)
        opr_str = opravnenost_labels.get(r.opravnenost, r.opravnenost)
        link_str = f"[Otevřít výzvu]({r.url})" if r.url else "Neuvedeno"
        datum_uk = r.datum_ukonceni or "Neuvedeno"
        alokace = r.alokace_vyzvy or "Neuvedeno"
        mira = r.mira_podpory or "Neuvedeno"

        lines.append(
            f"| {priznaky_str} | {r.vyzva_nazev} | {r.program} | {stav_str} | {datum_uk} | {alokace} | {mira} | {opr_str} | {link_str} |"
        )

    lines.append("\n## Detailní vyhodnocení výzev\n")
    for idx, r in enumerate(results, 1):
        opr_label = opravnenost_labels.get(r.opravnenost, r.opravnenost)
        stav_label = stav_labels.get(r.stav_vyzvy, r.stav_vyzvy)
        header = f"### {idx}. [{opr_label}] {r.vyzva_nazev}"
        if r.is_new:
            header += " [NOVÁ VÝZVA]"
        if r.blizici_se_termin:
            header += " [BLÍŽÍCÍ SE TERMÍN]"

        lines.append(header)
        lines.append(f"- **Program:** {r.program}")
        lines.append(f"- **Přímý odkaz na výzvu:** [{r.url}]({r.url})" if r.url else "- **Přímý odkaz na výzvu:** Neuvedeno")
        lines.append(f"- **Stav výzvy:** {stav_label} ({r.stav_vyzvy})")
        lines.append(f"- **Datum ukončení příjmu žádostí:** {r.datum_ukonceni or 'Neuvedeno'}")
        lines.append(f"- **Alokace výzvy:** {r.alokace_vyzvy or 'Neuvedeno'}")
        lines.append(f"- **Míra podpory:** {r.mira_podpory or 'Neuvedeno'}")
        lines.append(f"- **Limity dotace (Min / Max):** {r.min_vyse_dotace or 'Není stanoveno'} / {r.max_vyse_dotace or 'Není stanoveno'}")
        lines.append(f"- **Požadovaná připravenost projektu:** {r.pripravenost_projektu or 'Neuvedeno'}")
        lines.append(f"- **Vyhodnocení oprávněnosti:** {opr_label} ({r.opravnenost})")
        lines.append(f"- **Územní soulad:** {'Ano' if r.uzemni_soulad else 'Ne'}")
        lines.append(f"- **Zdroj ověřen přímým stažením:** {'Ano' if r.zdroj_overen_primym_stazenim else 'Ne'}")
        lines.append(f"- **Odůvodnění oprávněnosti:** {r.duvod_shody}")

        if r.citace_z_textu_vyzvy:
            lines.append(f"- **Citace z textu/PDF výzvy:**\n  > \"{r.citace_z_textu_vyzvy}\"")

        if r.seznam_priloh:
            lines.append("- **Požadované přílohy k žádosti:**")
            for priloha in r.seznam_priloh:
                lines.append(f"  - {priloha}")

        if r.rizika_a_podminky:
            lines.append("- **Rizika a podmínky k ověření:**")
            for rizik in r.rizika_a_podminky:
                lines.append(f"  - {rizik}")
        lines.append("")

    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Online vyhledávač dotačních výzev")
    parser.add_argument("--profil", default="data/profil.json", help="Cesta k JSON profilu žadatele")
    parser.add_argument("--zamer", default=None, help="Rychlé přepsání textu projektového záměru")
    parser.add_argument("--force-refresh", action="store_true", help="Vynutit opětovnou evaluaci bez použití cache")
    args = parser.parse_args()

    logger.info("Spouštím dotační vyhledávač...")
    init_db()

    profil = load_profile(args.profil)

    if args.zamer:
        logger.info(f"Přepisuji záměr z CLI: {args.zamer}")
        profil.zamer_text = args.zamer

    logger.info(f"Načten profil pro: {profil.typ_subjektu}, {profil.kraj}")

    # 1. Krok: Živé vyhledávání přes Google Search Grounding
    kandidati = search_dotacni_vyzvy(profil)
    logger.info(f"Vyhledávání dokončeno. Nalezeno kandidátů: {len(kandidati)}")

    evaluations: list[VyhodnoceniVyzvy] = []
    had_previous_run = has_previous_evaluations()

    # 2. a 3. Krok: Kontrola SQLite cache, Stažení obsahu stránek/PDF & Přísné vyhodnocení
    for idx, kand in enumerate(kandidati, 1):
        logger.info(f"[{idx}/{len(kandidati)}] Processing: {kand.nazev} ({kand.url})")
        
        is_url_new = not is_known_url(kand.url)
        cached = get_evaluation(kand.url) if not args.force_refresh else None

        if cached:
            logger.info(f"Načítám vyhodnocení z DB cache pro {kand.url}")
            eval_res = VyhodnoceniVyzvy.model_validate(cached)
            eval_res.is_new = False
        else:
            stazeny_text, pdf_links = fetch_page_content(kand.url) if kand.url else (None, [])
            eval_res = evaluate_kandidat(profil, kand, stazeny_text)
            eval_res.is_new = should_mark_as_new(
                is_url_new_in_db=is_url_new,
                had_previous_run=had_previous_run,
                vyzva_nazev=eval_res.vyzva_nazev,
                url=eval_res.url,
                stav_vyzvy=eval_res.stav_vyzvy,
                datum_ukonceni=eval_res.datum_ukonceni,
            )
            to_save = eval_res.model_dump()
            to_save["is_new"] = False
            save_evaluation(to_save)

        eval_res.blizici_se_termin = is_deadline_near(eval_res.datum_ukonceni)
        evaluations.append(eval_res)

    sorted_evaluations = sort_results(evaluations)

    # 4. Krok: Uložení výsledků
    out_dir = Path("output")
    out_dir.mkdir(exist_ok=True)

    json_out = out_dir / "report.json"
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump([e.model_dump() for e in sorted_evaluations], f, ensure_ascii=False, indent=2)

    md_out = out_dir / "report.md"
    generate_markdown_report(profil, sorted_evaluations, md_out)

    logger.info(f"Hotovo! Výsledky uloženy do {json_out} a {md_out}")


if __name__ == "__main__":
    main()
