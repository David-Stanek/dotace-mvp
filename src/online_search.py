import os
import datetime
import logging
import json
import re
from typing import List, Optional
from urllib.parse import urlparse
from google import genai
from google.genai import types

from src.models import ZadatelProfil, NalezenyKandidat, get_subjekt_label, KRAJ_CELA_CR
from src.web_fetcher import check_url_working

logger = logging.getLogger(__name__)

# Katalog oficiálních dotačních portálů v ČR podle oblastí
PORTALS_BY_CATEGORY: dict[str, list[str]] = {
    "obecne_eu": [
        "dotaceeu.cz", "irop.gov.cz", "opzp.cz", "sfzp.cz", "npobnova.cz", "opst.cz"
    ],
    "podnikani_inovace": [
        "optak.gov.cz", "agentura-api.org", "mpo.gov.cz", "nrb.cz", "tacr.cz", "czechinvest.gov.cz"
    ],
    "obce_regionalni_rozvoj": [
        "mmr.gov.cz", "sfpi.cz", "irop.gov.cz", "dotaceeu.cz", "sfzp.cz", "opzp.cz"
    ],
    "doprava": [
        "opd.cz", "sfdi.cz", "md.gov.cz", "irop.gov.cz"
    ],
    "domacnosti_bydleni": [
        "novazelenausporam.cz", "sfzp.cz", "sfpi.cz", "irop.gov.cz"
    ],
    "zemedelstvi_venkov": [
        "szif.gov.cz", "mze.gov.cz", "oprybarstvi.cz"
    ],
    "vzdelavani_vyzkum": [
        "opjak.cz", "msmt.gov.cz", "tacr.cz", "dzs.cz"
    ],
    "socialni_zdravotnictvi": [
        "esfcr.cz", "mpsv.cz", "mzd.gov.cz", "irop.gov.cz"
    ],
    "kultura_sport": [
        "mk.gov.cz", "nsa.gov.cz"
    ],
    "digitalizace_bezpecnost": [
        "dia.gov.cz", "mv.gov.cz"
    ],
}

# Oficiální weby krajů pro krajské dotační programy
KRAJ_PORTALS: dict[str, str] = {
    "Hlavní město Praha": "praha.eu",
    "Středočeský kraj": "stredoceskykraj.cz",
    "Jihočeský kraj": "kraj-jihocesky.cz",
    "Plzeňský kraj": "plzensky-kraj.cz",
    "Karlovarský kraj": "kr-karlovarsky.cz",
    "Ústecký kraj": "kr-ustecky.cz",
    "Liberecký kraj": "kraj-lbc.cz",
    "Královéhradecký kraj": "khk.cz",
    "Pardubický kraj": "pardubickykraj.cz",
    "Kraj Vysočina": "kr-vysocina.cz",
    "Jihomoravský kraj": "jmk.cz",
    "Olomoucký kraj": "olkraj.cz",
    "Zlínský kraj": "zlinskykraj.cz",
    "Moravskoslezský kraj": "msk.cz",
}

PRIMARY_DOMAINS = list(dict.fromkeys(
    domain
    for domains in PORTALS_BY_CATEGORY.values()
    for domain in domains
))


def is_unspecified_region(kraj: Optional[str]) -> bool:
    """Zjistí, zda uživatel zvolil celostátní vyhledávání bez omezení na konkrétní kraj."""
    if not kraj:
        return True
    norm = kraj.strip().lower()
    return "celá čr" in norm or "neurčeno" in norm or "neurceno" in norm


