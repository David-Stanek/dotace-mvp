import html
import json
import logging
import os
import sys
from pathlib import Path

# Add project root directory to python path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from typing import Optional
import streamlit as st
from dotenv import load_dotenv

from src.models import (
    ZadatelProfil,
    VyhodnoceniVyzvy,
    SUBJEKT_LABELS,
    PODPOROVANE_SUBJEKTY,
    KRAJ_CELA_CR,
    get_subjekt_label,
)
from src.online_search import search_dotacni_vyzvy
from src.web_fetcher import fetch_page_content
from src.evaluator import evaluate_kandidat, detect_subject_intent_mismatch
from src.db import init_db, get_evaluation, save_evaluation, is_known_url, has_previous_evaluations
from src.main import (
    sort_results,
    generate_markdown_report,
    is_deadline_near,
    should_mark_as_new,
    is_old_call,
)

load_dotenv()

# Podpora pro Streamlit Community Cloud Secrets (pokud není klíč v .env, načte ho ze st.secrets)
if not os.getenv("GEMINI_API_KEY"):
    try:
        if "GEMINI_API_KEY" in st.secrets:
            os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass

# Logging setup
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
logger = logging.getLogger("app")

# Mapování volby Celá ČR + všech 14 krajů ČR na regiony NUTS 2
KRAJE_NUTS2_MAP = {
    KRAJ_CELA_CR: "Celá ČR",
    "Hlavní město Praha": "Praha",
    "Středočeský kraj": "Střední Čechy",
    "Jihočeský kraj": "Jihozápad",
    "Plzeňský kraj": "Jihozápad",
    "Karlovarský kraj": "Severozápad",
    "Ústecký kraj": "Severozápad",
    "Liberecký kraj": "Severovýchod",
    "Královéhradecký kraj": "Severovýchod",
    "Pardubický kraj": "Severovýchod",
    "Kraj Vysočina": "Jihovýchod",
    "Jihomoravský kraj": "Jihovýchod",
    "Olomoucký kraj": "Střední Morava",
    "Zlínský kraj": "Střední Morava",
    "Moravskoslezský kraj": "Moravskoslezsko",
}

SUBJEKTY = PODPOROVANE_SUBJEKTY
OBECNI_SUBJEKTY = ("obec", "dobrovolny_svazek_obci")
PODNIKATELSKE_SUBJEKTY = ("MSP", "velky_podnik", "OSVC")

VELIKOSTI_PODNIKU = [
    "Neuvedeno",
    "Mikro do 10 zam.",
    "Malý do 50 zam.",
    "Střední do 250 zam.",
    "Velký nad 250 zam.",
]

APP_BRAND_NAME = "Dotační kompas"
APP_BRAND_SUBTITLE = "Vyhledávač a průvodce dotačními výzvami"

BRAND_LOGO_SVG = """
<svg width="38" height="38" viewBox="0 0 40 40" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect width="40" height="40" rx="10" fill="#004B87"/>
  <circle cx="20" cy="20" r="11.5" stroke="#FFFFFF" stroke-width="2" stroke-opacity="0.9"/>
  <polygon points="26,14 22.4,22.4 17.6,17.6" fill="#FFFFFF"/>
  <polygon points="14,26 17.6,17.6 22.4,22.4" fill="#7DD3FC"/>
  <circle cx="20" cy="20" r="1.6" fill="#004B87"/>
</svg>
""".strip()

QUICK_TEMPLATES: dict[str, dict] = {
    "obec_ms": {
        "button_label": "Obec: rekonstrukce MŠ",
        "typ_subjektu": "obec",
        "kraj": "Jihočeský kraj",
        "pocet_obyvatel": 2800,
        "rozpocet_mil": 18.0,
        "zamer_text": (
            "Rekonstrukce a energetické zateplení budovy obecní mateřské školy včetně výměny oken, "
            "instalace tepelného čerpadla, rekuperace a navýšení kapacity o jednu třídu."
        ),
    },
    "firma_fve": {
        "button_label": "Firma (MSP): pořízení FVE a strojů",
        "typ_subjektu": "MSP",
        "kraj": "Jihomoravský kraj",
        "pocet_obyvatel": None,
        "rozpocet_mil": 12.0,
        "zamer_text": (
            "Instalace střešní fotovoltaické elektrárny s bateriovým úložištěm na výrobní hale "
            "a pořízení nových CNC obráběcích strojů pro zvýšení energetické účinnosti a automatizaci výroby."
        ),
    },
    "spolek_sport": {
        "button_label": "Spolek: komunitní a sportovní akce",
        "typ_subjektu": "NNO",
        "kraj": "Středočeský kraj",
        "pocet_obyvatel": None,
        "rozpocet_mil": 2.5,
        "zamer_text": (
            "Modernizace zázemí a šaten místního sportovního klubu, pořízení vybavení pro trénink mládeže "
            "a organizace pravidelných komunitních a sportovních aktivit pro děti a rodiny."
        ),
    },
}

ZAMER_PLACEHOLDER = (
    "Popište svůj projektový záměr: co chcete realizovat, pořídit nebo vybudovat, "
    "kdo je žadatelem a jaký je hlavní cíl projektu..."
)

STAV_LABELS = {
    "OTEVRENA": "Vyhlášená",
    "PLANOVANA": "Připravovaná",
    "UZAVRENA": "Uzavřená",
    "NEJISTE": "V ověření",
}

STAV_FILTER_OPTIONS = {
    "VSECHNY_AKTIVNI": "Všechny (vyhlášené i připravované)",
    "OTEVRENA": "Vyhlášené (otevřené)",
    "PLANOVANA": "Připravované",
}

OPRAVNENOST_LABELS = {
    "SPLNUJE": "Splňuje",
    "MOZNA_S_PODMINKOU": "Možná s podmínkou",
    "NESPLNUJE": "Nesplňuje",
}


def is_obecni_subjekt(typ_subjektu: str) -> bool:
    """Určí, zda pro daný typ subjektu dávají smysl obecní pole (Počet obyvatel, ORP, MAS)."""
    return typ_subjektu in OBECNI_SUBJEKTY


def is_podnikatelsky_subjekt(typ_subjektu: str) -> bool:
    """Určí, zda pro daný typ subjektu dává smysl výběr velikosti podniku (MSP, velký podnik, OSVČ)."""
    return typ_subjektu in PODNIKATELSKE_SUBJEKTY


def build_effective_zamer_text(zamer_text: str, typ_subjektu: str, velikost_podniku: Optional[str] = None) -> str:
    """Pokud je vybrán podnikatelský subjekt a konkrétní velikost podniku, doplní ji do kontextu dotazu."""
    clean_zamer = (zamer_text or "").strip()
    if is_podnikatelsky_subjekt(typ_subjektu) and velikost_podniku and velikost_podniku != "Neuvedeno":
        if velikost_podniku.lower() not in clean_zamer.lower():
            if clean_zamer:
                return f"{clean_zamer} (Velikost podniku žadatele: {velikost_podniku})"
            return f"Velikost podniku žadatele: {velikost_podniku}"
    return clean_zamer


