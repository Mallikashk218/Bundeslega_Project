# Bundesliga Match Intelligence: steps 1 to 5

Run every command from this folder.

1. `pip install -r requirements.txt`
2. Open `bundesliga_tables.ipynb` and Run All (collects the data).
3. `docker compose up -d`
4. Copy `.env.example` to `.env`.
5. `python src/load/load_db.py` (creates tables, loads, validates).
6. Run it again: the row counts must stay the same.
7. `docker compose exec -T db psql -U analyst -d capstone < sql/03_analysis_queries.sql > results.txt`
   (Windows PowerShell: `Get-Content sql/03_analysis_queries.sql | docker compose exec -T db psql -U analyst -d capstone > results.txt`)

Without Docker: create the database locally, set DATABASE_URL in `.env`,
and run the SQL file in pgAdmin or psql.

Tasks 15 to 17 need `elo_rating`, which is built in step 6.
