import sqlite3
import json
import datetime
import logging
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = "data/dotace_cache.db"


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str = DEFAULT_DB_PATH):
    """Inicializuje databázové tabulky pro ukládání historie výzev."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS evaluations (
                url TEXT PRIMARY KEY,
                vyzva_nazev TEXT,
                data_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.commit()


def get_evaluation(url: str, db_path: str = DEFAULT_DB_PATH) -> Optional[dict[str, Any]]:
    """Načte dřívější vyhodnocení výzvy z SQLite databáze podle URL."""
    try:
        with get_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT data_json FROM evaluations WHERE url = ?", (url,))
            row = cursor.fetchone()
            if row:
                return json.loads(row["data_json"])
    except Exception as e:
        logger.warning(f"Chyba při čtení z DB pro URL {url}: {e}")
    return None


def save_evaluation(eval_dict: dict[str, Any], db_path: str = DEFAULT_DB_PATH):
    """Uloží nebo aktualizuje vyhodnocení výzvy v SQLite databázi."""
    url = eval_dict.get("url")
    nazev = eval_dict.get("vyzva_nazev", "Neznámá výzva")
    if not url:
        return

    now_iso = datetime.datetime.now().isoformat()
    data_str = json.dumps(eval_dict, ensure_ascii=False)

    try:
        with get_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO evaluations (url, vyzva_nazev, data_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET
                    vyzva_nazev = excluded.vyzva_nazev,
                    data_json = excluded.data_json,
                    updated_at = excluded.updated_at
            """, (url, nazev, data_str, now_iso, now_iso))
            conn.commit()
    except Exception as e:
        logger.warning(f"Chyba při zápisu do DB pro URL {url}: {e}")


def is_known_url(url: str, db_path: str = DEFAULT_DB_PATH) -> bool:
    """Zjistí, zda se tato výzva již v minulosti vyhodnocovala."""
    try:
        with get_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM evaluations WHERE url = ?", (url,))
            return cursor.fetchone() is not None
    except Exception:
        return False


def has_previous_evaluations(db_path: str = DEFAULT_DB_PATH) -> bool:
    """Zjistí, zda v databázi již existují nějaká vyhodnocení z předchozích běhů."""
    try:
        with get_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as cnt FROM evaluations")
            row = cursor.fetchone()
            return bool(row and row["cnt"] > 0)
    except Exception:
        return False