def is_usable_call(r: VyhodnoceniVyzvy) -> bool:
    """Určí, zda je výzva pro žadatele použitelná (SPLNUJE nebo MOZNA_S_PODMINKOU a není UZAVRENA)."""
    return r.opravnenost in ("SPLNUJE", "MOZNA_S_PODMINKOU") and r.stav_vyzvy != "UZAVRENA"


def filter_active_calls(results: list[VyhodnoceniVyzvy]) -> list[VyhodnoceniVyzvy]:
    """
    Odfiltruje uzavřené výzvy (UZAVRENA). Ve výběru zobrazujeme pouze
    vyhlášené (OTEVRENA), připravované (PLANOVANA) či ověřované výzvy.
    """
    return [r for r in results if r.stav_vyzvy != "UZAVRENA"]


def filter_calls_by_criteria(
    results: list[VyhodnoceniVyzvy],
    stav_filter: str = "VSECHNY_AKTIVNI",
    only_eligible: bool = False,
    only_new_or_urgent: bool = False,
) -> list[VyhodnoceniVyzvy]:
    """
    Filtruje dotační výzvy pro výběr:
    - Vždy vyřadí uzavřené výzvy (UZAVRENA).
    - Podle stav_filter vybere buď všechny aktivní (vyhlášené i připravované),
      pouze vyhlášené (OTEVRENA), nebo pouze připravované (PLANOVANA).
    - Volitelně omezí na oprávněné (SPLNUJE / MOZNA_S_PODMINKOU) nebo nové/končící.
    """
    active_calls = filter_active_calls(results)
    filtered: list[VyhodnoceniVyzvy] = []
    for r in active_calls:
        if stav_filter == "OTEVRENA" and r.stav_vyzvy != "OTEVRENA":
            continue
        if stav_filter == "PLANOVANA" and r.stav_vyzvy != "PLANOVANA":
            continue
        if only_eligible and r.opravnenost == "NESPLNUJE":
            continue
        if only_new_or_urgent and not (is_valid_new_call(r) or r.blizici_se_termin):
            continue
        filtered.append(r)
    return filtered


def convert_mil_to_czk(rozpocet_mil: Optional[float]) -> Optional[int]:
    """Převede rozpočet v mil. Kč na Kč."""
    if rozpocet_mil is None or rozpocet_mil <= 0:
        return None
    return int(round(rozpocet_mil * 1_000_000))


def is_valid_new_call(r: VyhodnoceniVyzvy) -> bool:
    """Zkontroluje, zda má výzva nést štítek NOVÁ VÝZVA (není uzavřená ani starší než aktuální rok)."""
    if not r.is_new:
        return False
    if r.stav_vyzvy == "UZAVRENA":
        return False
    if is_old_call(r.vyzva_nazev, r.url, datum_ukonceni=r.datum_ukonceni):
        return False
    return True


def compute_summary_metrics(results: list[VyhodnoceniVyzvy]) -> dict[str, int]:
    """
    Vypočítá souhrnné metriky pro aktivní (vyhlášené a připravované) výzvy.
    Uzavřené výzvy jsou z výběru zcela vyřazeny.
    """
    active = filter_active_calls(results)
    celkem = len(active)
    vyhlasene = sum(1 for r in active if r.stav_vyzvy == "OTEVRENA")
    pripravovane = sum(1 for r in active if r.stav_vyzvy == "PLANOVANA")
    splnuje = sum(1 for r in active if r.opravnenost == "SPLNUJE")
    mozna = sum(1 for r in active if r.opravnenost == "MOZNA_S_PODMINKOU")
    return {
        "celkem": celkem,
        "vyhlasene": vyhlasene,
        "pripravovane": pripravovane,
        "splnuje": splnuje,
        "mozna_s_podminkou": mozna,
    }


def build_overview_table_data(results: list[VyhodnoceniVyzvy]) -> list[dict]:
    """Sestaví strukturovaná data aktivních (neuzavřených) výzev."""
    rows = []
    for r in filter_active_calls(results):
        podpora_parts = [p for p in (r.mira_podpory, r.alokace_vyzvy) if p]
        podpora_str = " / ".join(podpora_parts) if podpora_parts else "Neuvedeno"
        rows.append({
            "Název výzvy a program": f"{r.vyzva_nazev} ({r.program})",
            "Stav výzvy": STAV_LABELS.get(r.stav_vyzvy, r.stav_vyzvy),
            "Oprávněnost": OPRAVNENOST_LABELS.get(r.opravnenost, r.opravnenost),
            "Uzávěrka": r.datum_ukonceni or "Neuvedeno",
            "Míra podpory / alokace": podpora_str,
            "Odkaz": r.url or "",
        })
    return rows


def render_stav_badge_html(stav_vyzvy: str) -> str:
    """Vrátí HTML obdélníkový štítek pro stav výzvy v institucionálních barvách."""
    label = html.escape(STAV_LABELS.get(stav_vyzvy, stav_vyzvy or "Nejisté"))
    if stav_vyzvy == "OTEVRENA":
        css_class = "irop-badge irop-badge-green"
    elif stav_vyzvy == "PLANOVANA":
        css_class = "irop-badge irop-badge-amber"
    elif stav_vyzvy == "UZAVRENA":
        css_class = "irop-badge irop-badge-gray"
    else:
        css_class = "irop-badge irop-badge-gray"
    return f'<span class="{css_class}">{label}</span>'


def render_opravnenost_badge_html(opravnenost: str) -> str:
    """Vrátí HTML obdélníkový štítek pro oprávněnost výzvy v institucionálních barvách."""
    label = html.escape(OPRAVNENOST_LABELS.get(opravnenost, opravnenost or "Nejisté"))
    if opravnenost == "SPLNUJE":
        css_class = "irop-badge irop-badge-green"
    elif opravnenost == "MOZNA_S_PODMINKOU":
        css_class = "irop-badge irop-badge-amber"
    else:
        css_class = "irop-badge irop-badge-red"
    return f'<span class="{css_class}">{label}</span>'


def format_podpora_alokace(r: VyhodnoceniVyzvy) -> str:
    """Vrátí stručný faktický údaj o míře podpory nebo alokaci z pravidel výzvy."""
    if r.mira_podpory and r.alokace_vyzvy:
        return f"{r.mira_podpory} ({r.alokace_vyzvy})"
    if r.mira_podpory:
        return r.mira_podpory
    if r.alokace_vyzvy:
        return r.alokace_vyzvy
    return "Neuvedeno"


