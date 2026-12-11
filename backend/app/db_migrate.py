"""Adds the new alert columns to tables that already exist (create_all() only creates NEW tables).

Safe to run on every start: a column is added only if it is missing. Works on PostgreSQL and SQLite.
The same statements are listed in ALERTS_SETUP.md if you prefer to run them by hand.
"""
from sqlalchemy import inspect, text

NEW_COLUMNS = {
    "alert_settings": [
        ("critical_reminder_hours", "DOUBLE PRECISION NOT NULL DEFAULT 6"),
        ("warning_reminder_hours", "DOUBLE PRECISION NOT NULL DEFAULT 12"),
        ("sms_template", "TEXT"),
        ("email_subject_template", "TEXT"),
        ("email_intro", "TEXT"),
        ("email_signature", "TEXT"),
    ],
    "alerts": [
        ("resolved_at", "TIMESTAMP WITH TIME ZONE"),
        ("last_notified_at", "TIMESTAMP WITH TIME ZONE"),
        ("last_checked_at", "TIMESTAMP WITH TIME ZONE"),
        ("reminder_count", "INTEGER NOT NULL DEFAULT 0"),
    ],
}


def ensure_alert_columns(engine) -> list:
    added = []
    insp = inspect(engine)
    for table, cols in NEW_COLUMNS.items():
        if not insp.has_table(table):
            continue
        have = {c["name"] for c in insp.get_columns(table)}
        for name, ddl in cols:
            if name in have:
                continue
            if engine.dialect.name == "sqlite":
                ddl = ddl.replace("TIMESTAMP WITH TIME ZONE", "DATETIME").replace("DOUBLE PRECISION", "FLOAT")
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
            added.append(f"{table}.{name}")
    return added


# ---------------------------------------------------------------------------
# TimescaleDB: turn sensor_readings into a "hypertable" (a time-series table split into time chunks)
# ---------------------------------------------------------------------------
TIME_TABLE, TIME_COLUMN = "sensor_readings", "recorded_at"


def _primary_key(conn, table: str):
    """Returns (constraint name, [column names]) of the table's primary key, or (None, [])."""
    name = conn.execute(text("SELECT conname FROM pg_constraint WHERE conrelid = CAST(:t AS regclass) AND contype = 'p'"),
                        {"t": table}).scalar()
    cols = [r[0] for r in conn.execute(text(
        "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) "
        "WHERE i.indrelid = CAST(:t AS regclass) AND i.indisprimary ORDER BY a.attnum"), {"t": table})]
    return name, cols


def make_time_part_of_primary_key(conn, table: str = TIME_TABLE, column: str = TIME_COLUMN) -> bool:
    """A hypertable's primary key must contain the time column, so (id) becomes (id, recorded_at).
    Row ids stay unique because they still come from the same sequence. Returns True if it changed anything."""
    name, cols = _primary_key(conn, table)
    if column in cols:
        return False
    if name:
        conn.execute(text(f'ALTER TABLE "{table}" DROP CONSTRAINT "{name}"'))
    keep = ", ".join(f'"{c}"' for c in cols)
    conn.execute(text(f'ALTER TABLE "{table}" ADD PRIMARY KEY ({keep + ", " if keep else ""}"{column}")'))
    return True


def ensure_timescale(engine, table: str = TIME_TABLE, column: str = TIME_COLUMN) -> str:
    """Makes `table` a TimescaleDB hypertable when the database server has TimescaleDB. Safe to run on every start.
    It never raises: on plain PostgreSQL, SQLite (tests) or any problem it says why it skipped and the app keeps working.
    Returns: "converted", "already a hypertable" or "skipped (reason)"."""
    if engine.dialect.name != "postgresql":
        return "skipped (not PostgreSQL)"
    try:
        with engine.connect() as conn:
            if not conn.execute(text("SELECT 1 FROM pg_available_extensions WHERE name = 'timescaledb'")).scalar():
                return "skipped (TimescaleDB is not installed on this database server)"
            if not inspect(engine).has_table(table):
                return "skipped (table not created yet)"
        with engine.begin() as conn:                      # its own step, as TimescaleDB asks
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))
        with engine.begin() as conn:
            if conn.execute(text("SELECT 1 FROM timescaledb_information.hypertables WHERE hypertable_name = :t"),
                            {"t": table}).scalar():
                return "already a hypertable"
            make_time_part_of_primary_key(conn, table, column)
            conn.execute(text("SELECT create_hypertable(CAST(:t AS regclass), :c, chunk_time_interval => INTERVAL '30 days', "
                              "migrate_data => TRUE, if_not_exists => TRUE)"), {"t": table, "c": column})
        return "converted"
    except Exception as e:  # noqa: BLE001 - a time-series upgrade must never stop the app from starting
        return f"skipped ({str(e).splitlines()[0][:120] if str(e) else type(e).__name__})"
