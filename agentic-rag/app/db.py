import os

import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://rag:rag@localhost:5432/rag")


def connect():
    return psycopg.connect(DATABASE_URL, autocommit=True, row_factory=dict_row)


def create_tables():
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS papers (
                arxiv_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                authors TEXT NOT NULL,
                published DATE NOT NULL,
                pdf_url TEXT NOT NULL,
                text TEXT NOT NULL
            )
        """)


def save_paper(paper):
    with connect() as conn:
        conn.execute("""
            INSERT INTO papers (arxiv_id, title, authors, published, pdf_url, text)
            VALUES (%(arxiv_id)s, %(title)s, %(authors)s, %(published)s, %(pdf_url)s, %(text)s)
            ON CONFLICT (arxiv_id) DO NOTHING
        """, paper)


def paper_exists(arxiv_id):
    with connect() as conn:
        row = conn.execute("SELECT 1 FROM papers WHERE arxiv_id = %s", (arxiv_id,)).fetchone()
    return row is not None


def list_papers():
    with connect() as conn:
        return conn.execute("""
            SELECT arxiv_id, title, authors, published, length(text) AS characters
            FROM papers ORDER BY published DESC
        """).fetchall()


def all_papers():
    with connect() as conn:
        return conn.execute("SELECT * FROM papers").fetchall()