def render_overview_table_html(results: list[VyhodnoceniVyzvy]) -> str:
    """
    Vykreslí responzivní HTML tabulku aktivních (neuzavřených) výzev.
    Uzavřené výzvy jsou automaticky vyřazeny.
    """
    rows_html = []
    for r in filter_active_calls(results):
        safe_nazev = html.escape(r.vyzva_nazev or "Nepojmenovaná výzva")
        safe_program = html.escape(r.program or "Neuvedený program")
        safe_uzaverka = html.escape(r.datum_ukonceni or "Neuvedeno")
        safe_podpora = html.escape(format_podpora_alokace(r))

        meta_badges = []
        if is_valid_new_call(r):
            meta_badges.append('<span class="irop-flag">NOVÁ VÝZVA</span>')
        if r.blizici_se_termin and r.stav_vyzvy != "UZAVRENA":
            meta_badges.append('<span class="irop-flag irop-flag-urgent">BLÍŽÍ SE UZÁVĚRKA</span>')
        flags_html = f'<div class="irop-flags-row">{"".join(meta_badges)}</div>' if meta_badges else ""

        stav_badge = render_stav_badge_html(r.stav_vyzvy)
        opravnenost_badge = render_opravnenost_badge_html(r.opravnenost)

        if r.url and r.url.strip():
            safe_url = html.escape(r.url.strip(), quote=True)
            link_html = (
                f'<a class="irop-link" href="{safe_url}" target="_blank" '
                f'rel="noopener noreferrer">Otevřít výzvu</a>'
            )
        else:
            link_html = '<span class="irop-muted">Neuvedeno</span>'

        row_str = (
            "<tr>"
            f'<td class="col-nazev">'
            f'<div class="irop-call-title">{safe_nazev}</div>'
            f'<div class="irop-call-program">{safe_program}</div>'
            f"{flags_html}"
            "</td>"
            f'<td class="col-stav">{stav_badge}</td>'
            f'<td class="col-opravnenost">{opravnenost_badge}</td>'
            f'<td class="col-uzaverka">{safe_uzaverka}</td>'
            f'<td class="col-podpora">{safe_podpora}</td>'
            f'<td class="col-odkaz">{link_html}</td>'
            "</tr>"
        )
        rows_html.append(row_str)

    tbody_content = "\n".join(rows_html)
    return f"""
<div class="irop-table-wrapper">
  <table class="irop-overview-table">
    <thead>
      <tr>
        <th style="width: 36%;">Název výzvy a program</th>
        <th style="width: 12%;">Stav výzvy</th>
        <th style="width: 16%;">Oprávněnost</th>
        <th style="width: 13%;">Uzávěrka</th>
        <th style="width: 13%;">Míra podpory / alokace</th>
        <th style="width: 10%;">Odkaz</th>
      </tr>
    </thead>
    <tbody>
      {tbody_content}
    </tbody>
  </table>
</div>
"""


def shorten_title(title: str, max_len: int = 85) -> str:
    """Zkrátí dlouhý název výzvy pro hlavičku karty."""
    clean = (title or "").strip()
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 1].rstrip() + "…"


def shorten_text(text: str, max_len: int = 210) -> str:
    """Zkrátí delší popis pro stručnou anotaci v obdélníčku výzvy."""
    clean = " ".join((text or "").split())
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 1].rstrip() + "…"


def format_card_header(r: VyhodnoceniVyzvy, max_title_len: int = 85) -> str:
    """
    Sestaví čistý nadpis rozbalovací karty ve formátu:
    [Oprávněnost] Název výzvy — uzávěrka: datum (bez procent a bez emoji).
    """
    opravnenost_label = OPRAVNENOST_LABELS.get(r.opravnenost, r.opravnenost)
    short_name = shorten_title(r.vyzva_nazev, max_len=max_title_len)
    uzaverka = r.datum_ukonceni or "Neuvedeno"
    return f"[{opravnenost_label}] {short_name} — uzávěrka: {uzaverka}"


