import sqlite3
from pathlib import Path
from datetime import date
from typing import List, Tuple


def connect(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    return con


def init_db(con: sqlite3.Connection) -> None:
    cur = con.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            amount INTEGER NOT NULL,
            category TEXT NOT NULL,
            record_date TEXT NOT NULL,
            period TEXT NOT NULL
        );
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_records_user_id ON records(user_id);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_records_user_date ON records(user_id, record_date);")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS cheap_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product TEXT NOT NULL,
            price INTEGER NOT NULL,
            store TEXT NOT NULL,
            updated_date TEXT NOT NULL
        );
        """
    )
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_cheap_unique ON cheap_items(user_id, product);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_cheap_user ON cheap_items(user_id);")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS limits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            category TEXT NOT NULL,
            monthly_limit INTEGER NOT NULL,
            UNIQUE(user_id, kind, category)
        );
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_limits_user ON limits(user_id);")

    con.commit()


def add_record(
    con: sqlite3.Connection,
    user_id: int,
    kind: str,
    amount: int,
    category: str,
    period: str,
    record_date: str | None = None,
) -> int:
    record_date = record_date or date.today().isoformat()
    cur = con.cursor()
    cur.execute(
        """
        INSERT INTO records(user_id, kind, amount, category, record_date, period)
        VALUES(?,?,?,?,?,?)
        """,
        (user_id, kind, amount, category, record_date, period),
    )
    con.commit()
    return int(cur.lastrowid)


def last_records(con: sqlite3.Connection, user_id: int, limit: int = 10) -> List[sqlite3.Row]:
    cur = con.cursor()
    cur.execute(
        """
        SELECT id, kind, amount, category, record_date, period
        FROM records
        WHERE user_id=?
        ORDER BY id DESC
        LIMIT ?
        """,
        (user_id, limit),
    )
    return cur.fetchall()


def month_stats(con: sqlite3.Connection, user_id: int, ym: str, kind: str) -> Tuple[int, List[sqlite3.Row]]:
    cur = con.cursor()
    cur.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM records
        WHERE user_id=? AND kind=? AND substr(record_date, 1, 7)=?
        """,
        (user_id, kind, ym),
    )
    total = int(cur.fetchone()["total"])

    cur.execute(
        """
        SELECT category, COALESCE(SUM(amount), 0) AS s
        FROM records
        WHERE user_id=? AND kind=? AND substr(record_date, 1, 7)=?
        GROUP BY category
        ORDER BY ABS(s) DESC
        """,
        (user_id, kind, ym),
    )
    return total, cur.fetchall()


def month_category_sum(con: sqlite3.Connection, user_id: int, ym: str, kind: str, category: str) -> int:
    cur = con.cursor()
    cur.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS s
        FROM records
        WHERE user_id=? AND kind=? AND category=? AND substr(record_date, 1, 7)=?
        """,
        (user_id, kind, category, ym),
    )
    return int(cur.fetchone()["s"])


def clear_all(con: sqlite3.Connection, user_id: int) -> int:
    cur = con.cursor()
    cur.execute("DELETE FROM records WHERE user_id=?", (user_id,))
    con.commit()
    return int(cur.rowcount)


def all_by_kind(con: sqlite3.Connection, user_id: int, kind: str) -> List[sqlite3.Row]:
    cur = con.cursor()
    cur.execute(
        """
        SELECT id, kind, amount, category, record_date, period
        FROM records
        WHERE user_id=? AND kind=?
        ORDER BY record_date ASC, id ASC
        """,
        (user_id, kind),
    )
    return cur.fetchall()


def get_cheap_item(con: sqlite3.Connection, user_id: int, product: str) -> sqlite3.Row | None:
    cur = con.cursor()
    cur.execute(
        """
        SELECT id, product, price, store, updated_date
        FROM cheap_items
        WHERE user_id=? AND product=?
        """,
        (user_id, product),
    )
    return cur.fetchone()


def insert_cheap_item(con: sqlite3.Connection, user_id: int, product: str, price: int, store: str) -> int:
    cur = con.cursor()
    cur.execute(
        """
        INSERT INTO cheap_items(user_id, product, price, store, updated_date)
        VALUES(?,?,?,?,?)
        """,
        (user_id, product, price, store, date.today().isoformat()),
    )
    con.commit()
    return int(cur.lastrowid)


def update_cheap_item(con: sqlite3.Connection, user_id: int, product: str, price: int, store: str) -> int:
    cur = con.cursor()
    cur.execute(
        """
        UPDATE cheap_items
        SET price=?, store=?, updated_date=?
        WHERE user_id=? AND product=?
        """,
        (price, store, date.today().isoformat(), user_id, product),
    )
    con.commit()
    return int(cur.rowcount)


def list_cheap_items(con: sqlite3.Connection, user_id: int) -> List[sqlite3.Row]:
    cur = con.cursor()
    cur.execute(
        """
        SELECT product, price, store, updated_date
        FROM cheap_items
        WHERE user_id=?
        ORDER BY product ASC
        """,
        (user_id,),
    )
    return cur.fetchall()


def set_limit(con: sqlite3.Connection, user_id: int, kind: str, category: str, monthly_limit: int) -> None:
    cur = con.cursor()
    cur.execute(
        """
        INSERT INTO limits(user_id, kind, category, monthly_limit)
        VALUES(?,?,?,?)
        ON CONFLICT(user_id, kind, category)
        DO UPDATE SET monthly_limit=excluded.monthly_limit
        """,
        (user_id, kind, category, monthly_limit),
    )
    con.commit()


def get_limits(con: sqlite3.Connection, user_id: int, kind: str) -> dict[str, int]:
    cur = con.cursor()
    cur.execute(
        """
        SELECT category, monthly_limit
        FROM limits
        WHERE user_id=? AND kind=?
        ORDER BY category ASC
        """,
        (user_id, kind),
    )
    return {r["category"]: int(r["monthly_limit"]) for r in cur.fetchall()}


def delete_limit(con: sqlite3.Connection, user_id: int, kind: str, category: str) -> int:
    cur = con.cursor()
    cur.execute(
        "DELETE FROM limits WHERE user_id=? AND kind=? AND category=?",
        (user_id, kind, category),
    )
    con.commit()
    return int(cur.rowcount)
