"""
Generátor PowerPoint prezentace (16:9) pro projekt Dotační kompas.
Vytvoří soubor output/prezentace_dotacni_kompas.pptx.
"""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# Barvy vizuální identity Dotační kompas
NAVY_PRIMARY = RGBColor(0x00, 0x4B, 0x87)     # #004B87 - hlavní modrá
NAVY_DARK = RGBColor(0x0A, 0x25, 0x40)        # #0A2540 - tmavý podklad titulního slidu
SKY_ACCENT = RGBColor(0x7D, 0xD3, 0xFC)       # #7DD3FC - světle modrý akcent
BLUE_LIGHT_BG = RGBColor(0xF0, 0xF7, 0xFF)    # #F0F7FF - jemné modré pozadí karet
GRAY_BG = RGBColor(0xF8, 0xFA, 0xFC)          # #F8FAFC - pozadí slidů
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)        # #0F172A - hlavní text
TEXT_MUTED = RGBColor(0x47, 0x55, 0x69)       # #475569 - vedlejší text
BORDER_LIGHT = RGBColor(0xCB, 0xD5, 0xE1)     # #CBD5E1 - rámečky

# Stavové barvy
GREEN_OK = RGBColor(0x16, 0xA3, 0x4A)         # #16A34A - SPLŇUJE
GREEN_BG = RGBColor(0xDC, 0xFC, 0xE7)
AMBER_WARN = RGBColor(0xD9, 0x77, 0x06)       # #D97706 - MOŽNÁ S PODMÍNKOU
AMBER_BG = RGBColor(0xFE, 0xF3, 0xC7)
RED_ERR = RGBColor(0xDC, 0x26, 0x26)          # #DC2626 - NESPLŇUJE
RED_BG = RGBColor(0xFE, 0xE2, 0xE2)

FONT_FAMILY = "Calibri"


def set_slide_background(slide, color: RGBColor):
    bg = slide.Shapes.AddShape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5)
    ) if hasattr(slide, "Shapes") else slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5)
    )
    bg.fill.solid()
    bg.fill.fore_color.rgb = color
    bg.line.fill.background()
    return bg


def add_header(slide, title_text: str, subtitle_text: str = "", slide_num: int = 1, total_slides: int = 10):
    set_slide_background(slide, GRAY_BG)

    # Horní barevná lišta
    top_bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12)
    )
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = NAVY_PRIMARY
    top_bar.line.fill.background()

    # Brand badge vpravo nahoře
    badge = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.8), Inches(0.35), Inches(1.95), Inches(0.38)
    )
    badge.fill.solid()
    badge.fill.fore_color.rgb = NAVY_PRIMARY
    badge.line.fill.background()
    tf_b = badge.text_frame
    tf_b.word_wrap = False
    p_b = tf_b.paragraphs[0]
    p_b.text = "DOTAČNÍ KOMPAS"
    p_b.alignment = PP_ALIGN.CENTER
    p_b.font.name = FONT_FAMILY
    p_b.font.size = Pt(10)
    p_b.font.bold = True
    p_b.font.color.rgb = WHITE

    # Nadpis slidu
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.3), Inches(10.0), Inches(0.95))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title_text
    p.font.name = FONT_FAMILY
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = NAVY_DARK

    if subtitle_text:
        p2 = tf.add_paragraph()
        p2.text = subtitle_text
        p2.font.name = FONT_FAMILY
        p2.font.size = Pt(13)
        p2.font.color.rgb = TEXT_MUTED

    # Oddělovací linka pod hlavičkou
    line = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.3), Inches(12.133), Inches(0.02)
    )
    line.fill.solid()
    line.fill.fore_color.rgb = BORDER_LIGHT
    line.line.fill.background()

    # Patička
    footer_tb = slide.shapes.add_textbox(Inches(0.6), Inches(7.05), Inches(12.133), Inches(0.35))
    ftf = footer_tb.text_frame
    fp = ftf.paragraphs[0]
    fp.text = f"Dotační kompas – Univerzální AI vyhledávač a evaluátor dotačních výzev v ČR   |   Slide {slide_num} / {total_slides}"
    fp.font.name = FONT_FAMILY
    fp.font.size = Pt(10)
    fp.font.color.rgb = TEXT_MUTED


