"""TimescaleDB step: it must never break startup, and must be safe to repeat."""
import os

import pytest
from sqlalchemy import create_engine, text

from app.db_migrate import ensure_timescale, make_time_part_of_primary_key


def test_skipped_on_sqlite():
    assert ensure_timescale(create_engine("sqlite://")).startswith("skipped (not PostgreSQL)")


@pytest.mark.skipif(not os.getenv("TEST_PG_URL"), reason="set TEST_PG_URL to a PostgreSQL database to run this")
def test_primary_key_gets_the_time_column_on_real_postgres():
    e = create_engine(os.environ["TEST_PG_URL"])
    with e.begin() as c:
        c.execute(text("DROP TABLE IF EXISTS tt_readings"))
        c.execute(text("CREATE TABLE tt_readings(id serial primary key, v float, recorded_at timestamptz not null)"))
        assert make_time_part_of_primary_key(c, "tt_readings", "recorded_at") is True
        assert make_time_part_of_primary_key(c, "tt_readings", "recorded_at") is False      # second run changes nothing
        c.execute(text("INSERT INTO tt_readings(v, recorded_at) VALUES (1, now())"))
        c.execute(text("DROP TABLE tt_readings"))
    assert "skipped" in ensure_timescale(e, "tt_readings")                                  # no TimescaleDB here -> skipped, no crash