def select_target_domains(profil: ZadatelProfil) -> list[str]:
    """
    Dynamicky vybere nejrelevantnější dotační portály podle kombinace
    typu subjektu, tématu projektového záměru a kraje.
    """
    selected: list[str] = []

    def add_domains(cat_or_list):
        items = PORTALS_BY_CATEGORY.get(cat_or_list, []) if isinstance(cat_or_list, str) else cat_or_list
        for d in items:
            if d and d not in selected:
                selected.append(d)

    subjekt = (profil.typ_subjektu or "neurceno").strip()
    zamer_lower = (profil.zamer_text or "").lower()

    if subjekt in ("MSP", "velky_podnik", "OSVC"):
        add_domains("podnikani_inovace")
        add_domains(["sfzp.cz", "npobnova.cz", "dotaceeu.cz", "esfcr.cz"])
    elif subjekt in ("obec", "dobrovolny_svazek_obci", "kraj"):
        add_domains(["dotaceeu.cz", "irop.gov.cz", "mmr.gov.cz", "sfzp.cz", "opzp.cz", "sfpi.cz", "npobnova.cz", "sfdi.cz"])
    elif subjekt == "skola_prispevkova":
        add_domains("vzdelavani_vyzkum")
        add_domains(["irop.gov.cz", "opzp.cz", "sfzp.cz", "npobnova.cz", "dotaceeu.cz"])
    elif subjekt == "NNO":
        add_domains("socialni_zdravotnictvi")
        add_domains("kultura_sport")
        add_domains(["dotaceeu.cz", "irop.gov.cz", "opjak.cz", "msmt.gov.cz", "opzp.cz", "sfzp.cz"])
    elif subjekt == "fyzicka_osoba":
        add_domains("domacnosti_bydleni")
        add_domains(["mpsv.cz", "esfcr.cz"])
    elif subjekt == "SVJ_bytove_druzstvo":
        add_domains("domacnosti_bydleni")
        add_domains(["mmr.gov.cz", "dotaceeu.cz"])
    elif subjekt == "zemedelec":
        add_domains("zemedelstvi_venkov")
        add_domains(["sfzp.cz", "opzp.cz", "optak.gov.cz", "nrb.cz"])
    elif subjekt == "vyzkumna_organizace":
        add_domains("vzdelavani_vyzkum")
        add_domains(["optak.gov.cz", "agentura-api.org", "mpo.gov.cz", "dotaceeu.cz"])

    if any(k in zamer_lower for k in ("doprav", "silnic", "cyklostez", "chodník", "chodnik", "železnic", "zeleznic", "most", "parkovišt", "terminál", "mobilita", "bezbariér")):
        add_domains("doprava")
    if any(k in zamer_lower for k in ("fve", "fotovolta", "energ", "zateplen", "tepelné čerpadlo", "tepelne cerpadlo", "úspor", "uspor", "voda", "kanalizac", "čov", "odpad", "klima", "zeleň", "zelen", "biodiverzit")):
        add_domains(["sfzp.cz", "opzp.cz", "novazelenausporam.cz", "optak.gov.cz", "mpo.gov.cz"])
    if any(k in zamer_lower for k in ("škol", "skol", "mš", "zš", "učebn", "ucebn", "vzděláv", "vzdelav", "výuk", "vyuk", "šablon", "sablon")):
        add_domains("vzdelavani_vyzkum")
        add_domains(["irop.gov.cz", "mmr.gov.cz"])
    if any(k in zamer_lower for k in ("podnik", "firm", "s.r.o.", "a.s.", "výrob", "vyrob", "stroj", "technolog", "inovac", "automatiz", "digitaliz", "robot")):
        add_domains("podnikani_inovace")
    if any(k in zamer_lower for k in ("zeměděl", "zemedel", "farm", "les", "rybník", "rybnik", "rybář", "chov", "půd", "mas ", "leader", "venkov")):
        add_domains("zemedelstvi_venkov")
    if any(k in zamer_lower for k in ("sociál", "social", "pečovatel", "pecovatel", "domov", "senior", "zdravot", "ordinac", "nemocnic", "zaměstnan", "zamestnan")):
        add_domains("socialni_zdravotnictvi")
    if any(k in zamer_lower for k in ("sport", "hřišt", "hrist", "tělocvič", "telocvic", "kabin", "stadion", "klub")):
        add_domains(["nsa.gov.cz", "mmr.gov.cz", "msmt.gov.cz"])
    if any(k in zamer_lower for k in ("kultur", "památk", "pamatk", "muze", "knihovn", "divadl", "kreativ", "komunit")):
        add_domains(["mk.gov.cz", "irop.gov.cz", "mmr.gov.cz", "npobnova.cz"])
    if any(k in zamer_lower for k in ("rodinný dům", "rodinny dum", "byt", "bydlen", "domácnost", "domacnost", "svj", "družstv")):
        add_domains("domacnosti_bydleni")
    if any(k in zamer_lower for k in ("hasič", "hasic", "jsdh", "zbrojnic", "kyber", "egovernment", "it systém")):
        add_domains("digitalizace_bezpecnost")
        add_domains(["irop.gov.cz"])

    if profil.kraj in ("Karlovarský kraj", "Ústecký kraj", "Moravskoslezský kraj") or is_unspecified_region(profil.kraj):
        if "opst.cz" not in selected and subjekt in ("obec", "kraj", "MSP", "skola_prispevkova", "vyzkumna_organizace", "neurceno"):
            add_domains(["opst.cz"])

    if not selected:
        add_domains("obecne_eu")
        add_domains(["optak.gov.cz", "mmr.gov.cz", "opd.cz", "opjak.cz", "esfcr.cz", "szif.gov.cz", "novazelenausporam.cz"])

    if not is_unspecified_region(profil.kraj):
        kraj_domain = KRAJ_PORTALS.get(profil.kraj)
        if kraj_domain and kraj_domain not in selected:
            selected.append(kraj_domain)

    if "dotaceeu.cz" not in selected:
        selected.append("dotaceeu.cz")

    return selected


