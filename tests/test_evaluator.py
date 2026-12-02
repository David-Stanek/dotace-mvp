import pytest
from unittest.mock import MagicMock
from src.models import ZadatelProfil, NalezenyKandidat, KRAJ_CELA_CR
from src.evaluator import evaluate_kandidat, detect_subject_intent_mismatch


def test_detect_subject_intent_mismatch():
    # Obec vs. projekt pro s.r.o.
    warn_firma = detect_subject_intent_mismatch("obec", "Chceme pořídit CNC stroje pro naši výrobní firmu ABC s.r.o.")
    assert warn_firma is not None
    assert "Rozpor typu subjektu a záměru" in warn_firma

    # Obec vs. rodinný dům
    warn_dum = detect_subject_intent_mismatch("obec", "Zateplení a FVE pro můj rodinný dům.")
    assert warn_dum is not None
    assert "Rozpor typu subjektu a záměru" in warn_dum

    # MSP vs. obecní MŠ
    warn_obec = detect_subject_intent_mismatch("MSP", "Naše obec žádá o dotaci na opravu obecního úřadu.")
    assert warn_obec is not None

    # Neurčeno -> nikdy nehlásí rozpor
    assert detect_subject_intent_mismatch("neurceno", "Projekt pro s.r.o. nebo obec") is None

    # Souladný záměr -> None
    assert detect_subject_intent_mismatch("obec", "Rekonstrukce obecní mateřské školy") is None


def test_evaluate_kandidat_mocked():
    mock_client = MagicMock()
    mock_response = MagicMock()

    json_result = """
    {
      "vyzva_nazev": "Výzva IROP – Mateřské školy",
      "program": "IROP",
      "url": "https://irop.gov.cz/cs/vyzvy/materske-skoly",
      "stav_vyzvy": "OTEVRENA",
      "datum_ukonceni": "2026-12-31",
      "alokace_vyzvy": "500 mil. Kč",
      "opravnenost": "SPLNUJE",
      "uzemni_soulad": true,
      "mira_podpory": "85 %",
      "duvod_shody": "Obec je oprávněným žadatelem a rozpočet vyhovuje.",
      "seznam_priloh": ["Projektová dokumentace"],
      "rizika_a_podminky": ["Nutnost dokončení do 2028"]
    }
    """
    mock_response.text = json_result
    mock_client.models.generate_content.return_value = mock_response

    profil = ZadatelProfil(
        typ_subjektu="obec",
        kraj="Jihočeský kraj",
        nuts2="Jihozápad",
        pocet_obyvatel=2800,
        zamer_text="Rekonstrukce a zateplení obecní mateřské školy",
        orientacni_rozpocet_czk=18000000,
    )

    kandidat = NalezenyKandidat(
        nazev="Výzva IROP – Mateřské školy",
        program="IROP",
        url="https://irop.gov.cz/cs/vyzvy/materske-skoly",
        strucny_popis_z_vyhledavani="Podpora obcí při modernizaci MŠ."
    )

    res = evaluate_kandidat(profil, kandidat, stazeny_text="Obsah výzvy...", client=mock_client)
    assert res.vyzva_nazev == "Výzva IROP – Mateřské školy"
    assert res.stav_vyzvy == "OTEVRENA"
    assert res.opravnenost == "SPLNUJE"
    assert "Projektová dokumentace" in res.seznam_priloh
    assert res.zdroj_overen_primym_stazenim is True


def test_evaluate_kandidat_adds_mismatch_warning():
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = """
    {
      "vyzva_nazev": "Výzva OP TAK",
      "program": "OP TAK",
      "url": "https://optak.gov.cz/vyzva",
      "stav_vyzvy": "OTEVRENA",
      "datum_ukonceni": "2026-12-31",
      "opravnenost": "NESPLNUJE",
      "uzemni_soulad": true,
      "duvod_shody": "Obec není oprávněným žadatelem v OP TAK.",
      "seznam_priloh": [],
      "rizika_a_podminky": []
    }
    """
    mock_client.models.generate_content.return_value = mock_response

    profil = ZadatelProfil(
        typ_subjektu="obec",
        kraj=KRAJ_CELA_CR,
        nuts2="Celá ČR",
        zamer_text="Nákup CNC stroje pro naši výrobní firmu Kovovýroba s.r.o.",
    )
    kandidat = NalezenyKandidat(
        nazev="Výzva OP TAK",
        program="OP TAK",
        url="https://optak.gov.cz/vyzva",
        strucny_popis_z_vyhledavani="Podpora MSP."
    )

    res = evaluate_kandidat(profil, kandidat, stazeny_text="Obsah...", client=mock_client)
    assert any("Rozpor typu subjektu a záměru" in r for r in res.rizika_a_podminky)