def add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    bullets: list[str],
    bg_color: RGBColor = WHITE,
    border_color: RGBColor = BORDER_LIGHT,
    title_color: RGBColor = NAVY_PRIMARY,
    accent_bar_color: RGBColor | None = None,
    title_size: int = 16,
    body_size: int = 13,
):
    card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = bg_color
    card.line.color.rgb = border_color
    card.line.width = Pt(1.2)

    if accent_bar_color is not None:
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(0.1), Inches(height)
        )
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent_bar_color
        bar.line.fill.background()

    text_left = left + (0.24 if accent_bar_color else 0.18)
    text_width = width - (0.40 if accent_bar_color else 0.36)

    tb = slide.shapes.add_textbox(Inches(text_left), Inches(top + 0.14), Inches(text_width), Inches(height - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True

    p_title = tf.paragraphs[0]
    p_title.text = title
    p_title.font.name = FONT_FAMILY
    p_title.font.size = Pt(title_size)
    p_title.font.bold = True
    p_title.font.color.rgb = title_color
    p_title.space_after = Pt(8)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"•  {b}" if not b.startswith(("•", "✓", "▸", "1.", "2.", "3.")) else b
        p.font.name = FONT_FAMILY
        p.font.size = Pt(body_size)
        p.font.color.rgb = TEXT_DARK
        p.space_after = Pt(5)

    return card


def add_badge(slide, left: float, top: float, width: float, height: float, text: str, bg_color: RGBColor, text_color: RGBColor, font_size: int = 11):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shape.adjustments[0] = 0.25
    shape.fill.solid()
    shape.fill.fore_color.rgb = bg_color
    shape.line.fill.background()
    tf = shape.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = PP_ALIGN.CENTER
    p.font.name = FONT_FAMILY
    p.font.size = Pt(font_size)
    p.font.bold = True
    p.font.color.rgb = text_color
    return shape


def build_slide_1_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_background(slide, NAVY_DARK)

    right_panel = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(8.8), Inches(0), Inches(4.533), Inches(7.5)
    )
    right_panel.fill.solid()
    right_panel.fill.fore_color.rgb = NAVY_PRIMARY
    right_panel.line.fill.background()

    accent_bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(8.68), Inches(0), Inches(0.12), Inches(7.5)
    )
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = SKY_ACCENT
    accent_bar.line.fill.background()

    logo_box = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(1.0), Inches(0.9), Inches(0.9)
    )
    logo_box.fill.solid()
    logo_box.fill.fore_color.rgb = NAVY_PRIMARY
    logo_box.line.color.rgb = SKY_ACCENT
    logo_box.line.width = Pt(2)
    ltf = logo_box.text_frame
    lp = ltf.paragraphs[0]
    lp.text = "DK"
    lp.alignment = PP_ALIGN.CENTER
    lp.font.name = FONT_FAMILY
    lp.font.size = Pt(24)
    lp.font.bold = True
    lp.font.color.rgb = WHITE

    tb = slide.shapes.add_textbox(Inches(0.9), Inches(2.1), Inches(7.4), Inches(3.6))
    tf = tb.text_frame
    tf.word_wrap = True

    p1 = tf.paragraphs[0]
    p1.text = "Dotační kompas"
    p1.font.name = FONT_FAMILY
    p1.font.size = Pt(46)
    p1.font.bold = True
    p1.font.color.rgb = WHITE
    p1.space_after = Pt(10)

    p2 = tf.add_paragraph()
    p2.text = "Univerzální AI vyhledávač a evaluátor dotačních výzev v ČR"
    p2.font.name = FONT_FAMILY
    p2.font.size = Pt(22)
    p2.font.bold = True
    p2.font.color.rgb = SKY_ACCENT
    p2.space_after = Pt(20)

    p3 = tf.add_paragraph()
    p3.text = (
        "Od projektového záměru k ověřeným dotačním příležitostem během několika sekund.\n"
        "Živé vyhledávání na 25+ portálech • Analýza HTML a PDF • Striktní AI vyhodnocení oprávněnosti"
    )
    p3.font.name = FONT_FAMILY
    p3.font.size = Pt(14)
    p3.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    metrics = [
        ("13 typů subjektů", "Obce, MSP, velké firmy, OSVČ, NNO, školy, SVJ, zemědělci, občané..."),
        ("25+ dotačních portálů", "DotaceEU, IROP, OP TAK, OP ŽP, SFŽP, NZÚ, MMR, SZIF, OP JAK, kraje..."),
        ("3kroková AI Pipeline", "Google Search Grounding → HTML & PDF Scraper → Gemini 3.6 Flash Evaluátor"),
        ("100% strukturovaný výstup", "Pydantic v2 schémata, SQLite cache historie, Streamlit UI & Markdown/JSON reporty"),
    ]
    y = 1.15
    for m_title, m_desc in metrics:
        card = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.15), Inches(y), Inches(3.75), Inches(1.25)
        )
        card.fill.solid()
        card.fill.fore_color.rgb = NAVY_DARK
        card.line.color.rgb = SKY_ACCENT
        card.line.width = Pt(1)
        ctf = card.text_frame
        ctf.word_wrap = True
        cp1 = ctf.paragraphs[0]
        cp1.text = m_title
        cp1.font.name = FONT_FAMILY
        cp1.font.size = Pt(15)
        cp1.font.bold = True
        cp1.font.color.rgb = SKY_ACCENT
        cp1.space_after = Pt(4)

        cp2 = ctf.add_paragraph()
        cp2.text = m_desc
        cp2.font.name = FONT_FAMILY
        cp2.font.size = Pt(11)
        cp2.font.color.rgb = WHITE
        y += 1.42


