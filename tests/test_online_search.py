import pytest
from unittest.mock import MagicMock, patch
from src.models import ZadatelProfil, KRAJ_CELA_CR
from src.online_search import (
    extract_grounding_urls,
    select_best_working_url,
    search_dotacni_vyzvy,
    select_target_domains,
    is_unspecified_region,
)


@patch("src.online_search.check_url_working")
def test_select_best_working_url(mock_check):
    mock_check.side_effect = lambda url: url == "https://sfpi.cz/programy/najemni-bydleni-2026"

    grounding_sources = [
        {"url": "https://sfpi.cz", "title": "SFPI Home"},
        {"url": "https://sfpi.cz/programy/najemni-bydleni-2026", "title": "Detail Výzvy"},
    ]
    best = select_best_working_url("https://sfpi.cz/nonexistent", grounding_sources)
    assert best == "https://sfpi.cz/programy/najemni-bydleni-2026"


def test_extract_grounding_urls():
    mock_response = MagicMock()
    chunk = MagicMock()
    chunk.web.uri = "https://irop.gov.cz/cs/vyzvy/vyzva-1"
    chunk.web.title = "IROP Výzva 1"
    mock_response.candidates = [MagicMock(grounding_metadata=MagicMock(grounding_chunks=[chunk]))]

    urls = extract_grounding_urls(mock_response)
    assert len(urls) == 1
    assert urls[0]["url"] == "https://irop.gov.cz/cs/vyzvy/vyzva-1"
    assert urls[0]["title"] == "IROP Výzva 1"


def test_select_target_domains_by_subject_and_topic():
    # MSP -> OP TAK, API, MPO, NRB, SFŽP
    msp_profil = ZadatelProfil(
        typ_subjektu="MSP",
        kraj="Jihomoravský kraj",
        nuts2="Jihovýchod",
        zamer_text="Pořízení výrobních strojů a fotovoltaiky",
    )
    msp_domains = select_target_domains(msp_profil)
    assert "optak.gov.cz" in msp_domains
    assert "agentura-api.org" in msp_domains
    assert "mpo.gov.cz" in msp_domains
    assert "nrb.cz" in msp_domains
    assert "sfzp.cz" in msp_domains
    assert "jmk.cz" in msp_domains

    # Obec + doprava/cyklostezka -> IROP, MMR, SFŽP, OP Doprava, SFDI + krajský web
    obec_profil = ZadatelProfil(
        typ_subjektu="obec",
        kraj="Jihočeský kraj",
        nuts2="Jihozápad",
        zamer_text="Výstavba nové cyklostezky a bezbariérových chodníků v obci",
    )
    obec_domains = select_target_domains(obec_profil)
    assert "dotaceeu.cz" in obec_domains
    assert "irop.gov.cz" in obec_domains
    assert "mmr.gov.cz" in obec_domains
    assert "opd.cz" in obec_domains
    assert "sfdi.cz" in obec_domains
    assert "kraj-jihocesky.cz" in obec_domains

    # Domácnost -> Nová zelená úsporám
    dom_profil = ZadatelProfil(
        typ_subjektu="fyzicka_osoba",
        kraj=KRAJ_CELA_CR,
        nuts2="Celá ČR",
        zamer_text="Zateplení rodinného domu a tepelné čerpadlo",
    )
    dom_domains = select_target_domains(dom_profil)
    assert "novazelenausporam.cz" in dom_domains
    assert is_unspecified_region(dom_profil.kraj) is True

    # Zemědělec -> SZIF, MZe
    zem_profil = ZadatelProfil(
        typ_subjektu="zemedelec",
        kraj="Kraj Vysočina",
        nuts2="Jihovýchod",
        zamer_text="Modernizace zemědělské farmy",
    )
    zem_domains = select_target_domains(zem_profil)
    assert "szif.gov.cz" in zem_domains
    assert "mze.gov.cz" in zem_domains


@patch("src.online_search.check_url_working", return_value=True)
def test_search_dotacni_vyzvy_mocked_client(mock_check):
    mock_client = MagicMock()
    mock_response = MagicMock()

    json_text = """
    [
      {
        "nazev": "Výzva OP TAK – Úspory energie",
        "program": "OP TAK",
        "url": "https://optak.gov.cz/vyzvy/uspory-energie",
        "strucny_popis_z_vyhledavani": "Podpora podniků při instalaci FVE a úsporách energie.",
        "seznam_priloh": ["Energetický posudek"]
      }
    ]
    """
    mock_response.text = json_text

    chunk = MagicMock()
    chunk.web.uri = "https://optak.gov.cz/vyzvy/uspory-energie"
    chunk.web.title = "Výzva OP TAK – Úspory energie"
    mock_response.candidates = [MagicMock(grounding_metadata=MagicMock(grounding_chunks=[chunk]))]

    mock_client.models.generate_content.return_value = mock_response

    profil = ZadatelProfil(
        typ_subjektu="neurceno",
        kraj=KRAJ_CELA_CR,
        nuts2="Celá ČR",
        zamer_text="Instalace FVE a strojů pro naši výrobní firmu s.r.o.",
        orientacni_rozpocet_czk=12000000,
    )

    kandidati = search_dotacni_vyzvy(profil, client=mock_client)
    assert len(kandidati) == 1
    assert kandidati[0].nazev == "Výzva OP TAK – Úspory energie"
    assert kandidati[0].url == "https://optak.gov.cz/vyzvy/uspory-energie"
    assert kandidati[0].seznam_priloh == ["Energetický posudek"]