def extract_grounding_urls(response) -> list[dict]:
    sources = []
    try:
        if not response.candidates:
            return sources
        candidate = response.candidates[0]
        metadata = getattr(candidate, "grounding_metadata", None)
        if not metadata:
            return sources

        chunks = getattr(metadata, "grounding_chunks", None) or []
        for chunk in chunks:
            web = getattr(chunk, "web", None)
            if web:
                uri = getattr(web, "uri", None)
                title = getattr(web, "title", None) or uri
                if uri:
                    sources.append({"url": uri, "title": title})
    except Exception as e:
        logger.warning(f"Chyba při extrakci grounding metadata: {e}")
    return sources


def select_best_working_url(proposed_url: str, grounding_sources: list[dict]) -> str:
    """Vybere nejpřesnější funkční URL adresu výzvy (vrací status <400)."""
    if proposed_url and proposed_url.startswith("http") and check_url_working(proposed_url):
        return proposed_url

    if proposed_url:
        parsed_prop = urlparse(proposed_url)
        for g in grounding_sources:
            g_url = g["url"]
            g_parsed = urlparse(g_url)
            if parsed_prop.netloc and (parsed_prop.netloc in g_parsed.netloc or g_parsed.netloc in parsed_prop.netloc):
                if check_url_working(g_url):
                    return g_url

    for g in grounding_sources:
        if check_url_working(g["url"]):
            return g["url"]

    return proposed_url or (grounding_sources[0]["url"] if grounding_sources else "")