def build_slide_2_problem(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "1. Problém: Roztříštěnost dotačního prostředí v ČR",
        "Proč je hledání a ověřování dotací pro žadatele i poradce tak složité a nákladné?",
        slide_num=2,
    )

    add_card(
        slide, 0.6, 1.6, 5.9, 2.4,
        "Desítky roztříštěných dotačních portálů",
        [
            "Každé ministerstvo, fond i kraj publikuje výzvy na vlastním webu (DotaceEU, IROP, OP TAK, OP ŽP, SFŽP, NZÚ, MMR, SZIF, OP JAK, TAČR...).",
            "Neexistuje jedno centrální místo s jednotnou strukturou dat pro EU fondy, Národní plán obnovy i národní a krajské dotace.",
        ],
        accent_bar_color=RED_ERR,
    )

    add_card(
        slide, 6.8, 1.6, 5.9, 2.4,
        "Složitá metodika a stovky stran PDF příloh",
        [
            "Klíčové podmínky oprávněnosti nejsou v nadpisu výzvy – skrývají se v PDF textech výzev a příručkách pro žadatele.",
            "Riziko přehlédnutí limitů: velikost obce, region soudržnosti NUTS 2, míra podpory nebo povinná stavební připravenost.",
        ],
        accent_bar_color=AMBER_WARN,
    )

    add_card(
        slide, 0.6, 4.25, 5.9, 2.4,
        "Zastarávání statických databází a AI halucinace",
        [
            "Běžné jazykové modely bez živého přístupu k webu citují dávno uzavřené výzvy z minulých programových období.",
            "Statické katalogy dotací nestíhají reflektovat průběžné aktualizace alokací a změny termínů uzávěrek.",
        ],
        accent_bar_color=NAVY_PRIMARY,
    )

    add_card(
        slide, 6.8, 4.25, 5.9, 2.4,
        "Vysoká časová a finanční náročnost screeningu",
        [
            "Manuální vstupní rešerše jednoho projektového záměru zabere zkušenému dotačnímu specialistovi hodiny práce.",
            "Menší obce, MSP či spolky často o vhodných výzvách vůbec nevědí nebo je objeví příliš pozdě před uzávěrkou.",
        ],
        accent_bar_color=NAVY_DARK,
    )


