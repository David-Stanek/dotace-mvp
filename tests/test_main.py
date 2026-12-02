import pytest
from pathlib import Path
from src.models import ZadatelProfil, VyhodnoceniVyzvy
from src.main import (
    load_profile,
    sort_results,
    generate_markdown_report,
    is_old_call,
    should_mark_as_new,
)


def test_load_profile(tmp_path):
    prof_file = tmp_path / "test_profil.json"
    prof_file.write_text("""{
      "typ_subjektu": "obec",
      "kraj": "Jihočeský kraj",
      "nuts2": "Jihozápad",
      "pocet_obyvatel": 1000,
      "zamer_text": "Oprava návesního rybníka"
    }""", encoding="utf-8")

    profil = load_profile(str(prof_file))
    assert profil.typ_subjektu == "obec"
    assert profil.kraj == "Jihočeský kraj"


def test_sort_results():
    item_uzavrena = VyhodnoceniVyzvy(
        vyzva_nazev="A - Uzavřená", program="P1", url="http://1.cz",
        stav_vyzvy="UZAVRENA", opravnenost="SPLNUJE", uzemni_soulad=True, duvod_shody=""
    )
    item_otevrena_podminka = VyhodnoceniVyzvy(
        vyzva_nazev="B - Otevřená s podmínkou", program="P2", url="http://2.cz",
        stav_vyzvy="OTEVRENA", opravnenost="MOZNA_S_PODMINKOU", uzemni_soulad=True, duvod_shody=""
    )
    item_otevrena_splnuje_b = VyhodnoceniVyzvy(
        vyzva_nazev="B - Otevřená splňuje", program="P3", url="http://3.cz",
        stav_vyzvy="OTEVRENA", opravnenost="SPLNUJE", uzemni_soulad=True, duvod_shody=""
    )
    item_otevrena_splnuje_a = VyhodnoceniVyzvy(
        vyzva_nazev="A - Otevřená splňuje", program="P3", url="http://3a.cz",
        stav_vyzvy="OTEVRENA", opravnenost="SPLNUJE", uzemni_soulad=True, duvod_shody=""
    )
    item_otevrena_splnuje_bez_uzemi = VyhodnoceniVyzvy(
        vyzva_nazev="A - Mimo území", program="P3", url="http://3b.cz",
        stav_vyzvy="OTEVRENA", opravnenost="SPLNUJE", uzemni_soulad=False, duvod_shody=""
    )
    item_planovana_splnuje = VyhodnoceniVyzvy(
        vyzva_nazev="C - Plánovaná splňuje", program="P4", url="http://4.cz",
        stav_vyzvy="PLANOVANA", opravnenost="SPLNUJE", uzemni_soulad=True, duvod_shody=""
    )

    sorted_items = sort_results([
        item_uzavrena,
        item_planovana_splnuje,
        item_otevrena_podminka,
        item_otevrena_splnuje_b,
        item_otevrena_splnuje_bez_uzemi,
        item_otevrena_splnuje_a,
    ])
    assert [x.vyzva_nazev for x in sorted_items] == [
        "A - Otevřená splňuje",
        "B - Otevřená splňuje",
        "A - Mimo území",
        "B - Otevřená s podmínkou",
        "C - Plánovaná splňuje",
        "A - Uzavřená",
    ]


def test_is_old_call_and_should_mark_as_new():
    # Výzva z roku 2023 nesmí být označena jako nová v roce 2026
    assert is_old_call(
        "Program Podpora veřejné infrastruktury (Výzva 1/2023/117D6310)",
        "https://mmr.gov.cz/vyzva-1-2023-117d6310",
        current_year=2026
    ) is True

    assert should_mark_as_new(
        is_url_new_in_db=True,
        had_previous_run=True,
        vyzva_nazev="Program Podpora veřejné infrastruktury (Výzva 1/2023/117D6310)",
        url="https://mmr.gov.cz/vyzva-1-2023-117d6310",
        stav_vyzvy="OTEVRENA",
        current_year=2026,
    ) is False

    # První běh (prázdná DB před během) nesmí označit nic jako NOVÁ VÝZVA
    assert should_mark_as_new(
        is_url_new_in_db=True,
        had_previous_run=False,
        vyzva_nazev="Výzva 1/2026 – Energetické úspory",
        url="https://sfzp.cz/vyzva-2026",
        stav_vyzvy="OTEVRENA",
        current_year=2026,
    ) is False

    # Skutečně nová výzva z aktuálního roku při existující historii v DB
    assert should_mark_as_new(
        is_url_new_in_db=True,
        had_previous_run=True,
        vyzva_nazev="73. výzva IROP 2021-2027 - Veřejná prostranství",
        url="https://irop.gov.cz/cs/vyzvy-2021-2027/vyzvy/73vyzvairop",
        stav_vyzvy="OTEVRENA",
        current_year=2026,
    ) is True


def test_generate_markdown_report(tmp_path):
    profil = ZadatelProfil(
        typ_subjektu="obec",
        kraj="Jihočeský kraj",
        nuts2="Jihozápad",
        pocet_obyvatel=1000,
        zamer_text="Oprava rybníka",
    )
    item = VyhodnoceniVyzvy(
        vyzva_nazev="V1", program="OPŽP", url="http://1.cz",
        stav_vyzvy="OTEVRENA", opravnenost="SPLNUJE", uzemni_soulad=True,
        mira_podpory="85 %", duvod_shody="Dobrý záměr",
        seznam_priloh=["Projektová dokumentace"], is_new=True, blizici_se_termin=True
    )

    out_file = tmp_path / "report.md"
    generate_markdown_report(profil, [item], out_file)
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "# Výsledky vyhledávání" in content
    assert "OPŽP" in content
    assert "85 %" in content
    assert "Projektová dokumentace" in content
    # Žádné emoji ani procenta shody v reportu
    for forbidden_emoji in ("🆕", "⏰", "🟢", "🟡", "🔴", "✅", "⚠️", "❌", "❓"):
        assert forbidden_emoji not in content
    assert "Shoda" not in content