def search_dotacni_vyzvy(
    profil: ZadatelProfil,
    client: Optional[genai.Client] = None,
    max_kandidatu: int = 10
) -> List[NalezenyKandidat]:
    if client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY není nastaven v prostředí / .env")
        client = genai.Client(api_key=api_key)

    today_str = datetime.date.today().isoformat()
    target_domains = select_target_domains(profil)
    domains_str = ", ".join(target_domains)

    obec_info = f", Počet obyvatel: {profil.pocet_obyvatel}" if profil.pocet_obyvatel is not None else ""
    rozpocet_info = f", Orientační rozpočet: {profil.orientacni_rozpocet_czk} Kč" if profil.orientacni_rozpocet_czk is not None else ""
    orp_info = f", ORP: {profil.orp}" if profil.orp else ""
    mas_info = f", MAS: {profil.mas}" if profil.mas else ""

    if profil.typ_subjektu == "neurceno":
        subjekt_instruction = (
            "Typ subjektu není předem zadán (neurceno). Nejprve přímo z popisu záměru odvoď "
            "nejpravděpodobnější typ žadatele (např. obec, MSP/podnik, škola, NNO/spolek, domácnost, zemědělec) "
            "a vyhledej dotační výzvy určené pro tento odvozený typ žadatele."
        )
        subjekt_display = "Neurčeno (odvodit z textu záměru)"
    else:
        subjekt_label = get_subjekt_label(profil.typ_subjektu)
        subjekt_instruction = (
            f"Hlavním filtrem oprávněného žadatele je zvolený typ subjektu: {subjekt_label} ({profil.typ_subjektu}). "
            f"Hledej přednostně výzvy, kde je {subjekt_label} oprávněným žadatelem."
        )
        subjekt_display = f"{subjekt_label} ({profil.typ_subjektu})"

    if is_unspecified_region(profil.kraj):
        kraj_display = "Celá ČR (bez omezení na konkrétní kraj)"
        kraj_portal_note = "a relevantní národní či krajské dotační portály"
    else:
        kraj_display = f"{profil.kraj} (NUTS 2: {profil.nuts2})"
        kraj_portal_note = f"a krajský dotační portál pro {profil.kraj}"

    prompt = f"""
Jsi univerzální dotační poradce a expert na české i evropské dotace (fondy EU, OP TAK, IROP, OPŽP, OP Doprava, OP JAK, OPZ+, OP ST, NPO, Modernizační fond, NZÚ, SZIF, národní, rezortní a krajské dotační programy).
Dnešní datum: {today_str}.

Vyhledej VYHLÁŠENÉ (aktuálně otevřené) nebo PŘIPRAVOVANÉ (plánované / avizované v harmonogramu) dotační výzvy v ČR pro následující zadání:
- Typ subjektu: {subjekt_display}
- Lokalita / Kraj: {kraj_display}{obec_info}{rozpocet_info}{orp_info}{mas_info}
- Projektový záměr: {profil.zamer_text}

PRAVIDLO PRO TYP SUBJEKTU:
{subjekt_instruction}

Prohledej přednostně tyto relevantní oficiální portály: {domains_str} {kraj_portal_note}.

POŽADAVKY:
1. VYHLEDEJ REÁLNÉ PODSTRÁNKY KONKRÉTNÍCH VÝZEV A OVĚŘ, ŽE JDE O EXISTUJÍCÍ FUNKČNÍ ODKAZY!
2. ZAMĚŘ SE VÝHRADNĚ NA VÝZVY, KTERÉ JSOU AKTUÁLNĚ VYHLÁŠENÉ (OTEVŘENÉ) NEBO PŘIPRAVOVANÉ (PLÁNOVANÉ). NEVRACEJ JIŽ UZAVŘENÉ VÝZVY Z MINULÝCH LET!
3. POVINNĚ ZJISTI DATUM UKONČENÍ PŘÍJMU ŽÁDOSTÍ NEBO PŘEDPOKLÁDANÝ TERMÍN VYHLÁŠENÍ (datum_ukonceni) a CELKOVOU ALOKACI (alokace_vyzvy).
4. EXTRAHUJ SEZNAM POŽADOVANÝCH PŘÍLOH K ŽÁDOSTI (seznam_priloh: např. rozpočet, projektová dokumentace, energetický posudek, doklad o vlastnictví).

Vrať JSON pole objektů s klíči: nazev, program, url, datum_ukonceni, alokace_vyzvy, strucny_popis_z_vyhledavani, seznam_priloh (pole str).
Vrať POUZE platné JSON pole bez okolního textu.
"""

    logger.info(f"Spouštím živé vyhledávání dotačních výzev k datu {today_str} (domény: {domains_str})...")

    try:
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.2,
            )
        )
    except Exception as e:
        logger.error(f"Chyba při volání Gemini vyhledávání: {e}")
        return []

    grounding_sources = extract_grounding_urls(response)
    text_resp = response.text or ""
    kandidati: List[NalezenyKandidat] = []

    json_match = re.search(r"\[.*\]", text_resp, re.DOTALL)
    if json_match:
        try:
            raw_list = json.loads(json_match.group(0))
            for item in raw_list:
                if isinstance(item, dict) and "nazev" in item:
                    proposed_url = item.get("url", "").strip()
                    best_working_url = select_best_working_url(proposed_url, grounding_sources)

                    prilohy = item.get("seznam_priloh", [])
                    if isinstance(prilohy, str):
                        prilohy = [prilohy]

                    kandidati.append(
                        NalezenyKandidat(
                            nazev=item.get("nazev", "Neznámá výzva"),
                            program=item.get("program", "Dotační program"),
                            url=best_working_url,
                            datum_ukonceni=item.get("datum_ukonceni"),
                            alokace_vyzvy=item.get("alokace_vyzvy"),
                            strucny_popis_z_vyhledavani=item.get("strucny_popis_z_vyhledavani", ""),
                            seznam_priloh=prilohy
                        )
                    )
        except Exception as parse_err:
            logger.warning(f"Chyba při parsování JSON odpovědi vyhledávání: {parse_err}")

    if not kandidati and grounding_sources:
        for idx, src in enumerate(grounding_sources[:max_kandidatu]):
            w_url = select_best_working_url(src.get("url", ""), grounding_sources)
            kandidati.append(
                NalezenyKandidat(
                    nazev=src.get("title") or f"Výzva {idx+1}",
                    program="Dotační výzva",
                    url=w_url,
                    strucny_popis_z_vyhledavani="Vyhledáno přes Google Search Grounding.",
                    seznam_priloh=[]
                )
            )

    seen_urls = set()
    unique = []
    for k in kandidati:
        if k.url and k.url not in seen_urls:
            seen_urls.add(k.url)
            unique.append(k)

    return unique[:max_kandidatu]