def build_slide_3_solution(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "2. Řešení: Dotační kompas (Hodnota produktu)",
        "Automatizovaný AI poradce, který v reálném čase vyhledá, stáhne a metodicky vyhodnotí dotační výzvy.",
        slide_num=3,
    )

    add_card(
        slide, 0.6, 1.6, 3.85, 3.7,
        "1. Živé vyhledávání na webu",
        [
            "Prohledává oficiální české dotační portály v reálném čase (Google Search Grounding).",
            "Dynamicky vkládá aktuální dnešní datum a filtruje otevřené a plánované výzvy.",
            "Cílí přesně na domény relevantní pro daný typ subjektu a téma záměru.",
        ],
        bg_color=WHITE,
        accent_bar_color=NAVY_PRIMARY,
    )

    add_card(
        slide, 4.74, 1.6, 3.85, 3.7,
        "2. Analýza HTML a PDF zdrojů",
        [
            "Každou nalezenou URL adresu přímo navštíví a stáhne její plný obsah.",
            "Automaticky vyhledá a přečte připojené PDF dokumenty (text výzvy, pravidla).",
            "Eliminuje domněnky – hodnotí pouze na základě reálně staženého textu.",
        ],
        bg_color=WHITE,
        accent_bar_color=SKY_ACCENT,
    )

    add_card(
        slide, 8.88, 1.6, 3.85, 3.7,
        "3. Striktní verdikt & skóre shody",
        [
            "Vyhodnotí oprávněnost žadatele, věcný záměr i územní soulad (Kraj / NUTS 2).",
            "Přiřadí skóre shody 0–100 % a jasný stav oprávněnosti.",
            "Vypíše alokaci, míru podpory, povinné přílohy, rizika a doslovnou citaci z výzvy.",
        ],
        bg_color=WHITE,
        accent_bar_color=GREEN_OK,
    )

    add_card(
        slide, 0.6, 5.55, 12.133, 1.25,
        "Třístupňový semafor oprávněnosti žadatele:",
        ["Přehledná kategorizace každé nalezené výzvy pro rychlé manažerské rozhodnutí:"],
        bg_color=BLUE_LIGHT_BG,
        border_color=NAVY_PRIMARY,
        title_size=14,
        body_size=12,
    )
    add_badge(slide, 5.6, 5.85, 2.0, 0.55, "SPLŇUJE", GREEN_BG, GREEN_OK, 13)
    add_badge(slide, 7.8, 5.85, 2.5, 0.55, "MOŽNÁ S PODMÍNKOU", AMBER_BG, AMBER_WARN, 13)
    add_badge(slide, 10.5, 5.85, 2.0, 0.55, "NESPLŇUJE", RED_BG, RED_ERR, 13)



