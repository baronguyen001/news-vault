"""Outlets that news-hunter merged into one article must reach the card's source badge."""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from pathlib import Path

import pytest

from newsvault.db import connect, load_day
from newsvault.model import _also_covered
from newsvault.payload import compact_article
from tests.make_fixture import build as build_fixture

APP = Path(__file__).resolve().parents[1] / "newsvault" / "assets" / "app.js"


def _row(value: object, column: str = "also_covered") -> sqlite3.Row:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    return conn.execute(f"SELECT ? AS {column}", (value,)).fetchone()


def test_reads_outlets_and_drops_unsafe_urls() -> None:
    raw = json.dumps(
        [
            {"source": "FT", "title": "T", "url": "https://ft.com/1"},
            {"source": "Bad", "title": "T", "url": "javascript:alert(1)"},
            "junk",
        ]
    )
    assert _also_covered(_row(raw)) == (("FT", "T", "https://ft.com/1"),)


@pytest.mark.parametrize("raw", [None, "", "{", "{}", "3"])
def test_bad_values_mean_no_outlets(raw: object) -> None:
    assert _also_covered(_row(raw)) == ()


def test_missing_column_means_no_outlets() -> None:
    assert _also_covered(_row("x", "other")) == ()


def test_payload_key_exists_only_when_there_are_outlets(tmp_path: Path) -> None:
    db = tmp_path / "news.db"
    build_fixture(db)
    conn = connect(db)
    day = conn.execute("SELECT max(substr(fetched_at, 1, 10)) FROM articles").fetchone()[0]
    article = load_day(conn, day)[0]
    assert "cov" not in compact_article(article, 0)
    covered = dataclasses.replace(article, also_covered=(("FT", "T", "https://ft.com/1"),))
    assert compact_article(covered, 0)["cov"] == [{"s": "FT", "t": "T", "u": "https://ft.com/1"}]


def test_badge_counts_distinct_outlets_including_merged_ones() -> None:
    source = APP.read_text(encoding="utf-8")
    assert "for (const c of m.cov || []) add(c);" in source
    assert "T.sourcesN(outlets.size)" in source
