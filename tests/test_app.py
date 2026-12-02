import json
from pathlib import Path
import pytest
from src.app import (
    KRAJE_NUTS2_MAP,
    SUBJEKTY,
    QUICK_TEMPLATES,
    ZAMER_PLACEHOLDER,
    IROP_CUSTOM_CSS,
    STAV_LABELS,
    STAV_FILTER_OPTIONS,
    load_default_profile_data,
    is_obecni_subjekt,
    is_usable_call,
    filter_active_calls,
    filter_calls_by_criteria,
    convert_mil_to_czk,
    is_valid_new_call,
    compute_summary_metrics,
    build_overview_table_data,
    render_overview_table_html,
    render_enovation_card_summary_html,
    render_call_detail_vertical_html,
    format_card_header,
)
from src.models import VyhodnoceniVyzvy, KRAJ_CELA_CR, get_subjekt_label


def test_streamlit_config_toml():
    config_path = Path(".streamlit/config.toml")
    assert config_path.exists()
    content = config_path.read_text(encoding="utf-8")
    assert 'toolbarMode = "minimal"' in content
    assert 'base = "light"' in content
    assert 'primaryColor = "#004B87"' in content
    assert 'backgroundColor = "#F8FAFC"' in content
    assert 'secondaryBackgroundColor = "#FFFFFF"' in content
    assert 'textColor = "#0F172A"' in content


def test_kraje_nuts2_map():
    assert len(KRAJE_NUTS2_MAP) == 15
    assert KRAJE_NUTS2_MAP[KRAJ_CELA_CR] == "Celá ČR"
    assert KRAJE_NUTS2_MAP["Jihočeský kraj"] == "Jihozápad"
    assert KRAJE_NUTS2_MAP["Hlavní město Praha"] == "Praha"
    assert KRAJE_NUTS2_MAP["Moravskoslezský kraj"] == "Moravskoslezsko"


def test_subjekty_list_and_clean_labels():
    expected = [
        "neurceno",
        "obec",
        "dobrovolny_svazek_obci",
        "kraj",
        "skola_prispevkova",
        "MSP",
        "velky_podnik",
        "OSVC",
        "NNO",
        "fyzicka_osoba",
        "SVJ_bytove_druzstvo",
        "zemedelec",
        "vyzkumna_organizace",
    ]
    assert set(expected) == set(SUBJEKTY)
    for s in SUBJEKTY:
        label = get_subjekt_label(s)
        assert "_" not in label
        assert "-" not in label


def test_is_obecni_subjekt():
    assert is_obecni_subjekt("obec") is True
    assert is_obecni_subjekt("dobrovolny_svazek_obci") is True
    assert is_obecni_subjekt("neurceno") is False
    assert is_obecni_subjekt("MSP") is False
    assert is_obecni_subjekt("velky_podnik") is False
    assert is_obecni_subjekt("kraj") is False
    assert is_obecni_subjekt("NNO") is False
    assert is_obecni_subjekt("fyzicka_osoba") is False


def test_quick_templates_and_empty_default():
    assert len(QUICK_TEMPLATES) == 3
    for key, tpl in QUICK_TEMPLATES.items():
        assert "brownfield" not in tpl["zamer_text"].lower()
        assert tpl["typ_subjektu"] in SUBJEKTY
    assert "brownfield" not in ZAMER_PLACEHOLDER.lower()


def test_convert_mil_to_czk():
    assert convert_mil_to_czk(25.0) == 25_000_000
    assert convert_mil_to_czk(1.5) == 1_500_000
    assert convert_mil_to_czk(0.0) is None
    assert convert_mil_to_czk(None) is None


def test_is_usable_call():
    usable_splnuje = VyhodnoceniVyzvy(
        vyzva_nazev="V1", program="P1", url="http://1.cz",
        stav_vyzvy="OTEVRENA", opravnenost="SPLNUJE", uzemni_soulad=True, duvod_shody=""
    )
    usable_podminka = VyhodnoceniVyzvy(
        vyzva_nazev="V2", program="P2", url="http://2.cz",
        stav_vyzvy="PLANOVANA", opravnenost="MOZNA_S_PODMINKOU", uzemni_soulad=True, duvod_shody=""
    )
    unusable_nesplnuje = VyhodnoceniVyzvy(
        vyzva_nazev="V3", program="P3", url="http://3.cz",
        stav_vyzvy="OTEVRENA", opravnenost="NESPLNUJE", uzemni_soulad=True, duvod_shody=""
    )
    unusable_uzavrena = VyhodnoceniVyzvy(
        vyzva_nazev="V4", program="P4", url="http://4.cz",
        stav_vyzvy="UZAVRENA", opravnenost="SPLNUJE", uzemni_soulad=True, duvod_shody=""
    )

    assert is_usable_call(usable_splnuje) is True
    assert is_usable_call(usable_podminka) is True
    assert is_usable_call(unusable_nesplnuje) is False
    assert is_usable_call(unusable_uzavrena) is False


