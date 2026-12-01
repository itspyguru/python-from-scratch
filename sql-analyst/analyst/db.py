"""The databases the analyst can read, behind one small interface: tables(), describe(), sample_values(), run().

SQLiteDB is the shop. DuckDB holds files people upload (CSV / Excel). The AI never knows which one it is talking to.

Every database is opened so the AI can only ever read it:
  SQLite: the file is opened read-only (mode=ro), an authorizer refuses anything that isn't a read, and a progress
          handler stops any query after TIMEOUT seconds.
  DuckDB: the file is opened read_only=True and can't reach other files or the internet.
"""
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

TIMEOUT = 5.0
MAX_ROWS = 500

_READ_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def _only_reads(action, arg1, arg2, db_name, trigger):
    if action in _READ_ACTIONS:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and arg1 in ("table_info", "foreign_key_list"):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


class Database:
    dialect = "sqlite"
    name = ""

    def tables(self) -> list[str]: ...
    def columns(self, table: str) -> list[tuple[str, str]]: ...   # (name, type)
    def run(self, sql: str, max_rows: int = MAX_ROWS) -> tuple[list[str], list[tuple]]: ...

    def _check_table(self, table: str) -> None:
        if table not in self.tables():
            raise ValueError(f"There is no table called {table!r}. Tables: {', '.join(self.tables())}")

    def describe(self, table: str) -> str:
        """columns, types and the row count of one table, as text for the AI"""
        self._check_table(table)
        count = self.run(f'SELECT COUNT(*) FROM "{table}"')[1][0][0]
        lines = [f"{table} ({count:,} rows)"] + [f"  {name} {typ}" for name, typ in self.columns(table)]
        return "\n".join(lines)

    def sample_values(self, table: str, column: str, limit: int = 15) -> list:
        """the most common values in a column, so the AI writes WHERE city = 'Bengaluru', not 'Bangalore'"""
        self._check_table(table)
        names = [c[0] for c in self.columns(table)]
        if column not in names:
            raise ValueError(f"{table} has no column {column!r}. Columns: {', '.join(names)}")
        sql = f'SELECT "{column}", COUNT(*) AS n FROM "{table}" GROUP BY 1 ORDER BY n DESC LIMIT {int(limit)}'
        return [r[0] for r in self.run(sql)[1]]


class SQLiteDB(Database):
    dialect = "sqlite"

    def __init__(self, path: str | None = None):
        path = Path(path or os.getenv("DB_PATH", "data/shop.db")).resolve()
        self.name = path.stem
        self.con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        self.con.set_authorizer(_only_reads)

    def tables(self) -> list[str]:
        return [r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]

    def columns(self, table: str) -> list[tuple[str, str]]:
        fks = {r[3]: f"{r[2]}.{r[4]}" for r in self.con.execute(f"PRAGMA foreign_key_list({table})")}
        out = []
        for _cid, name, typ, _notnull, _default, pk in self.con.execute(f"PRAGMA table_info({table})"):
            typ += " primary key" if pk else ""
            typ += f" -> {fks[name]}" if name in fks else ""
            out.append((name, typ))
        return out

    def run(self, sql: str, max_rows: int = MAX_ROWS) -> tuple[list[str], list[tuple]]:
        deadline = time.monotonic() + TIMEOUT
        self.con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
        try:
            cur = self.con.execute(sql)
            return [c[0] for c in cur.description], cur.fetchmany(max_rows)
        except sqlite3.OperationalError as e:
            if "interrupted" in str(e):
                raise TimeoutError(f"The query took longer than {TIMEOUT:.0f} seconds. Make it simpler.") from e
            raise
        finally:
            self.con.set_progress_handler(None, 0)


class DuckDB(Database):
    """an uploaded file, loaded into its own DuckDB database and then opened read-only"""
    dialect = "duckdb"

    def __init__(self, path: str | Path):
        import duckdb
        self.name = Path(path).stem
        self.con = duckdb.connect(str(path), read_only=True, config={"enable_external_access": False})

    def tables(self) -> list[str]:
        return [r[0] for r in self.con.execute("SELECT table_name FROM information_schema.tables ORDER BY 1").fetchall()]

    def columns(self, table: str) -> list[tuple[str, str]]:
        rows = self.con.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = ? "
                                "ORDER BY ordinal_position", [table]).fetchall()
        return [(r[0], r[1]) for r in rows]

    def run(self, sql: str, max_rows: int = MAX_ROWS) -> tuple[list[str], list[tuple]]:
        timer = threading.Timer(TIMEOUT, self.con.interrupt)   # DuckDB's way to stop a slow query
        timer.start()
        try:
            cur = self.con.execute(sql)
            return [c[0] for c in cur.description], cur.fetchmany(max_rows)
        except Exception as e:
            if "INTERRUPT" in str(e).upper():
                raise TimeoutError(f"The query took longer than {TIMEOUT:.0f} seconds. Make it simpler.") from e
            raise
        finally:
            timer.cancel()


def load_upload(file_path: Path, out_dir: Path) -> Path:
    """turn an uploaded CSV or Excel file into a DuckDB database (one table per file or sheet) -> its path"""
    import duckdb
    import pandas as pd
    out_dir.mkdir(parents=True, exist_ok=True)
    clean = lambda s: re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_") or "data"
    target = out_dir / f"{clean(file_path.stem)}.duckdb"
    target.unlink(missing_ok=True)
    if file_path.suffix.lower() in (".xlsx", ".xls"):
        frames = pd.read_excel(file_path, sheet_name=None)
    else:
        frames = {file_path.stem: pd.read_csv(file_path)}
    con = duckdb.connect(str(target))
    for sheet, df in frames.items():
        df.columns = [clean(c) for c in df.columns]
        con.register("frame", df)
        con.execute(f'CREATE TABLE "{clean(sheet)}" AS SELECT * FROM frame')
        con.unregister("frame")
    con.close()
    return target


def connect(path: str | None = None) -> Database:
    """open a database by file name: .duckdb files are uploads, everything else is SQLite"""
    if path and str(path).endswith(".duckdb"):
        return DuckDB(path)
    return SQLiteDB(path)
