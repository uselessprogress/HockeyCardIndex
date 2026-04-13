import csv
import sqlite3
from datetime import datetime

from config import DB_PATH

# Human-readable column order for CSV export
CSV_COLUMNS = ["id", "player", "card_number", "season", "brand", "team",
               "condition", "notes", "estimated_value", "image_path", "added_on"]


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS cards (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                player          TEXT NOT NULL,
                card_number     TEXT,
                season          TEXT,
                brand           TEXT,
                team            TEXT,
                condition       TEXT DEFAULT 'Near Mint (NM)',
                notes           TEXT,
                image_path      TEXT,
                added_on        TEXT NOT NULL,
                extraction_raw  TEXT,
                tcdb_id         INTEGER,
                estimated_value REAL
            );
            CREATE INDEX IF NOT EXISTS idx_cards_player ON cards(player);
            CREATE INDEX IF NOT EXISTS idx_cards_season ON cards(season);
            CREATE INDEX IF NOT EXISTS idx_cards_brand  ON cards(brand);
        """)


def insert_card(data: dict) -> int:
    """Insert a card record and return the new row id."""
    data.setdefault("added_on", datetime.now().isoformat(timespec="seconds"))
    fields = ["player", "card_number", "season", "brand", "team",
              "condition", "notes", "image_path", "added_on",
              "extraction_raw", "tcdb_id", "estimated_value"]
    cols = [f for f in fields if f in data]
    placeholders = ", ".join("?" for _ in cols)
    sql = f"INSERT INTO cards ({', '.join(cols)}) VALUES ({placeholders})"
    with _connect() as conn:
        cur = conn.execute(sql, [data[c] for c in cols])
        return cur.lastrowid


def fetch_cards(search: str = "",
                sort_col: str = "added_on",
                sort_dir: str = "DESC") -> list[dict]:
    """Return cards matching *search* (case-insensitive substring on player/brand/team/season)."""
    allowed_cols = {"id", "player", "card_number", "season", "brand",
                    "team", "condition", "added_on", "estimated_value"}
    if sort_col not in allowed_cols:
        sort_col = "added_on"
    if sort_dir.upper() not in ("ASC", "DESC"):
        sort_dir = "DESC"

    if search:
        like = f"%{search}%"
        sql = f"""
            SELECT * FROM cards
            WHERE player LIKE ? OR brand LIKE ? OR team LIKE ? OR season LIKE ?
            ORDER BY {sort_col} {sort_dir}
        """
        params = [like, like, like, like]
    else:
        sql = f"SELECT * FROM cards ORDER BY {sort_col} {sort_dir}"
        params = []

    with _connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def update_card(card_id: int, data: dict) -> None:
    """Update specific fields on an existing card."""
    allowed = {"player", "card_number", "season", "brand", "team",
               "condition", "notes", "estimated_value", "tcdb_id"}
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    sql = f"UPDATE cards SET {set_clause} WHERE id = ?"
    with _connect() as conn:
        conn.execute(sql, [*updates.values(), card_id])


def delete_card(card_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM cards WHERE id = ?", [card_id])


def export_csv(filepath: str, search: str = "") -> int:
    """Write all (or filtered) cards to a CSV file. Returns number of rows written."""
    rows = fetch_cards(search=search, sort_col="added_on", sort_dir="ASC")
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)
