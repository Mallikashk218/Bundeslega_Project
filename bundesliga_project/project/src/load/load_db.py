"""Create the schema, upsert the CSVs and validate points.

Run from the project folder:  python src/load/load_db.py
"""
import io
import os
from pathlib import Path

import pandas as pd
import psycopg2
from dotenv import load_dotenv

DATA = Path("data/processed")
KEYS = {
    "dim_league": "league_shortcut",
    "dim_team": "team_id",
    "dim_venue": "venue_id",
    "fact_match": "match_id",
    "fact_goal": "goal_id",
}

VALIDATE = """
INSERT INTO table_validation
SELECT o.league_shortcut, o.season_start_year, o.team_id, o.official_points,
       COALESCE(c.points, 0), COALESCE(c.points, 0) - o.official_points
FROM official o
LEFT JOIN (
    SELECT league_shortcut, season_start_year, team_id,
           SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS points
    FROM fact_team_match GROUP BY 1, 2, 3
) c USING (league_shortcut, season_start_year, team_id)
ON CONFLICT (league_shortcut, season_start_year, team_id) DO UPDATE SET
    official_points = EXCLUDED.official_points,
    computed_points = EXCLUDED.computed_points,
    points_diff = EXCLUDED.points_diff
"""


def read(name):
    """Read a CSV as text so that values reach PostgreSQL unchanged."""
    return pd.read_csv(DATA / f"{name}.csv", dtype=str, keep_default_na=False)


def copy_into(cur, frame, table):
    """COPY a DataFrame into a table; empty fields become NULL."""
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False)
    buffer.seek(0)
    columns = ", ".join(frame.columns)
    cur.copy_expert(
        f"COPY {table} ({columns}) FROM STDIN WITH (FORMAT csv, HEADER)",
        buffer)


def upsert(cur, frame, table, key):
    stage = f"stg_{table}"
    cur.execute(f"CREATE TEMP TABLE {stage} (LIKE {table}) ON COMMIT DROP")
    copy_into(cur, frame, stage)
    columns = ", ".join(frame.columns)
    updates = ", ".join(
        f"{c} = EXCLUDED.{c}" for c in frame.columns if c != key)
    cur.execute(
        f"INSERT INTO {table} ({columns}) SELECT {columns} FROM {stage} "
        f"ON CONFLICT ({key}) DO UPDATE SET {updates}")


def clean(name, frame):
    """Handle values that would break a constraint, and report them."""
    if name == "dim_team":
        long_url = frame.icon_url.str.len() > 300
        if long_url.any():
            print(f"Cleared {long_url.sum()} icon URLs over 300 characters")
            frame.loc[long_url, "icon_url"] = ""
    if name == "fact_goal":
        bad = (frame.score_home_after == "") | (frame.score_away_after == "")
        if bad.any():
            print("Skipped goals with no score:", list(frame[bad].goal_id))
            frame = frame[~bad]
    return frame


def main():
    load_dotenv()
    url = os.environ["DATABASE_URL"].replace("+psycopg2", "")
    connection = psycopg2.connect(url)
    try:
        with connection, connection.cursor() as cur:  # one transaction
            for script in ("01_schema.sql", "02_indexes.sql"):
                cur.execute(Path("sql", script).read_text(encoding="utf-8"))

            for table, key in KEYS.items():
                frame = clean(table, read(table))
                if table == "fact_goal":
                    # Replace each loaded match's goals as a set
                    cur.execute(
                        "DELETE FROM fact_goal WHERE match_id IN "
                        "(SELECT match_id FROM stg_fact_match)")
                upsert(cur, frame, table, key)

            official = read("match_table")[[
                "league_shortcut", "season_start_year",
                "team_id", "official_points"]]
            cur.execute(
                "CREATE TEMP TABLE official (league_shortcut VARCHAR(10), "
                "season_start_year SMALLINT, team_id INT, "
                "official_points INT) ON COMMIT DROP")
            copy_into(cur, official, "official")
            cur.execute(VALIDATE)

            for table in [*KEYS, "table_validation"]:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                print(f"{table}: {cur.fetchone()[0]} rows")
            cur.execute(
                "SELECT COUNT(*) FROM table_validation WHERE points_diff <> 0")
            print("Points exceptions:", cur.fetchone()[0])
            cur.execute(
                "SELECT league_shortcut, season_start_year, COUNT(*), "
                "COUNT(*) FILTER (WHERE is_finished) FROM fact_match "
                "GROUP BY 1, 2 HAVING COUNT(*) <> 306 "
                "OR COUNT(*) FILTER (WHERE is_finished) <> 306 ORDER BY 1, 2")
            print("Incomplete seasons:", cur.fetchall() or "none")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
