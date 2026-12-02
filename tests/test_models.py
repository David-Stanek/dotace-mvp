import pytest
from pydantic import ValidationError
from src.models import (
    ZadatelProfil,
    NalezenyKandidat,
    VyhodnoceniVyzvy,
    SUBJEKT_LABELS,
    PODPOROVANE_SUBJEKTY,
    KRAJ_CELA_CR,
    get_subjekt_label,
)


def test_podporovane_subjekty_and_labels():
    expected_codes = [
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
    assert set(expected_codes) == set(PODPOROVANE_SUBJEKTY)
    for code in expected_codes:
        label = get_subjekt_label(code)
        assert "_" not in label
        assert "—" not in label
        assert "–" not in label


def test_zadatel_profil_creation():
    profil = ZadatelProfil(
        typ_subjektu="obec",
        kraj="Jihočeský kraj",
        nuts2="Jihozápad",
        pocet_obyvatel=2800,
        zamer_text="Rekonstrukce a zateplení mateřské školy",
        orientacni_rozpocet_czk=18000000,
    )
    assert profil.typ_subjektu == "obec"
    assert profil.pocet_obyvatel == 2800

    default_profil = ZadatelProfil()
    assert default_profil.typ_subjektu == "neurceno"
    assert default_profil.kraj == KRAJ_CELA_CR


def test_nalezeny_kandidat_creation():
    kandidat = NalezenyKandidat(
        nazev="Výzva IROP – Vzdělávání",
        program="IROP",
        url="https://irop.gov.cz/vyzva1",
        strucny_popis_z_vyhledavani="Podpora modernizace mateřských a základních škol",
        seznam_priloh=["Projektová dokumentace", "Rozpočet"]
    )
    assert kandidat.nazev == "Výzva IROP – Vzdělávání"
    assert len(kandidat.seznam_priloh) == 2


def test_vyhodnoceni_vyzvy_validation():
    vyhodnoceni = VyhodnoceniVyzvy(
        vyzva_nazev="Výzva 1",
        program="OPŽP",
        url="https://opzp.cz/vyzva1",
        stav_vyzvy="OTEVRENA",
        datum_ukonceni="2026-12-31",
        alokace_vyzvy="500 mil. Kč",
        opravnenost="SPLNUJE",
        uzemni_soulad=True,
        mira_podpory="85%",
        duvod_shody="Žadatel i záměr plně odpovídají specifickému cíli.",
        seznam_priloh=["Stavební povolení"],
        rizika_a_podminky=["Nutná vlastnická práva"],
        zdroj_overen_primym_stazenim=True,
    )
    assert vyhodnoceni.opravnenost == "SPLNUJE"
    assert vyhodnoceni.stav_vyzvy == "OTEVRENA"
    assert "Stavební povolení" in vyhodnoceni.seznam_priloh

    with pytest.raises(ValidationError):
        VyhodnoceniVyzvy(
            vyzva_nazev="Test",
            program="Prog",
            url="http://test.cz",
            stav_vyzvy="INVALID_STATE",
            opravnenost="SPLNUJE",
            uzemni_soulad=True,
            duvod_shody="Test",
        )

