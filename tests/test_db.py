import pytest
import sqlite3
from pathlib import Path
from src.db import init_db, save_evaluation, get_evaluation, is_known_url, has_previous_evaluations


def test_sqlite_db_workflow(tmp_path):
    db_file = str(tmp_path / "test_dotace.db")
    init_db(db_file)

    assert not has_previous_evaluations(db_file)

    url = "https://irop.gov.cz/cs/vyzvy/vyzva-test"
    assert not is_known_url(url, db_file)

    eval_data = {
        "vyzva_nazev": "Testovací výzva",
        "program": "IROP",
        "url": url,
        "stav_vyzvy": "OTEVRENA",
        "datum_ukonceni": "2026-12-31",
        "opravnenost": "SPLNUJE",
        "uzemni_soulad": True,
        "duvod_shody": "Test"
    }

    save_evaluation(eval_data, db_file)
    assert is_known_url(url, db_file)
    assert has_previous_evaluations(db_file)

    cached = get_evaluation(url, db_file)
    assert cached is not None
    assert cached["vyzva_nazev"] == "Testovací výzva"
    assert cached["stav_vyzvy"] == "OTEVRENA"
