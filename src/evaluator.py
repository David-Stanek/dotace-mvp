import os
import json
import datetime
import logging
from typing import Optional
from google import genai
from google.genai import types

from src.models import ZadatelProfil, NalezenyKandidat, VyhodnoceniVyzvy, get_subjekt_label
from src.online_search import is_unspecified_region

logger = logging.getLogger(__name__)


def detect_subject_intent_mismatch(typ_subjektu: str, zamer_text: str) -> Optional[str]:
    """
    Pomocná deterministická kontrola zjevného rozporu mezi vybraným typem subjektu
    a textem projektového záměru. Vrací varovnou zprávu nebo None.
    """
    if not typ_subjektu or typ_subjektu == "neurceno" or not zamer_text:
        return None

    text_lower = zamer_text.lower()
    subjekt_label = get_subjekt_label(typ_subjektu)

    if typ_subjektu in ("obec", "dobrovolny_svazek_obci", "kraj"):
        if any(kw in text_lower for kw in ("s.r.o.", "a.s.", "naše firma", "nase firma", "výrobní firma", "jsme msp", "podnikatelský záměr firmy")):
            return (
                f"POZOR – Rozpor typu subjektu a záměru: V profilu je zvolen subjekt „{subjekt_label}“, "
                "ale text záměru popisuje projekt obchodní společnosti / podniku."
            )
        if any(kw in text_lower for kw in ("můj rodinný dům", "muj rodinny dum", "vlastní rodinný dům", "pro naši domácnost", "jako fyzická osoba")):
            return (
                f"POZOR – Rozpor typu subjektu a záměru: V profilu je zvolen subjekt „{subjekt_label}“, "
                "ale text záměru popisuje projekt pro rodinný dům / domácnost fyzické osoby."
            )

    if typ_subjektu in ("MSP", "velky_podnik", "OSVC"):
        if any(kw in text_lower for kw in ("naše obec ", "nase obec ", "obecní úřad", "obecni urad", "mateřská škola zřizovaná obcí", "jako obec žádáme")):
            return (
                f"POZOR – Rozpor typu subjektu a záměru: V profilu je zvolen subjekt „{subjekt_label}“, "
                "ale text záměru popisuje projekt obce / veřejné samosprávy."
            )
        if any(kw in text_lower for kw in ("můj rodinný dům", "muj rodinny dum", "pro naši domácnost", "nepodnikající fyzická osoba")):
            return (
                f"POZOR – Rozpor typu subjektu a záměru: V profilu je zvolen subjekt „{subjekt_label}“, "
                "ale text záměru popisuje soukromou domácnost / rodinný dům."
            )

    if typ_subjektu == "fyzicka_osoba":
        if any(kw in text_lower for kw in ("s.r.o.", "a.s.", "průmyslová hala", "výrobní linka", "obecní úřad", "naše obec ")):
            return (
                f"POZOR – Rozpor typu subjektu a záměru: V profilu je zvolen subjekt „{subjekt_label}“, "
                "ale text záměru zmiňuje firmu nebo obec."
            )

    return None