def build_slide_4_subjects(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "3. Pro koho je řešení určeno (13 typů subjektů)",
        "Univerzální podpora pro veřejnou správu, podnikatele, neziskový sektor i občany v celé ČR.",
        slide_num=4,
    )

    add_card(
        slide, 0.6, 1.6, 3.85, 3.85,
        "Veřejný sektor a akademie",
        [
            "Obec nebo město (vč. filtru počtu obyvatel, příslušnosti k ORP a MAS)",
            "Dobrovolný svazek obcí (DSO)",
            "Kraj",
            "Škola nebo příspěvková organizace",
            "Vysoká škola nebo výzkumná organizace",
        ],
        accent_bar_color=NAVY_PRIMARY,
    )

    add_card(
        slide, 4.74, 1.6, 3.85, 3.85,
        "Podnikatelský sektor",
        [
            "Malý a střední podnik (MSP) – mikro, malý, střední podnik",
            "Velký podnik (nad 250 zaměstnanců)",
            "OSVČ nebo živnostník",
            "Zemědělský podnikatel (PRV, SZIF, lesnictví, rybářství)",
        ],
        accent_bar_color=SKY_ACCENT,
    )

    add_card(
        slide, 8.88, 1.6, 3.85, 3.85,
        "Občanský a bytový sektor",
        [
            "Nezisková organizace (NNO), spolek, nadace nebo církev",
            "SVJ nebo bytové družstvo (revitalizace a zateplení bytových domů)",
            "Fyzická osoba nebo domácnost (Nová zelená úsporám, FVE, zateplení)",
        ],
        accent_bar_color=GREEN_OK,
    )

    add_card(
        slide, 0.6, 5.65, 12.133, 1.15,
        "Chytrý režim „Neurčeno (odvodit z textu)“",
        [
            "Pokud uživatel typ subjektu nevybere, AI Evaluátor automaticky odvodí nejpravděpodobnější právní formu žadatele přímo z popisu projektového záměru a výslovně ji uvede v odůvodnění."
        ],
        bg_color=BLUE_LIGHT_BG,
        border_color=NAVY_PRIMARY,
        title_size=14,
        body_size=12,
    )


def build_slide_5_pipeline(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "4. Jak aplikace funguje (3kroková AI & Web Pipeline)",
        "Architektura zpracování od zadání záměru až po strukturovaný dotační report.",
        slide_num=5,
    )

    add_card(
        slide, 0.6, 1.6, 3.85, 5.1,
        "KROK 1: Online Search\n(src/online_search.py)",
        [
            "Funkce select_target_domains(profil) dynamicky vybírá relevantní portály z 25+ oficiálních domén.",
            "Volá Gemini s nástrojem GoogleSearch() a dynamickým dnešním datem.",
            "Extrahuje reálné URL z grounding_chunks a ověřuje jejich HTTP dostupnost.",
            "Výstup: Seznam kandidátních výzev (NalezenyKandidat).",
        ],
        bg_color=WHITE,
        accent_bar_color=NAVY_PRIMARY,
        title_size=15,
    )

    add_card(
        slide, 4.74, 1.6, 3.85, 5.1,
        "KROK 2: Web & PDF Fetcher\n(src/web_fetcher.py)",
        [
            "Stáhne HTML kód cílové stránky dotační výzvy a vyčistí jej přes BeautifulSoup4.",
            "Detekuje odkazy na PDF přílohy (text výzvy, příručka pro žadatele).",
            "Stáhne PDF soubory a pomocí knihovny pypdf extrahuje plný text podmínek.",
            "Předává čistý, ověřený kontext do evaluátoru.",
        ],
        bg_color=WHITE,
        accent_bar_color=SKY_ACCENT,
        title_size=15,
    )

    add_card(
        slide, 8.88, 1.6, 3.85, 5.1,
        "KROK 3: AI Evaluátor\n(src/evaluator.py)",
        [
            "Model gemini-3.6-flash se zapnutým Structured Output (VyhodnoceniVyzvy).",
            "Kontroluje právní formu, věcný soulad, kraj / NUTS 2, velikost obce a stav výzvy.",
            "Ukládá výsledky do lokální SQLite databáze (src/db.py) pro detekci nových výzev.",
            "Řadí výzvy podle relevance a generuje UI karty, Markdown a JSON report.",
        ],
        bg_color=WHITE,
        accent_bar_color=GREEN_OK,
        title_size=15,
    )