def load_default_profile_data() -> dict:
    profile_path = Path("data/profil.json")
    if profile_path.exists():
        try:
            with open(profile_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            data.pop("mas", None)
            data.pop("orientacni_rozpocet_czk", None)
            data["zamer_text"] = ""
            return data
        except Exception as e:
            logger.warning(f"Chyba při načítání data/profil.json: {e}")
    return {
        "typ_subjektu": "neurceno",
        "kraj": KRAJ_CELA_CR,
        "nuts2": "Celá ČR",
        "pocet_obyvatel": None,
        "zamer_text": "",
        "orp": None,
    }


def apply_quick_template(template_key: str) -> None:
    """Vyplní profil i projektový záměr podle zvolené rychlé šablony."""
    tpl = QUICK_TEMPLATES.get(template_key)
    if not tpl:
        return
    st.session_state["selected_subjekt"] = tpl["typ_subjektu"]
    st.session_state["selected_kraj"] = tpl["kraj"]
    st.session_state["pocet_obyvatel_input"] = int(tpl["pocet_obyvatel"] or 0)
    st.session_state["rozpocet_mil_input"] = float(tpl["rozpocet_mil"])
    st.session_state["zamer_text_input"] = tpl["zamer_text"]
    if tpl["typ_subjektu"] == "MSP":
        st.session_state["velikost_podniku_input"] = "Malý do 50 zam."
    else:
        st.session_state["velikost_podniku_input"] = "Neuvedeno"


def render_brand_html(variant: str = "header") -> str:
    """Vrátí HTML blok s minimalistickým inline SVG logem, názvem aplikace a podtitulkem (bez odsazení kvůli Markdown parseru)."""
    wrapper_class = "enov-brand-sidebar" if variant == "sidebar" else "enov-brand-header"
    svg_one_line = " ".join(line.strip() for line in BRAND_LOGO_SVG.splitlines() if line.strip())
    return (
        f'<div class="{wrapper_class}">'
        f'<div class="enov-brand-logo">{svg_one_line}</div>'
        f'<div class="enov-brand-text">'
        f'<div class="enov-brand-name">{html.escape(APP_BRAND_NAME)}</div>'
        f'<div class="enov-brand-sub">{html.escape(APP_BRAND_SUBTITLE)}</div>'
        f"</div>"
        f"</div>"
    )


def render_enovation_card_summary_html(r: VyhodnoceniVyzvy) -> str:
    """
    Vykreslí obdélníčkovou kartu dotačního titulu ve stylu Enovation (enovation.cz/dotace):
    - Horní řádek: Program + štítky (NOVÁ VÝZVA / BLÍŽÍ SE UZÁVĚRKA) + štítek oprávněnosti
    - Hlavní nadpis výzvy (výrazný podtržený titulek)
    - Stručná anotace záměru / na co lze čerpat
    - Spodní lišta: barevná tečka stavu (Vyhlášená = zelená, Připravovaná = oranžová),
      termín uzávěrky (do ...) a míra podpory / alokace.
    """
    safe_nazev = html.escape(r.vyzva_nazev or "Nepojmenovaná výzva")
    safe_program = html.escape(r.program or "Dotační program")
    excerpt_source = r.citace_z_textu_vyzvy or r.duvod_shody or ""
    safe_excerpt = html.escape(shorten_text(excerpt_source, max_len=220))

    stav_label = html.escape(STAV_LABELS.get(r.stav_vyzvy, r.stav_vyzvy or "V ověření"))
    if r.stav_vyzvy == "OTEVRENA":
        dot_class = "enov-status-dot enov-status-dot-green"
        termin_prefix = "do "
    elif r.stav_vyzvy == "PLANOVANA":
        dot_class = "enov-status-dot enov-status-dot-amber"
        termin_prefix = "plánovaný termín: "
    else:
        dot_class = "enov-status-dot enov-status-dot-gray"
        termin_prefix = "termín: "

    if r.datum_ukonceni and r.datum_ukonceni.strip():
        raw_termin = r.datum_ukonceni.strip()
        if raw_termin.lower().startswith(("do ", "od ", "začátek")):
            termin_text = html.escape(raw_termin)
        else:
            termin_text = html.escape(f"{termin_prefix}{raw_termin}")
    else:
        termin_text = "termín bude upřesněn"

    podpora_str = html.escape(format_podpora_alokace(r))
    opravnenost_badge = render_opravnenost_badge_html(r.opravnenost)

    flags = []
    if is_valid_new_call(r):
        flags.append('<span class="irop-flag">NOVÁ VÝZVA</span>')
    if r.blizici_se_termin and r.stav_vyzvy != "UZAVRENA":
        flags.append('<span class="irop-flag irop-flag-urgent">BLÍŽÍ SE UZÁVĚRKA</span>')
    flags_html = "".join(flags)

    return (
        '<div class="enov-rect-card">'
        '<div class="enov-rect-top">'
        f'<div class="enov-rect-program-wrap"><span class="enov-rect-program">{safe_program}</span>{flags_html}</div>'
        f'<div class="enov-rect-badges">{opravnenost_badge}</div>'
        "</div>"
        f'<h4 class="enov-rect-title">{safe_nazev}</h4>'
        f'<p class="enov-rect-desc">{safe_excerpt}</p>'
        '<div class="enov-rect-footer">'
        '<div class="enov-rect-status">'
        f'<span class="{dot_class}"></span>'
        f'<span class="enov-rect-status-label">{stav_label}</span>'
        f'<span class="enov-rect-deadline">{termin_text}</span>'
        "</div>"
        f'<div class="enov-rect-support">Podpora / alokace: <strong>{podpora_str}</strong></div>'
        "</div>"
        "</div>"
    )


def render_call_detail_vertical_html(r: VyhodnoceniVyzvy) -> str:
    """
    Vykreslí kompletní rozpad detailu výzvy čistě POD SEBE (vertikálně)
    po vzoru detailu dotačního titulu na enovation.cz/dotacni-titul/...,
    aby se obsah netahal dlouze do strany ve více sloupcích.
    """
    stav_label = html.escape(STAV_LABELS.get(r.stav_vyzvy, r.stav_vyzvy or "V ověření"))
    opravnenost_label = html.escape(OPRAVNENOST_LABELS.get(r.opravnenost, r.opravnenost or "Nejisté"))
    safe_program = html.escape(r.program or "Neuvedeno")
    safe_uzaverka = html.escape(r.datum_ukonceni or "Neuvedeno")
    safe_mira = html.escape(r.mira_podpory or "Neuvedeno")
    safe_alokace = html.escape(r.alokace_vyzvy or "Neuvedeno")
    min_dot = html.escape(r.min_vyse_dotace or "Není stanoveno")
    max_dot = html.escape(r.max_vyse_dotace or "Není stanoveno")
    uzemni_str = "Ano (odpovídá zvolenému regionu)" if r.uzemni_soulad else "Ne (mimo cílové území výzvy)"
    safe_pripravenost = html.escape(r.pripravenost_projektu or "Neuvedeno")
    safe_duvod = html.escape(r.duvod_shody or "Odůvodnění není k dispozici.")
    overeni_str = (
        "Přímé stažení stránky a PDF dokumentace"
        if r.zdroj_overen_primym_stazenim
        else "Metadata z vyhledávání"
    )

    citace_block = ""
    if r.citace_z_textu_vyzvy and r.citace_z_textu_vyzvy.strip():
        safe_citace = html.escape(r.citace_z_textu_vyzvy.strip())
        citace_block = (
            '<div class="enov-detail-quote">'
            '<div class="enov-detail-quote-label">Citace z dokumentace výzvy:</div>'
            f'<blockquote>„{safe_citace}“</blockquote>'
            "</div>"
        )

    if r.rizika_a_podminky:
        rizika_items = "".join(
            f'<li class="{"enov-risk-warn" if "rozpor" in riz.lower() else ""}">{html.escape(riz)}</li>'
            for riz in r.rizika_a_podminky
        )
        rizika_html = f'<ul class="enov-detail-list">{rizika_items}</ul>'
    else:
        rizika_html = '<p class="enov-detail-text">Nebyla identifikována žádná specifická rizika.</p>'

    if r.seznam_priloh:
        prilohy_items = "".join(f"<li>{html.escape(pril)}</li>" for pril in r.seznam_priloh)
        prilohy_html = f'<ul class="enov-detail-list">{prilohy_items}</ul>'
    else:
        prilohy_html = '<p class="enov-detail-text">Seznam povinných příloh není ve výpisu specifikován.</p>'

    if r.url and r.url.strip():
        safe_url = html.escape(r.url.strip(), quote=True)
        link_block = (
            f'<a class="enov-detail-cta" href="{safe_url}" target="_blank" rel="noopener noreferrer">'
            "Otevřít oficiální stránku výzvy →"
            "</a>"
        )
    else:
        link_block = '<span class="irop-muted">Oficiální odkaz není k dispozici</span>'

    return (
        '<div class="enov-detail-vertical">'
        '<div class="enov-detail-section">'
        '<div class="irop-card-section-title">1. Základní parametry výzvy</div>'
        '<div class="enov-param-stack">'
        f'<div class="enov-param-row"><span class="enov-param-key">Dotační program:</span><span class="enov-param-val">{safe_program}</span></div>'
        f'<div class="enov-param-row"><span class="enov-param-key">Stav programu:</span><span class="enov-param-val">{stav_label}</span></div>'
        f'<div class="enov-param-row"><span class="enov-param-key">Příjem žádostí / termín:</span><span class="enov-param-val">{safe_uzaverka}</span></div>'
        f'<div class="enov-param-row"><span class="enov-param-key">Procent podpory (míra dotace):</span><span class="enov-param-val">{safe_mira}</span></div>'
        f'<div class="enov-param-row"><span class="enov-param-key">Alokace výzvy:</span><span class="enov-param-val">{safe_alokace}</span></div>'
        f'<div class="enov-param-row"><span class="enov-param-key">Výše dotace (Min / Max):</span><span class="enov-param-val">{min_dot} / {max_dot}</span></div>'
        f'<div class="enov-param-row"><span class="enov-param-key">Vyhodnocení oprávněnosti:</span><span class="enov-param-val">{opravnenost_label}</span></div>'
        f'<div class="enov-param-row"><span class="enov-param-key">Územní soulad:</span><span class="enov-param-val">{html.escape(uzemni_str)}</span></div>'
        "</div>"
        "</div>"
        '<div class="enov-detail-section">'
        '<div class="irop-card-section-title">2. Odůvodnění oprávněnosti a věcný soulad</div>'
        f'<p class="enov-detail-text">{safe_duvod}</p>'
        f"{citace_block}"
        "</div>"
        '<div class="enov-detail-section">'
        '<div class="irop-card-section-title">3. Požadovaná připravenost projektu</div>'
        f'<p class="enov-detail-text">{safe_pripravenost}</p>'
        "</div>"
        '<div class="enov-detail-section">'
        '<div class="irop-card-section-title">4. Rizika a podmínky k ověření</div>'
        f"{rizika_html}"
        "</div>"
        '<div class="enov-detail-section">'
        '<div class="irop-card-section-title">5. Požadované přílohy k žádosti</div>'
        f"{prilohy_html}"
        "</div>"
        '<div class="enov-detail-section enov-detail-footer-row">'
        f'<div class="enov-detail-source"><strong>Ověření zdroje:</strong> {html.escape(overeni_str)}</div>'
        f'<div class="enov-detail-action">{link_block}</div>'
        "</div>"
        "</div>"
    )


def render_summary_metrics_html(metrics: dict[str, int]) -> str:
    """Vykreslí 4 vzdušné bílé karty souhrnných metrik aktivních výzev ve stylu Enovation."""
    vhodne = int(metrics.get("splnuje", 0)) + int(metrics.get("mozna_s_podminkou", 0))
    items = [
        ("Aktivní výzvy", metrics.get("celkem", 0), "enov-metric-neutral"),
        ("Vyhlášené (otevřené)", metrics.get("vyhlasene", 0), "enov-metric-green"),
        ("Připravované", metrics.get("pripravovane", 0), "enov-metric-amber"),
        ("Vhodné pro záměr", vhodne, "enov-metric-green"),
    ]
    cards = []
    for label, value, cls in items:
        cards.append(
            f'<div class="enov-metric-card {cls}">'
            f'<div class="enov-metric-value">{int(value)}</div>'
            f'<div class="enov-metric-label">{html.escape(label)}</div>'
            f"</div>"
        )
    return f'<div class="enov-metrics-grid">{"".join(cards)}</div>'



IROP_CUSTOM_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

  html, body, [class*="css"] {
    font-family: "Plus Jakarta Sans", "Inter", system-ui, -apple-system, sans-serif;
    color: #334155;
  }

  h1, h2, h3, h4 {
    font-family: "Plus Jakarta Sans", "Inter", system-ui, -apple-system, sans-serif;
    color: #0F172A;
    letter-spacing: -0.015em;
  }

  section[data-testid="stSidebar"] {
    background-color: #FFFFFF !important;
    border-right: 1px solid #E2E8F0 !important;
  }

  .enov-brand-sidebar,
  .enov-brand-header {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .enov-brand-sidebar {
    padding: 4px 0 18px 0;
    margin-bottom: 14px;
    border-bottom: 1px solid #E2E8F0;
  }
  .enov-brand-header {
    margin-bottom: 14px;
  }
  .enov-brand-logo {
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .enov-brand-name {
    font-size: 1.2rem;
    font-weight: 800;
    color: #0F172A;
    line-height: 1.15;
    letter-spacing: -0.02em;
  }
  .enov-brand-sub {
    font-size: 0.78rem;
    font-weight: 600;
    color: #64748B;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-top: 2px;
  }

  .enov-sidebar-section-label {
    font-size: 0.73rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #64748B;
    margin: 18px 0 8px 0;
  }

  .enov-hero-block {
    padding: 4px 0 18px 0;
  }
  .enov-hero-title {
    font-size: 2.0rem;
    font-weight: 800;
    color: #0F172A;
    margin: 6px 0 8px 0;
    line-height: 1.2;
    letter-spacing: -0.025em;
  }
  .enov-hero-subtitle {
    font-size: 1.0rem;
    color: #334155;
    margin: 0;
    line-height: 1.55;
    max-width: 780px;
  }

  div[data-testid="stVerticalBlockBorderWrapper"],
  div[data-testid="stVerticalBlock"]:has(> div.st-key-zamer_text_input) {
    background: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 14px !important;
    padding: 24px !important;
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04) !important;
  }

  div[data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 12px !important;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.02) !important;
  }

  button[kind="primary"] {
    background-color: #004B87 !important;
    color: #FFFFFF !important;
    border: 1px solid #004B87 !important;
    border-radius: 8px !important;
    padding: 0.62rem 1.35rem !important;
    font-weight: 600 !important;
    transition: background-color 0.15s ease, border-color 0.15s ease;
  }
  button[kind="primary"]:hover {
    background-color: #003866 !important;
    border-color: #003866 !important;
  }
  button[kind="secondary"] {
    background-color: #F8FAFC !important;
    color: #334155 !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    font-size: 0.85rem !important;
  }
  button[kind="secondary"]:hover {
    background-color: #F1F5F9 !important;
    border-color: #CBD5E1 !important;
    color: #0F172A !important;
  }

  .enov-metrics-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 16px;
    margin: 14px 0 22px 0;
  }
  .enov-metric-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 18px 20px;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
  }
  .enov-metric-value {
    font-size: 1.85rem;
    font-weight: 800;
    color: #0F172A;
    line-height: 1.15;
    margin-bottom: 4px;
  }
  .enov-metric-green .enov-metric-value {
    color: #137333;
  }
  .enov-metric-amber .enov-metric-value {
    color: #B06000;
  }
  .enov-metric-muted .enov-metric-value {
    color: #64748B;
  }
  .enov-metric-label {
    font-size: 0.82rem;
    font-weight: 600;
    color: #64748B;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  /* Tlumené pill-štítky pro stav a oprávněnost */
  .irop-badge {
    display: inline-block;
    padding: 4px 11px;
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.02em;
    border-radius: 999px;
    line-height: 1.35;
    white-space: normal;
    word-wrap: break-word;
  }
  .irop-badge-green {
    background-color: #E6F4EA;
    color: #137333;
    border: 1px solid #CEEAD6;
  }
  .irop-badge-amber {
    background-color: #FEF7E0;
    color: #B06000;
    border: 1px solid #FEEFC3;
  }
  .irop-badge-red {
    background-color: #FCE8E6;
    color: #A50E0E;
    border: 1px solid #FAD2CF;
  }
  .irop-badge-gray {
    background-color: #F1F5F9;
    color: #475569;
    border: 1px solid #E2E8F0;
  }

  .irop-flags-row {
    margin-top: 6px;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .irop-flag {
    display: inline-block;
    padding: 2px 8px;
    font-size: 0.71rem;
    font-weight: 600;
    background-color: #EFF6FF;
    color: #004B87;
    border: 1px solid #BFDBFE;
    border-radius: 999px;
  }
  .irop-flag-urgent {
    background-color: #FEF7E0;
    color: #B06000;
    border-color: #F5D98E;
  }

  /* Přehledová HTML tabulka v čistě bílé kartě se zaoblenými rohy */
  .irop-table-wrapper {
    width: 100%;
    overflow-x: hidden;
    margin: 12px 0 24px 0;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    background-color: #FFFFFF;
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.03);
  }
  table.irop-overview-table {
    width: 100%;
    border-collapse: collapse;
    table-layout: fixed;
    font-size: 0.90rem;
    color: #334155;
  }
  table.irop-overview-table th,
  table.irop-overview-table td {
    padding: 14px 12px;
    text-align: left;
    vertical-align: top;
    border-bottom: 1px solid #F1F5F9;
    white-space: normal;
    word-wrap: break-word;
    overflow-wrap: break-word;
  }
  table.irop-overview-table thead th {
    background-color: #F8FAFC;
    color: #475569;
    font-weight: 700;
    font-size: 0.76rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    border-bottom: 1px solid #E2E8F0;
  }
  table.irop-overview-table tbody tr:last-child td {
    border-bottom: none;
  }
  table.irop-overview-table tbody tr:hover {
    background-color: #F8FAFC;
  }
  .irop-call-title {
    font-weight: 700;
    color: #0F172A;
    line-height: 1.4;
    margin-bottom: 3px;
  }
  .irop-call-program {
    font-size: 0.81rem;
    color: #64748B;
    line-height: 1.35;
  }
  a.irop-link {
    color: #004B87;
    font-weight: 600;
    text-decoration: none;
  }
  a.irop-link:hover {
    color: #003866;
    text-decoration: underline;
  }
  .irop-muted {
    color: #64748B;
    font-size: 0.84rem;
  }

  /* Strukturované bloky v detailní kartě */
  .irop-card-section-title {
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #004B87;
    border-bottom: 1px solid #E2E8F0;
    padding-bottom: 6px;
    margin: 4px 0 10px 0;
  }

  /* Obdélníčková karta dotačního titulu ve výběru (styl Enovation) */
  .enov-rect-card {
    padding: 4px 2px 10px 2px;
  }
  .enov-rect-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 8px;
  }
  .enov-rect-program-wrap {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }
  .enov-rect-program {
    font-size: 0.78rem;
    font-weight: 700;
    color: #004B87;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    background: #EFF6FF;
    padding: 3px 10px;
    border-radius: 6px;
  }
  h4.enov-rect-title {
    font-size: 1.15rem;
    font-weight: 700;
    color: #0F172A;
    line-height: 1.4;
    margin: 4px 0 8px 0;
    text-decoration: underline;
    text-decoration-color: #CBD5E1;
    text-underline-offset: 4px;
  }
  p.enov-rect-desc {
    font-size: 0.93rem;
    color: #475569;
    line-height: 1.55;
    margin: 0 0 14px 0;
  }
  .enov-rect-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    padding-top: 10px;
    border-top: 1px solid #F1F5F9;
  }
  .enov-rect-status {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .enov-status-dot {
    width: 14px;
    height: 14px;
    border-radius: 999px;
    display: inline-block;
    flex-shrink: 0;
  }
  .enov-status-dot-green {
    background-color: #16A34A;
    box-shadow: 0 0 0 3px #DCFCE7;
  }
  .enov-status-dot-amber {
    background-color: #D97706;
    box-shadow: 0 0 0 3px #FEF3C7;
  }
  .enov-status-dot-gray {
    background-color: #64748B;
    box-shadow: 0 0 0 3px #F1F5F9;
  }
  .enov-rect-status-label {
    font-size: 0.92rem;
    font-weight: 700;
    color: #0F172A;
  }
  .enov-rect-deadline {
    font-size: 0.86rem;
    color: #64748B;
    font-weight: 500;
  }
  .enov-rect-support {
    font-size: 0.86rem;
    color: #334155;
  }

  /* Vertikální rozpad detailu výzvy pod sebou (netahá se do strany) */
  .enov-detail-vertical {
    display: flex;
    flex-direction: column;
    gap: 18px;
    padding: 6px 2px 4px 2px;
    max-width: 920px;
  }
  .enov-detail-section {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 14px 18px;
  }
  .enov-param-stack {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .enov-param-row {
    display: flex;
    flex-direction: column;
    padding: 6px 0;
    border-bottom: 1px dashed #E2E8F0;
  }
  .enov-param-row:last-child {
    border-bottom: none;
    padding-bottom: 0;
  }
  .enov-param-key {
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748B;
    margin-bottom: 2px;
  }
  .enov-param-val {
    font-size: 0.95rem;
    font-weight: 600;
    color: #0F172A;
    line-height: 1.45;
  }
  .enov-detail-text {
    font-size: 0.94rem;
    color: #334155;
    line-height: 1.6;
    margin: 0;
  }
  .enov-detail-quote {
    margin-top: 12px;
    padding: 12px 14px;
    background: #FFFFFF;
    border-left: 4px solid #004B87;
    border-radius: 6px;
  }
  .enov-detail-quote-label {
    font-size: 0.76rem;
    font-weight: 700;
    color: #004B87;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 4px;
  }
  .enov-detail-quote blockquote {
    margin: 0;
    font-style: italic;
    color: #334155;
    font-size: 0.9rem;
    line-height: 1.55;
  }
  ul.enov-detail-list {
    margin: 0;
    padding-left: 20px;
    color: #334155;
    font-size: 0.93rem;
    line-height: 1.6;
  }
  ul.enov-detail-list li {
    margin-bottom: 6px;
  }
  ul.enov-detail-list li.enov-risk-warn {
    color: #B45309;
    font-weight: 600;
  }
  .enov-detail-footer-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    background: #FFFFFF;
  }
  .enov-detail-source {
    font-size: 0.86rem;
    color: #475569;
  }
  a.enov-detail-cta {
    display: inline-block;
    background-color: #004B87;
    color: #FFFFFF !important;
    font-weight: 600;
    font-size: 0.88rem;
    padding: 8px 16px;
    border-radius: 999px;
    text-decoration: none !important;
    transition: background-color 0.15s ease;
  }
  a.enov-detail-cta:hover {
    background-color: #003866;
  }
</style>
"""


def main():
    st.set_page_config(
        page_title="Dotační kompas",
        layout="wide"
    )
    st.markdown(IROP_CUSTOM_CSS, unsafe_allow_html=True)

    init_db()
    defaults = load_default_profile_data()

    default_subjekt = defaults.get("typ_subjektu", "neurceno")
    if default_subjekt not in SUBJEKTY:
        default_subjekt = "neurceno"
    if "selected_subjekt" not in st.session_state:
        st.session_state["selected_subjekt"] = default_subjekt

    kraje_list = list(KRAJE_NUTS2_MAP.keys())
    default_kraj = defaults.get("kraj", KRAJ_CELA_CR)
    if default_kraj not in kraje_list:
        default_kraj = KRAJ_CELA_CR
    if "selected_kraj" not in st.session_state:
        st.session_state["selected_kraj"] = default_kraj

    if "pocet_obyvatel_input" not in st.session_state:
        default_pocet = defaults.get("pocet_obyvatel")
        st.session_state["pocet_obyvatel_input"] = int(default_pocet) if default_pocet is not None else 0

    if "velikost_podniku_input" not in st.session_state:
        st.session_state["velikost_podniku_input"] = "Neuvedeno"

    if "rozpocet_mil_input" not in st.session_state:
        default_rozpocet_czk = defaults.get("orientacni_rozpocet_czk")
        st.session_state["rozpocet_mil_input"] = float(default_rozpocet_czk) / 1_000_000 if default_rozpocet_czk else 0.0

    if "zamer_text_input" not in st.session_state:
        st.session_state["zamer_text_input"] = ""

    # --- SIDEBAR: Branding + Profil žadatele ve 2 sekcích ---
    st.sidebar.markdown(render_brand_html("sidebar"), unsafe_allow_html=True)

    st.sidebar.markdown(
        '<div class="enov-sidebar-section-label">SUBJEKT A VELIKOST</div>',
        unsafe_allow_html=True,
    )
    selected_subjekt = st.sidebar.selectbox(
        "Typ subjektu",
        SUBJEKTY,
        key="selected_subjekt",
        format_func=get_subjekt_label,
        help="Tento výběr řídí kontrolu oprávněnosti žadatele. Při nejistotě můžete zvolit ‚Neurčeno (odvodit z textu)‘.",
    )

    # Chytré pole pro velikost subjektu podle typu
    pocet_obyvatel: Optional[int] = None
    velikost_podniku: Optional[str] = None
    if is_obecni_subjekt(selected_subjekt):
        raw_pocet = st.sidebar.number_input(
            "Počet obyvatel",
            min_value=0,
            step=500,
            key="pocet_obyvatel_input",
        )
        pocet_obyvatel = raw_pocet if raw_pocet > 0 else None
    elif is_podnikatelsky_subjekt(selected_subjekt):
        velikost_podniku = st.sidebar.selectbox(
            "Velikost podniku",
            VELIKOSTI_PODNIKU,
            key="velikost_podniku_input",
        )

    st.sidebar.markdown(
        '<div class="enov-sidebar-section-label">LOKALITA A ROZPOČET</div>',
        unsafe_allow_html=True,
    )
    selected_kraj = st.sidebar.selectbox(
        "Kraj sídla nebo realizace",
        kraje_list,
        key="selected_kraj",
    )

    nuts2_val = KRAJE_NUTS2_MAP.get(selected_kraj, "Celá ČR")
    st.sidebar.caption(f"Region NUTS 2: {nuts2_val}")

    raw_rozpocet_mil = st.sidebar.number_input(
        "Orientační rozpočet (mil. Kč)",
        min_value=0.0,
        step=0.5,
        format="%.1f",
        key="rozpocet_mil_input",
    )
    orientacni_rozpocet_czk = convert_mil_to_czk(raw_rozpocet_mil)

    with st.sidebar.expander("Rozšířené parametry", expanded=False):
        if is_obecni_subjekt(selected_subjekt):
            raw_orp = st.text_input("ORP (Obec s rozšířenou působností)", value=defaults.get("orp") or "")
            orp_val = raw_orp.strip() if raw_orp.strip() else None
            raw_mas = st.text_input("MAS (Místní akční skupina)", value=defaults.get("mas") or "")
            mas_val = raw_mas.strip() if raw_mas.strip() else None
        else:
            orp_val = None
            mas_val = None

        force_refresh = st.checkbox("Vynutit načtení bez SQLite cache")

    # --- MAIN SECTION: Hero hlavička a vstupní bílá karta ---
    hero_html = (
        '<div class="enov-hero-block">'
        f'{render_brand_html("header")}'
        '<h1 class="enov-hero-title">Najděte vhodné dotace pro váš projekt</h1>'
        '<p class="enov-hero-subtitle">'
        "Zadejte stručný popis investičního nebo rozvojového záměru a okamžitě ověřte oprávněnost "
        "v aktuálně otevřených i plánovaných dotačních programech EU a ČR."
        "</p>"
        "</div>"
    )
    st.markdown(hero_html, unsafe_allow_html=True)

    with st.container(border=True):
        zamer_text = st.text_area(
            "Popis projektového záměru",
            key="zamer_text_input",
            placeholder=ZAMER_PLACEHOLDER,
            height=135,
        )

        mismatch_msg = detect_subject_intent_mismatch(selected_subjekt, zamer_text)
        if mismatch_msg:
            st.warning(mismatch_msg)

        btn_search = st.button("Vyhledat aktuální výzvy", type="primary")

        st.caption("Vzorové příklady projektových záměrů:")
        t_col1, t_col2, t_col3 = st.columns(3)
        with t_col1:
            st.button(
                QUICK_TEMPLATES["obec_ms"]["button_label"],
                on_click=apply_quick_template,
                args=("obec_ms",),
                use_container_width=True,
                type="secondary",
            )
        with t_col2:
            st.button(
                QUICK_TEMPLATES["firma_fve"]["button_label"],
                on_click=apply_quick_template,
                args=("firma_fve",),
                use_container_width=True,
                type="secondary",
            )
        with t_col3:
            st.button(
                QUICK_TEMPLATES["spolek_sport"]["button_label"],
                on_click=apply_quick_template,
                args=("spolek_sport",),
                use_container_width=True,
                type="secondary",
            )

    # --- NAČTENÍ POSLEDNÍHO BĚHU ---
    report_json_path = Path("output/report.json")
    if "results" not in st.session_state:
        if report_json_path.exists():
            try:
                with open(report_json_path, "r", encoding="utf-8") as f:
                    raw_data = json.load(f)
                loaded_items = [VyhodnoceniVyzvy.model_validate(item) for item in raw_data]
                for item in loaded_items:
                    if not is_valid_new_call(item):
                        item.is_new = False
                st.session_state["results"] = sort_results(loaded_items)
                logger.info(f"Načteny předchozí výsledky z {report_json_path}")
            except Exception as e:
                logger.warning(f"Nepodařilo se načíst {report_json_path}: {e}")
                st.session_state["results"] = []
        else:
            st.session_state["results"] = []

    # --- PRŮBĚH A UKLÁDÁNÍ ---
    if btn_search:
        effective_zamer_text = build_effective_zamer_text(
            zamer_text=zamer_text,
            typ_subjektu=selected_subjekt,
            velikost_podniku=velikost_podniku,
        )
        profil = ZadatelProfil(
            typ_subjektu=selected_subjekt,
            kraj=selected_kraj,
            nuts2=nuts2_val,
            pocet_obyvatel=pocet_obyvatel,
            zamer_text=effective_zamer_text,
            orientacni_rozpocet_czk=orientacni_rozpocet_czk,
            orp=orp_val,
            mas=mas_val,
        )

        with st.status("Vyhledávám a vyhodnocuji dotační výzvy...", expanded=True) as status:
            st.write("**Krok 1: Vyhledávání dotačních výzev...**")
            kandidati = search_dotacni_vyzvy(profil)
            st.write(f"Nalezeno kandidátů: {len(kandidati)}")

            evaluations = []
            had_previous_run = has_previous_evaluations()
            for idx, kand in enumerate(kandidati, 1):
                is_url_new = not is_known_url(kand.url)
                cached = get_evaluation(kand.url) if not force_refresh else None

                if cached:
                    st.write(f"**Krok 2 a 3: Načtení z databázové cache** [{idx}/{len(kandidati)}]: {kand.nazev}")
                    eval_res = VyhodnoceniVyzvy.model_validate(cached)
                    eval_res.is_new = False
                else:
                    st.write(f"**Krok 2: Stahování obsahu** [{idx}/{len(kandidati)}]: {kand.nazev}")
                    stazeny_text, pdf_links = fetch_page_content(kand.url) if kand.url else (None, [])

                    st.write(f"**Krok 3: Vyhodnocení oprávněnosti** [{idx}/{len(kandidati)}]: {kand.nazev}")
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

            sorted_evals = sort_results(evaluations)

            # Uložení výsledků do output/report.json a output/report.md
            out_dir = Path("output")
            out_dir.mkdir(exist_ok=True)

            json_out = out_dir / "report.json"
            with open(json_out, "w", encoding="utf-8") as f:
                json.dump([e.model_dump() for e in sorted_evals], f, ensure_ascii=False, indent=2)

            md_out = out_dir / "report.md"
            generate_markdown_report(profil, sorted_evals, md_out)

            st.session_state["results"] = sorted_evals
            status.update(label="Vyhledávání a vyhodnocení dokončeno.", state="complete", expanded=False)

    # --- ZOBRAZENÍ VÝSLEDKŮ ---
    raw_results: list[VyhodnoceniVyzvy] = st.session_state.get("results", [])
    # Uzavřené výzvy jsou z výběru úplně vyřazeny
    active_results: list[VyhodnoceniVyzvy] = filter_active_calls(sort_results(raw_results))

    if active_results:
        for item in active_results:
            if not is_valid_new_call(item):
                item.is_new = False

        st.subheader("Přehled vyhlášených a připravovaných výzev")

        # 4 vzdušné bílé karty souhrnných metrik aktivních výzev
        metrics = compute_summary_metrics(active_results)
        st.markdown(render_summary_metrics_html(metrics), unsafe_allow_html=True)

        # Filtrační lišta ve stylu Enovation (Stav programu: Vyhlášené / Připravované) bez uzavřených výzev
        col_stav, col_opr, col_download = st.columns([2.2, 1.8, 1.0])

        with col_stav:
            stav_filter_keys = list(STAV_FILTER_OPTIONS.keys())
            selected_stav_filter = st.radio(
                "Stav dotačního programu",
                stav_filter_keys,
                format_func=lambda k: STAV_FILTER_OPTIONS.get(k, k),
                horizontal=True,
                key="stav_filter_radio",
            )

        with col_opr:
            only_eligible = st.checkbox(
                "Zobrazit pouze vhodné pro záměr (Splňuje / S podmínkou)",
                value=False,
            )
            only_new_or_urgent = st.checkbox("Pouze nové nebo končící výzvy", value=False)

        with col_download:
            md_path = Path("output/report.md")
            md_content = ""
            if md_path.exists():
                try:
                    with open(md_path, "r", encoding="utf-8") as f:
                        md_content = f.read()
                except Exception as e:
                    logger.warning(f"Chyba při čtení Markdown reportu: {e}")

            st.download_button(
                label="Stáhnout report (.md)",
                data=md_content.encode("utf-8") if md_content else b"",
                file_name="report.md",
                mime="text/markdown",
                disabled=not bool(md_content),
                use_container_width=True,
            )

        st.subheader("Výběr dotačních výzev")

        filtered_results = filter_calls_by_criteria(
            active_results,
            stav_filter=selected_stav_filter,
            only_eligible=only_eligible,
            only_new_or_urgent=only_new_or_urgent,
        )

        if not filtered_results:
            st.info("Žádné vyhlášené ani připravované výzvy neodpovídají zvoleným filtrům.")
        else:
            for idx, r in enumerate(filtered_results, 1):
                card_title = format_card_header(r)
                should_expand = (
                    idx == 1
                    and r.opravnenost in ("SPLNUJE", "MOZNA_S_PODMINKOU")
                )

                with st.container(border=True):
                    # Obdélníček dotačního titulu po vzoru Enovation
                    st.markdown(render_enovation_card_summary_html(r), unsafe_allow_html=True)

                    # Jednotlivé rozkliknutí detailu s vertikálním rozpadem pod sebe
                    with st.expander(f"Rozkliknout detail výzvy: {card_title}", expanded=should_expand):
                        if r.rizika_a_podminky:
                            for riziko in r.rizika_a_podminky:
                                if "rozpor" in riziko.lower():
                                    st.warning(riziko)
                        st.markdown(render_call_detail_vertical_html(r), unsafe_allow_html=True)


if __name__ == "__main__":
    main()