def test_summary_metrics_and_overview_table():
    items = [
        VyhodnoceniVyzvy.model_validate({
            "vyzva_nazev": "Výzva 1 <script>",
            "program": "IROP",
            "url": "https://irop.gov.cz/vyzva1",
            "stav_vyzvy": "OTEVRENA",
            "datum_ukonceni": "31. 12. 2026",
            "mira_podpory": "až 85 %",
            "alokace_vyzvy": "500 mil. Kč",
            "opravnenost": "SPLNUJE",
            "shoda_procent": 92,  # zpětná kompatibilita se starším report.json
            "uzemni_soulad": True,
            "duvod_shody": "Splňuje podmínky výzvy.",
            "citace_z_textu_vyzvy": "Podpora rekonstrukce škol.",
            "seznam_priloh": ["Projektová dokumentace", "Rozpočet"],
            "rizika_a_podminky": ["Nutné stavební povolení"],
        }),
        VyhodnoceniVyzvy(
            vyzva_nazev="Výzva 2 Připravovaná", program="OPŽP", url="http://2.cz",
            stav_vyzvy="PLANOVANA", datum_ukonceni="začátek 06/2027",
            opravnenost="MOZNA_S_PODMINKOU", uzemni_soulad=True, duvod_shody="Připravovaná výzva."
        ),
        VyhodnoceniVyzvy(
            vyzva_nazev="Výzva 3 Uzavřená", program="NPO", url="http://3.cz",
            stav_vyzvy="UZAVRENA", datum_ukonceni="31. 12. 2024",
            opravnenost="SPLNUJE", uzemni_soulad=True, duvod_shody="", is_new=True
        ),
        VyhodnoceniVyzvy(
            vyzva_nazev="Výzva 4", program="OPTAK", url="http://4.cz",
            stav_vyzvy="OTEVRENA", datum_ukonceni="31. 12. 2026",
            opravnenost="NESPLNUJE", uzemni_soulad=False, duvod_shody=""
        ),
    ]

    # Uzavřené výzvy musí být z výběru úplně vyfiltrovány
    active = filter_active_calls(items)
    assert len(active) == 3
    assert all(r.stav_vyzvy != "UZAVRENA" for r in active)

    # Filtrace na vyhlášené vs. připravované
    only_vyhlasene = filter_calls_by_criteria(items, stav_filter="OTEVRENA")
    assert len(only_vyhlasene) == 2
    assert all(r.stav_vyzvy == "OTEVRENA" for r in only_vyhlasene)

    only_pripravovane = filter_calls_by_criteria(items, stav_filter="PLANOVANA")
    assert len(only_pripravovane) == 1
    assert only_pripravovane[0].vyzva_nazev == "Výzva 2 Připravovaná"

    only_vhodne = filter_calls_by_criteria(items, stav_filter="VSECHNY_AKTIVNI", only_eligible=True)
    assert len(only_vhodne) == 2

    metrics = compute_summary_metrics(items)
    assert metrics == {
        "celkem": 3,
        "vyhlasene": 2,
        "pripravovane": 1,
        "splnuje": 1,
        "mozna_s_podminkou": 1,
    }

    rows = build_overview_table_data(items)
    assert len(rows) == 3
    assert list(rows[0].keys()) == [
        "Název výzvy a program",
        "Stav výzvy",
        "Oprávněnost",
        "Uzávěrka",
        "Míra podpory / alokace",
        "Odkaz",
    ]
    assert rows[0]["Stav výzvy"] == "Vyhlášená"
    assert rows[1]["Stav výzvy"] == "Připravovaná"
    assert "Shoda %" not in rows[0]
    assert "až 85 %" in rows[0]["Míra podpory / alokace"]

    table_html = render_overview_table_html(items)
    assert "<table class=\"irop-overview-table\">" in table_html
    assert "Výzva 1 &lt;script&gt;" in table_html
    assert "Výzva 3 Uzavřená" not in table_html
    assert "<script>" not in table_html
    assert "až 85 % (500 mil. Kč)" in table_html

    # Test obdélníčkové karty ve stylu Enovation
    card_html = render_enovation_card_summary_html(items[0])
    assert 'class="enov-rect-card"' in card_html
    assert "Výzva 1 &lt;script&gt;" in card_html
    assert "<script>" not in card_html
    assert "Vyhlášená" in card_html
    assert "do 31. 12. 2026" in card_html
    assert "až 85 % (500 mil. Kč)" in card_html

    card_plan_html = render_enovation_card_summary_html(items[1])
    assert "Připravovaná" in card_plan_html
    assert "začátek 06/2027" in card_plan_html

    # Test vertikálního rozpadu detailu výzvy pod sebe
    detail_html = render_call_detail_vertical_html(items[0])
    assert 'class="enov-detail-vertical"' in detail_html
    assert "1. Základní parametry výzvy" in detail_html
    assert "2. Odůvodnění oprávněnosti a věcný soulad" in detail_html
    assert "3. Požadovaná připravenost projektu" in detail_html
    assert "4. Rizika a podmínky k ověření" in detail_html
    assert "5. Požadované přílohy k žádosti" in detail_html
    assert "Podpora rekonstrukce škol." in detail_html
    assert "Projektová dokumentace" in detail_html
    assert "flex-direction: column;" in IROP_CUSTOM_CSS

    assert is_valid_new_call(items[2]) is False
    header1 = format_card_header(items[0])
    assert header1 == "[Splňuje] Výzva 1 <script> — uzávěrka: 31. 12. 2026"
    assert "92 %" not in header1


def test_brand_html_no_indented_code_block():
    from src.app import render_brand_html, APP_BRAND_NAME
    header_html = render_brand_html("header")
    assert APP_BRAND_NAME == "Dotační kompas"
    assert "<svg" in header_html
    for line in header_html.splitlines():
        assert not line.startswith("    "), "Řádky v HTML nesmí začínat 4 mezerami kvůli Markdown code blocku"


def test_load_default_profile_data():
    defaults = load_default_profile_data()
    assert isinstance(defaults, dict)
    assert "typ_subjektu" in defaults
    assert "kraj" in defaults
    assert "nuts2" in defaults
    assert "pocet_obyvatel" in defaults
    assert defaults.get("zamer_text") == ""
    assert "mas" not in defaults
    assert "orientacni_rozpocet_czk" not in defaults