def build_slide_6_logic(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "5. Chytrá logika vyhodnocení a hlídání rizik",
        "Metodická pravidla přednosti, regionální mapování NUTS 2 a ochrana proti halucinacím.",
        slide_num=6,
    )

    add_card(
        slide, 0.6, 1.6, 5.9, 2.45,
        "Automatické mapování Krajů na NUTS 2",
        [
            "Všech 14 krajů ČR se automaticky mapuje na regiony soudržnosti NUTS 2 (např. Jihočeský → Jihozápad, Ústecký → Severozápad).",
            "Evaluátor hlídá výjimky: vyloučení hl. m. Prahy u mimopražských fondů EU nebo cílení OP Spravedlivá transformace na uhelné kraje.",
        ],
        accent_bar_color=NAVY_PRIMARY,
    )

    add_card(
        slide, 6.8, 1.6, 5.9, 2.45,
        "Detekce rozporu subjektu a záměru",
        [
            "Konkrétní typ_subjektu má nejvyšší prioritu jako filtr oprávněnosti.",
            "Pokud uživatel zvolí např. Obec, ale do textu záměru napíše projekt pro s.r.o. nebo rodinný dům, systém automaticky zobrazí varování o rozporu.",
        ],
        accent_bar_color=AMBER_WARN,
    )

    add_card(
        slide, 0.6, 4.3, 5.9, 2.45,
        "Extrakce klíčových finančních a věcných dat",
        [
            "Z textu výzvy strukturovaně vytahuje: celkovou alokaci, míru podpory (%), min/max výši dotace a termín uzávěrky.",
            "Identifikuje požadovanou připravenost projektu (stavební povolení, studie proveditelnosti, energetický posudek) a seznam příloh.",
        ],
        accent_bar_color=GREEN_OK,
    )

    add_card(
        slide, 6.8, 4.3, 5.9, 2.45,
        "Anti-halucinační ověření a citace",
        [
            "Každá vyhodnocená výzva musí obsahovat doslovnou citaci z textu/PDF výzvy (citace_z_textu_vyzvy).",
            "Příznak zdroj_overen_primym_stazenim transparentně informuje, zda se podařilo stáhnout plný text stránky/PDF.",
        ],
        accent_bar_color=NAVY_DARK,
    )


def build_slide_7_ui(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "6. Uživatelské rozhraní a výstupy (Streamlit UI & CLI)",
        "Přehledná webová aplikace Dotační kompas (src/app.py) i příkazová řádka (src/main.py).",
        slide_num=7,
    )

    add_card(
        slide, 0.6, 1.6, 5.9, 2.45,
        "Rychlé šablony záměrů na 1 kliknutí",
        [
            "Pro okamžité vyzkoušení obsahuje UI 3 předpřipravené realistické scénáře:",
            "1. Obec: rekonstrukce a zateplení MŠ (Jihočeský kraj, 2 800 obyv.)",
            "2. Firma (MSP): pořízení FVE s baterií a CNC strojů (Jihomoravský kraj)",
            "3. Spolek / NNO: komunitní a sportovní akce pro mládež",
        ],
        accent_bar_color=NAVY_PRIMARY,
    )

    add_card(
        slide, 6.8, 1.6, 5.9, 2.45,
        "Kontextový formulář s čistou češtinou",
        [
            "Dynamické zobrazení polí: Počet obyvatel, ORP a MAS se zobrazují pouze při výběru Obce nebo Dobrovolného svazku obcí.",
            "Při výběru podnikatelského subjektu se zpřístupní výběr velikosti podniku (Mikro, Malý, Střední, Velký).",
        ],
        accent_bar_color=SKY_ACCENT,
    )

    add_card(
        slide, 0.6, 4.3, 5.9, 2.45,
        "Odznaky, historie a chytré filtrování",
        [
            "Díky SQLite cache (data/dotace_cache.db) aplikace označuje nově objevené příležitosti štítkem NOVÁ VÝZVA.",
            "Upozorňuje na výzvy s blížící se uzávěrkou (do 30 dnů) a automaticky upozadňuje historicky uzavřené výzvy.",
        ],
        accent_bar_color=GREEN_OK,
    )

    add_card(
        slide, 6.8, 4.3, 5.9, 2.45,
        "Export manažerských reportů (MD & JSON)",
        [
            "Jedním kliknutím lze stáhnout kompletní strukturovaný report v Markdownu (output/report.md) nebo strojově čitelný JSON (output/report.json).",
            "Obsahuje souhrnnou tabulku i detailní karty všech výzev včetně přímých prokliků.",
        ],
        accent_bar_color=NAVY_DARK,
    )


