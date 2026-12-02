from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

SUBJEKT_LABELS: dict[str, str] = {
    "neurceno": "Neurčeno (odvodit z textu)",
    "obec": "Obec nebo město",
    "dobrovolny_svazek_obci": "Dobrovolný svazek obcí",
    "kraj": "Kraj",
    "skola_prispevkova": "Škola nebo příspěvková organizace",
    "MSP": "Malý a střední podnik (MSP)",
    "velky_podnik": "Velký podnik",
    "OSVC": "OSVČ nebo živnostník",
    "NNO": "Nezisková organizace, spolek nebo církev",
    "fyzicka_osoba": "Fyzická osoba nebo domácnost",
    "SVJ_bytove_druzstvo": "SVJ nebo bytové družstvo",
    "zemedelec": "Zemědělský podnikatel",
    "vyzkumna_organizace": "Vysoká škola nebo výzkumná organizace",
}

PODPOROVANE_SUBJEKTY = list(SUBJEKT_LABELS.keys())

KRAJ_CELA_CR = "Celá ČR (bez omezení kraje)"


def get_subjekt_label(typ_subjektu: str) -> str:
    """Vrátí čitelný český název typu subjektu bez podtržítek a pomlček."""
    return SUBJEKT_LABELS.get(typ_subjektu, typ_subjektu.replace("_", " "))


class ZadatelProfil(BaseModel):
    typ_subjektu: str = Field(
        default="neurceno",
        description=(
            "Typ žadatele: neurceno, obec, dobrovolny_svazek_obci, kraj, skola_prispevkova, "
            "MSP, velky_podnik, OSVC, NNO, fyzicka_osoba, SVJ_bytove_druzstvo, zemedelec, vyzkumna_organizace"
        ),
    )
    kraj: str = Field(
        default=KRAJ_CELA_CR,
        description="Kraj sídla/realizace nebo 'Celá ČR (bez omezení kraje)'",
    )
    nuts2: str = Field(
        default="Celá ČR",
        description="NUTS 2 region, např. Jihozápad nebo Celá ČR",
    )
    pocet_obyvatel: Optional[int] = Field(default=None, description="Počet obyvatel obce/města")
    zamer_text: str = Field(default="", description="Popis projektového záměru")
    orientacni_rozpocet_czk: Optional[int] = Field(default=None, description="Orientační rozpočet v CZK")
    orp: Optional[str] = Field(default=None, description="Obec s rozšířenou působností (ORP)")
    mas: Optional[str] = Field(default=None, description="Místní akční skupina (MAS)")


class NalezenyKandidat(BaseModel):
    nazev: str = Field(description="Název výzvy nebo dotačního programu")
    program: str = Field(description="Dotační program (např. IROP, OP TAK, OPŽP, OP Doprava, OP JAK, NPO, Krajské dotace)")
    url: str = Field(description="Ověřená funkční URL adresa výzvy")
    datum_ukonceni: Optional[str] = Field(default=None, description="Datum ukončení příjmu žádostí z vyhledávání")
    alokace_vyzvy: Optional[str] = Field(default=None, description="Alokace výzvy nebo finanční rámec")
    strucny_popis_z_vyhledavani: str = Field(description="Stručný popis výzvy získaný z vyhledávání")
    seznam_priloh: list[str] = Field(default_factory=list, description="Seznam potřebných příloh z vyhledávání")
    pdf_links: list[str] = Field(default_factory=list, description="Odkazy na PDF přílohy/pravidla na stránce")


class VyhodnoceniVyzvy(BaseModel):
    model_config = ConfigDict(extra="ignore")

    vyzva_nazev: str = Field(description="Název výzvy")
    program: str = Field(description="Dotační program")
    url: str = Field(description="Ověřená funkční detailní URL adresa výzvy")
    stav_vyzvy: Literal["OTEVRENA", "PLANOVANA", "UZAVRENA", "NEJISTE"] = Field(
        description="Stav výzvy k dnešnímu datu"
    )
    datum_ukonceni: Optional[str] = Field(
        default=None, description="Datum ukončení příjmu žádostí (NUTNÝ ÚDAJ, např. 31. 12. 2026)"
    )
    alokace_vyzvy: Optional[str] = Field(
        default=None, description="Celková alokace výzvy nebo finanční limity"
    )
    mira_podpory: Optional[str] = Field(
        default=None, description="Míra dotace v % (např. 85 % nebo až 90 %)"
    )
    min_vyse_dotace: Optional[str] = Field(
        default=None, description="Minimální výše dotace na projekt (např. 500 000 Kč nebo Není stanoveno)"
    )
    max_vyse_dotace: Optional[str] = Field(
        default=None, description="Maximální výše dotace na projekt (např. 30 000 000 Kč)"
    )
    pripravenost_projektu: str = Field(
        default="Neuvedeno", description="Požadovaný stupeň připravenosti (např. platné stavební povolení, studie proveditelnosti, projektová dokumentace)"
    )
    citace_z_textu_vyzvy: str = Field(
        default="", description="Klíčová přímá citace z textu výzvy/PDF zdůvodňující vyhodnocení"
    )
    opravnenost: Literal["SPLNUJE", "MOZNA_S_PODMINKOU", "NESPLNUJE"] = Field(
        description="Zda projekt může být podpořen: SPLNUJE, MOZNA_S_PODMINKOU, NESPLNUJE"
    )
    uzemni_soulad: bool = Field(
        description="Zda výzva platí pro zadaný kraj / NUTS 2 / typ regionu"
    )
    duvod_shody: str = Field(
        description="Zdůvodnění vyhodnocení oprávněnosti a způsobilosti (u režimu neurceno uvádí i odvozený typ subjektu)"
    )
    seznam_priloh: list[str] = Field(
        default_factory=list, description="Seznam požadovaných příloh k žádosti"
    )
    rizika_a_podminky: list[str] = Field(
        default_factory=list, description="Klíčová rizika, podmínky, územní omezení nebo upozornění na rozpor typu subjektu a záměru"
    )
    is_new: bool = Field(
        default=False, description="Zda se jedná o nově zjištěnou výzvu (při porovnání s DB)"
    )
    blizici_se_termin: bool = Field(
        default=False, description="Zda se blíží termín uzávěrky (např. do 30 dnů)"
    )
    zdroj_overen_primym_stazenim: bool = Field(
        default=False, description="Zda se podařilo přímo stáhnout a ověřit obsah výzvy a PDF příloh"
    )