def evaluate_kandidat(
    profil: ZadatelProfil,
    kandidat: NalezenyKandidat,
    stazeny_text: Optional[str] = None,
    client: Optional[genai.Client] = None,
) -> VyhodnoceniVyzvy:
    """
    Vyhodnotí nárok a shodu žadatele pro daného kandidáta výzvy.
    Používá gemini-3.6-flash se Pydantic Structured Output bez vyhledávacího nástroje.
    """
    if client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY není nastaven v prostředí / .env")
        client = genai.Client(api_key=api_key)

    today_str = datetime.date.today().isoformat()
    zdroj_overen = stazeny_text is not None and len(stazeny_text.strip()) > 0

    obsah_stranky = stazeny_text if zdroj_overen else "Obsah se nepodařilo přímo stáhnout. Použij pouze informace z vyhledávání."

    subjekt_label = get_subjekt_label(profil.typ_subjektu)
    profil_lines = [
        f"- Typ subjektu (právní forma): {subjekt_label} (kód: {profil.typ_subjektu})",
        f"- Kraj: {profil.kraj} (NUTS 2: {profil.nuts2})",
    ]
    if profil.pocet_obyvatel is not None:
        profil_lines.append(f"- Počet obyvatel: {profil.pocet_obyvatel}")
    if profil.orientacni_rozpocet_czk is not None:
        profil_lines.append(f"- Orientační rozpočet: {profil.orientacni_rozpocet_czk} Kč")
    if profil.orp:
        profil_lines.append(f"- ORP: {profil.orp}")
    if profil.mas:
        profil_lines.append(f"- MAS: {profil.mas}")
    profil_lines.append(f"- Projektový záměr: {profil.zamer_text}")
    profil_block = "\n".join(profil_lines)

    if profil.typ_subjektu == "neurceno":
        pravidlo_subjektu = (
            "   - Uživatel zvolil typ subjektu `neurceno` (Neurčeno – odvodit z textu).\n"
            "   - Nejprve z textu `Projektový záměr` odvoď nejpravděpodobnější typ žadatele "
            "(např. obec, malý a střední podnik – MSP, škola / příspěvková organizace, NNO / spolek, "
            "fyzická osoba / domácnost, SVJ, zemědělec, výzkumná organizace).\n"
            "   - Oprávněnost žadatele ve výzvě posuď vůči tomuto odvozenému typu subjektu.\n"
            "   - V poli `duvod_shody` VŽDY explicitně uveď na začátku: "
            "\"Vyhodnoceno pro odvozený typ subjektu: [název odvozeného subjektu].\""
        )
    else:
        pravidlo_subjektu = (
            f"   - Uživatel pevně zvolil konkrétní typ subjektu: `{subjekt_label}` (`{profil.typ_subjektu}`).\n"
            f"   - Tento zvolený `typ_subjektu` MÁ PŘEDNOST jako hlavní filtr pro vyhodnocení oprávněnosti žadatele! "
            f"Pokud výzva neumožňuje žádat subjektu `{subjekt_label}`, NASTAV `opravnenost=\"NESPLNUJE\"`.\n"
            f"   - KONTROLA ROZPORU: Pokud text v `Projektový záměr` zjevně odporuje zvolenému typu subjektu `{subjekt_label}`, "
            "VÝSLOVNĚ na tento rozpor upozorni v poli `rizika_a_podminky` (začni položku textem \"POZOR – Rozpor typu subjektu a záměru: ...\")."
        )

    if is_unspecified_region(profil.kraj):
        pravidlo_kraje = (
            "   - Uživatel zvolil `Celá ČR (bez omezení kraje)`. Regionální filtr neuplatňuj striktně (nastav `uzemni_soulad=True`), "
            "ALE pokud má výzva jakékoliv územní omezení (např. jen mimo Hl. m. Prahu, pouze pro uhelné kraje v OP ST, "
            "nebo jen pro obce do určité velikosti), povinně toto územní omezení vypiš do pole `rizika_a_podminky`."
        )
    else:
        pravidlo_kraje = (
            f"   - Žadatel realizuje projekt v kraji: `{profil.kraj}` (NUTS 2: `{profil.nuts2}`).\n"
            "   - Pokud je výzva omezena na jiné území (např. pouze mimo Hl. m. Prahu a žadatel je z Prahy, "
            "nebo pouze pro uhelné kraje Karlovarský, Ústecký, Moravskoslezský v rámci OP ST a žadatel je z jiného kraje), "
            "NASTAV `uzemni_soulad=False` a `opravnenost=\"NESPLNUJE\"`."
        )

    obec_limit_note = (
        f"- Pokud výzva omezuje velikost obce (např. pouze obcím do 3 000 obyvatel) a žadatel má {profil.pocet_obyvatel} obyvatel, pečlivě zkontroluj splnění limitu."
        if profil.pocet_obyvatel is not None
        else "- Pokud výzva omezuje velikost obce nebo specifický typ příjemce, uveď tuto podmínku v `rizika_a_podminky`."
    )

    prompt = f"""
Jsi přísný dotační auditor a poradce posuzující české a evropské dotační výzvy všech typů (EU fondy, národní programy, krajské a sektorové dotace).
Dnešní datum je: {today_str}.

PROFIL ŽADATELE:
{profil_block}

INFORMACE O VÝZVĚ:
- Název: {kandidat.nazev}
- Program: {kandidat.program}
- URL: {kandidat.url}
- Odhadované datum ukončení: {kandidat.datum_ukonceni or 'Neuvedeno'}
- Odhadovaná alokace: {kandidat.alokace_vyzvy or 'Neuvedeno'}
- Popis: {kandidat.strucny_popis_z_vyhledavani}
- Přílohy z vyhledávání: {', '.join(kandidat.seznam_priloh) if kandidat.seznam_priloh else 'Neuvedeno'}

DETAILNÍ OBSAH STRÁNKY A STAŽENÝCH PDF PRAVIDEL/PŘÍLOH VÝZVY:
---
{obsah_stranky[:40000]}
---

PŘÍSNÁ PRAVIDLA POSUZOVÁNÍ (Oprávněnost, Typ subjektu a Územní soulad):
1. TYP SUBJEKTU (PRÁVNÍ FORMA) VS. TEXT ZÁMĚRU:
{pravidlo_subjektu}
2. KATEGORIE REGIONU A ÚZEMNÍ SOULAD:
{pravidlo_kraje}
   {obec_limit_note}
3. TERMÍN UZÁVĚRKY (datum_ukonceni):
   - Pokud příjem žádostí vypršel k dnešnímu datu ({today_str}), nastav `stav_vyzvy="UZAVRENA"` a `opravnenost="NESPLNUJE"`.
4. VĚCNÝ SOULAD ZÁMĚRU:
   - Posuď, zda podporované aktivity výzvy skutečně odpovídají věcnému zaměření v poli `Projektový záměr`.
5. VYŽADOVANÉ DETAILNÍ ÚDAJE VÝSTUPU:
   - `mira_podpory`: Míra dotace v % (např. "85 %" nebo "až 50 %").
   - `min_vyse_dotace`: Minimální výše dotace na projekt (např. "500 000 Kč" nebo "Není stanoveno").
   - `max_vyse_dotace`: Maximální výše dotace na projekt (např. "30 000 000 Kč").
   - `pripravenost_projektu`: Požadovaný stupeň připravenosti (např. "Stavební povolení", "Energetický posudek", "Podnikatelský záměr", "Položkový rozpočet").
   - `citace_z_textu_vyzvy`: PŘÍMÁ CITACE KLÍČOVÉ PASÁŽE z textu výzvy/PDF pravidel zdůvodňující oprávněnost nebo podmínky.
   - `seznam_priloh`: Kompletní výčet povinných příloh k žádosti.
   - `rizika_a_podminky`: Výčet konkrétních rizik, podmínek, územních omezení a případného rozporu mezi zvoleným typem subjektu a textem záměru.

Odpověz striktně ve formátu Pydantic schématu VyhodnoceniVyzvy.
"""

    mismatch_warning = detect_subject_intent_mismatch(profil.typ_subjektu, profil.zamer_text)

    try:
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=VyhodnoceniVyzvy,
                temperature=0.1,
            )
        )

        result_json = json.loads(response.text)
        vyhodnoceni = VyhodnoceniVyzvy.model_validate(result_json)
        vyhodnoceni.zdroj_overen_primym_stazenim = zdroj_overen

        if mismatch_warning and not any("rozpor" in r.lower() for r in vyhodnoceni.rizika_a_podminky):
            vyhodnoceni.rizika_a_podminky.insert(0, mismatch_warning)

        return vyhodnoceni

    except Exception as e:
        logger.error(f"Chyba při vyhodnocování kandidáta {kandidat.nazev}: {e}")
        rizika = [f"Chyba vyhodnocení: {str(e)}", "Zdroj nebyl ověřen"]
        if mismatch_warning:
            rizika.insert(0, mismatch_warning)
        return VyhodnoceniVyzvy(
            vyzva_nazev=kandidat.nazev,
            program=kandidat.program,
            url=kandidat.url,
            stav_vyzvy="NEJISTE",
            datum_ukonceni=None,
            opravnenost="MOZNA_S_PODMINKOU",
            uzemni_soulad=True,
            mira_podpory=None,
            duvod_shody="Chyba při podrobném vyhodnocení výzvy skrze LLM.",
            rizika_a_podminky=rizika,
            zdroj_overen_primym_stazenim=zdroj_overen,
        )