def build_slide_8_tech_stack(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "7. Technická architektura a technologický stack",
        "Moderní, typově bezpečná a modulární Python 3.12+ architektura pokrytá testy.",
        slide_num=8,
    )

    add_card(
        slide, 0.6, 1.6, 3.85, 5.1,
        "AI & Datové modely",
        [
            "Python 3.12+ & Pydantic v2 (src/models.py): Striktní validace modelů ZadatelProfil, NalezenyKandidat a VyhodnoceniVyzvy.",
            "Google GenAI SDK (google-genai): Nejnovější SDK využívající model gemini-3.6-flash.",
            "Google Search Grounding: Nativní napojení modelu na živé výsledky vyhledávání.",
            "Structured Outputs: Garantovaný JSON výstup odpovídající Pydantic schématu.",
        ],
        accent_bar_color=NAVY_PRIMARY,
    )

    add_card(
        slide, 4.74, 1.6, 3.85, 5.1,
        "Web Scraping & Perzistence",
        [
            "Requests & BeautifulSoup4 (src/web_fetcher.py): Stahování a čištění HTML obsahu dotačních portálů.",
            "pypdf: Automatické čtení a extrakce textu ze stažených PDF dokumentů výzev.",
            "SQLite3 (src/db.py): Lokální databáze data/dotace_cache.db uchovávající historii vyhodnocených URL adres.",
            "Detekce změn: Rozlišení dříve známých výzev od zcela nových příležitostí.",
        ],
        accent_bar_color=SKY_ACCENT,
    )

    add_card(
        slide, 8.88, 1.6, 3.85, 5.1,
        "Frontend, CLI & Testování",
        [
            "Streamlit (src/app.py): Interaktivní webové UI s vlastním CSS designem Dotační kompas.",
            "CLI rozhraní (src/main.py): Možnost dávkového spouštění a generování reportů z příkazové řádky.",
            "Pytest (tests/): Sada jednotkových a integračních testů ověřujících modely, vyhledávání, evaluátor i řazení výsledků.",
            "Logování: Detailní auditní záznamy běhů v logs/run.log.",
        ],
        accent_bar_color=GREEN_OK,
    )


def build_slide_9_case_study(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "8. Ukázka reálného výstupu (Case Study z projektu)",
        "Reálný běh systému z output/report.md: Obec v Jihočeském kraji (10 000 obyvatel) – Záměr: Brownfieldy",
        slide_num=9,
    )

    add_card(
        slide, 0.6, 1.55, 12.133, 0.95,
        "Vstupní profil žadatele:",
        [
            "Typ subjektu: Obec nebo město   |   Kraj: Jihočeský kraj (NUTS 2: Jihozápad)   |   Počet obyvatel: 10 000   |   Záměr: Revitalizace brownfieldu"
        ],
        bg_color=BLUE_LIGHT_BG,
        border_color=NAVY_PRIMARY,
        title_size=14,
        body_size=13,
    )

    add_card(
        slide, 0.6, 2.7, 5.9, 4.1,
        "Výzva #1: 73. výzva IROP – Veřejná prostranství (CLLD)",
        [
            "Program: IROP 2021–2027   |   Stav: Vyhlášená (do 31. 12. 2027)",
            "Alokace výzvy: 796 863 938 Kč   |   Územní soulad: ANO (Jihozápad)",
            "Verdikt: MOŽNÁ S PODMÍNKOU   |   Příznak: [NOVÁ VÝZVA]",
            "Odůvodnění AI: Záměr revitalizace brownfieldu na veřejné prostranství plně odpovídá. Podmínkou je soulad se strategií místní MAS (CLLD).",
            "Povinné přílohy: Vyjádření MAS, projektová dokumentace, položkový rozpočet, stavební povolení, výpis z KN.",
        ],
        accent_bar_color=AMBER_WARN,
        title_size=15,
        body_size=12,
    )

    add_card(
        slide, 6.8, 2.7, 5.9, 4.1,
        "Výzva #2: Podpora regenerace brownfieldů (MMR / SFPI)",
        [
            "Program: Národní programy MMR ČR   |   Stav: Uzavřená (31. 5. 2019)",
            "Alokace: 350 000 000 Kč   |   Míra podpory: až 60 % (obce 3–10 tis. obyv.)",
            "Verdikt: NESPLŇUJE (Uzavřená výzva – zdroj ověřen přímým stažením)",
            "Odůvodnění AI: Obec s 10 000 obyvateli by věcně i územně podmínky splňovala, avšak lhůta pro příjem žádostí již uplynula.",
            "Přínos evaluátoru: Chrání žadatele před ztrátou času na historicky ukončených programech a citací dokládá datum uzavření.",
        ],
        accent_bar_color=RED_ERR,
        title_size=15,
        body_size=12,
    )


def build_slide_10_roadmap(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        slide,
        "9. Přínosy projektu a roadmapa dalšího rozvoje",
        "Shrnutí přidané hodnoty MVP a návrh navazujících funkcí pro produkční nasazení.",
        slide_num=10,
    )

    add_card(
        slide, 0.6, 1.6, 5.9, 5.1,
        "Klíčové přínosy současného MVP",
        [
            "Úspora až 90 % času při vstupním dotačním screeningu pro obce, firmy, spolky i dotační poradce.",
            "Eliminace AI halucinací díky kombinaci Google Search Groundingu, přímého stahování HTML/PDF a povinných citací.",
            "Kompletní pokrytí ČR: 13 typů právních forem, 14 krajů mapovaných na NUTS 2 a 25+ oficiálních dotačních portálů.",
            "Okamžitá použitelnost: Přehledné webové rozhraní ve Streamlitu s exportem do Markdownu a JSONu.",
        ],
        bg_color=WHITE,
        accent_bar_color=GREEN_OK,
    )

    add_card(
        slide, 6.8, 1.6, 5.9, 5.1,
        "Roadmapa dalšího rozvoje (Next Steps)",
        [
            "1. Automatický hlídač výzev (Monitoring & Alerting): Pravidelné periodické vyhodnocování uložených profilů a notifikace e-mailem při vyhlášení nové výzvy.",
            "2. Integrace na registr ARES (zadání IČO): Automatické načtení právní formy, sídla (Kraje / NUTS 2) a velikosti subjektu přímo podle IČO.",
            "3. AI Asistent pro přípravu žádosti: Generování osnovy projektového záměru, kontrolního checklistu příloh a harmonogramu.",
            "4. PDF & DOCX export na míru: Přímý export klientského reportu s firemním brandingem dotační agentury.",
        ],
        bg_color=BLUE_LIGHT_BG,
        border_color=NAVY_PRIMARY,
        accent_bar_color=NAVY_PRIMARY,
    )


def main():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    build_slide_1_title(prs)
    build_slide_2_problem(prs)
    build_slide_3_solution(prs)
    build_slide_4_subjects(prs)
    build_slide_5_pipeline(prs)
    build_slide_6_logic(prs)
    build_slide_7_ui(prs)
    build_slide_8_tech_stack(prs)
    build_slide_9_case_study(prs)
    build_slide_10_roadmap(prs)

    output_path = Path(__file__).resolve().parent.parent / "output" / "prezentace_dotacni_kompas.pptx"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    print(f"Prezentace úspěšně vytvořena: {output_path}")


if __name__ == "__main__":
    main()


